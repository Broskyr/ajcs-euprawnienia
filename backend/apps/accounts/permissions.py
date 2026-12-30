from rest_framework.permissions import BasePermission, SAFE_METHODS
from .models import Role


class IsSuperAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_superadmin())


class IsSuperAdminOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.is_superadmin()


class CanViewAudit(BasePermission):
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        return request.user.is_superadmin() or request.user.has_role(Role.CODE_AUDITOR)


class CanCreateRequest(BasePermission):
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return (
            request.user.is_superadmin()
            or request.user.has_role(Role.CODE_ORG_MANAGER)
            or bool(request.user.managed_org_unit_ids())
        )
