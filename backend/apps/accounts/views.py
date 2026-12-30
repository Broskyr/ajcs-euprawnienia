from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core.cache import cache
from django.db.models import Case, IntegerField, Q, Value, When
from django.db.models.functions import Lower
from django.middleware.csrf import get_token
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.audit.services import log_audit_event
from apps.core.middleware import get_client_ip
from .models import Role, RoleAssignment, User
from .permissions import IsSuperAdmin
from .serializers import (
    LoginSerializer,
    RoleAssignmentSerializer,
    RoleSerializer,
    UserMeSerializer,
    UserSummarySerializer,
)


def _rate_limit_key(ip: str, username: str) -> str:
    return f"login_rl:{ip}:{username.lower()}"


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
@ensure_csrf_cookie
def csrf_view(request):
    return Response(
        {
            "csrfToken": get_token(request),
            "demoMode": bool(settings.DEMO_MODE and settings.ENVIRONMENT == "development"),
            "environment": settings.ENVIRONMENT,
        }
    )


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def login_view(request):
    serializer = LoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    username = serializer.validated_data["username"].strip()
    password = serializer.validated_data["password"]

    ip = get_client_ip(request)
    rl_key = _rate_limit_key(ip, username)
    attempts = cache.get(rl_key, 0)
    if attempts >= settings.LOGIN_RATE_LIMIT_MAX_ATTEMPTS:
        log_audit_event(
            action="LOGIN_RATE_LIMITED",
            actor_username=username,
            object_type="Auth",
            result="DENIED",
            metadata={"attempts": attempts},
            request=request,
        )
        return Response(
            {"detail": "Zbyt wiele nieudanych prób logowania. Spróbuj ponownie później."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    user = authenticate(request, username=username, password=password)
    auth_method = "LOCAL"
    if user is None and getattr(settings, "AD_ENABLED", False):
        from apps.integrations.ad_service import authenticate_ad_user

        user = authenticate_ad_user(username, password)
        if user is not None:
            auth_method = "AD_LDAPS"

    if user is None or not user.is_active:
        cache.set(rl_key, attempts + 1, settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS)
        log_audit_event(
            action="LOGIN_FAILED",
            actor_username=username,
            object_type="Auth",
            result="FAILURE",
            metadata={"reason": "invalid_credentials_or_inactive"},
            request=request,
        )
        return Response(
            {"detail": "Nieprawidłowa nazwa użytkownika lub hasło."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    # Blokada logowania kont demo poza środowiskiem deweloperskim
    if user.is_demo_user and not (settings.DEMO_MODE and settings.ENVIRONMENT == "development"):
        log_audit_event(
            action="LOGIN_DEMO_BLOCKED",
            actor=user,
            object_type="Auth",
            result="DENIED",
            request=request,
        )
        return Response(
            {"detail": "Konta demonstracyjne są wyłączone w tym środowisku."},
            status=status.HTTP_403_FORBIDDEN,
        )

    cache.delete(rl_key)
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    log_audit_event(
        action="LOGIN_SUCCESS",
        actor=user,
        object_type="Auth",
        object_id=str(user.id),
        result="SUCCESS",
        metadata={"auth_method": auth_method},
        request=request,
    )
    return Response(UserMeSerializer(user).data)


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def logout_view(request):
    log_audit_event(
        action="LOGOUT",
        actor=request.user,
        object_type="Auth",
        object_id=str(request.user.id),
        request=request,
    )
    logout(request)
    return Response({"detail": "Wylogowano pomyślnie."})


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def me_view(request):
    return Response(UserMeSerializer(request.user).data)


class UserViewSet(viewsets.ModelViewSet):
    serializer_class = UserSummarySerializer
    filterset_fields = ["is_active", "org_unit", "is_demo_user", "is_ad_user"]
    search_fields = ["username", "first_name", "last_name", "display_name", "email", "position"]
    ordering_fields = ["last_name", "first_name", "username"]

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsSuperAdmin()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        base = User.objects.select_related("org_unit", "ad_identity").prefetch_related("role_assignments__role")
        excluded_patterns = [p.strip() for p in getattr(settings, "AD_EXCLUDED_OUS", []) if p.strip()]
        if excluded_patterns:
            excl_q = Q()
            for pat in excluded_patterns:
                excl_q |= Q(ad_identity__distinguished_name__icontains=pat)
            base = base.exclude(excl_q)
        qs = base
        if not (user.is_superadmin() or user.has_role(Role.CODE_AUDITOR)):
            managed_org_ids = user.managed_org_unit_ids()
            owned_sys_ids = user.owned_system_ids()
            admin_sys_ids = user.administered_system_ids()
            q = Q(pk=user.pk)
            if managed_org_ids:
                q |= Q(org_unit_id__in=managed_org_ids)
            if owned_sys_ids or admin_sys_ids:
                q |= Q(entitlements__system_id__in=(owned_sys_ids | admin_sys_ids))
                q |= Q(subject_requests__items__system_id__in=(owned_sys_ids | admin_sys_ids))
            qs = qs.filter(q).distinct()
        return qs.annotate(
            _last_name_empty=Case(
                When(last_name="", then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            )
        ).order_by("_last_name_empty", Lower("last_name"), Lower("first_name"), Lower("username"))

    def perform_create(self, serializer):
        obj = serializer.save()
        raw_pw = (self.request.data.get("password") or "").strip()
        if raw_pw:
            obj.set_password(raw_pw)
        else:
            obj.set_unusable_password()
        if not obj.display_name:
            obj.display_name = f"{obj.first_name} {obj.last_name}".strip() or obj.username
        obj.save()
        default_role = Role.objects.filter(code=Role.CODE_USER).first()
        if default_role:
            RoleAssignment.objects.get_or_create(user=obj, role=default_role)
        log_audit_event(
            action="USER_CREATED",
            actor=self.request.user,
            object_type="User",
            object_id=str(obj.id),
            metadata={"username": obj.username, "is_active": obj.is_active},
            request=self.request,
        )

    def perform_update(self, serializer):
        obj = serializer.save()
        log_audit_event(
            action="USER_UPDATED",
            actor=self.request.user,
            object_type="User",
            object_id=str(obj.id),
            metadata={"username": obj.username, "is_active": obj.is_active},
            request=self.request,
        )


class RoleViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    pagination_class = None


class RoleAssignmentViewSet(viewsets.ModelViewSet):
    queryset = RoleAssignment.objects.select_related("user", "role", "org_unit", "system").all()
    serializer_class = RoleAssignmentSerializer
    permission_classes = [IsSuperAdmin]
    filterset_fields = ["user", "role", "org_unit", "system", "is_active"]

    def perform_create(self, serializer):
        obj = serializer.save()
        log_audit_event(
            action="ROLE_ASSIGNED",
            actor=self.request.user,
            object_type="RoleAssignment",
            object_id=str(obj.id),
            metadata={
                "user": obj.user.username,
                "role": obj.role.code,
                "org_unit": str(obj.org_unit_id) if obj.org_unit_id else None,
                "system": str(obj.system_id) if obj.system_id else None,
            },
            request=self.request,
        )

    def perform_destroy(self, instance):
        log_audit_event(
            action="ROLE_REVOKED",
            actor=self.request.user,
            object_type="RoleAssignment",
            object_id=str(instance.id),
            metadata={"user": instance.user.username, "role": instance.role.code},
            request=self.request,
        )
        instance.delete()
