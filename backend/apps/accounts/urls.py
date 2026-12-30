from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    RoleAssignmentViewSet,
    RoleViewSet,
    UserViewSet,
    csrf_view,
    login_view,
    logout_view,
    me_view,
)

router = DefaultRouter()
router.register("users", UserViewSet, basename="users")
router.register("roles", RoleViewSet, basename="roles")
router.register("role-assignments", RoleAssignmentViewSet, basename="role-assignments")

urlpatterns = [
    path("auth/csrf/", csrf_view, name="auth-csrf"),
    path("auth/login/", login_view, name="auth-login"),
    path("auth/logout/", logout_view, name="auth-logout"),
    path("auth/me/", me_view, name="auth-me"),
    path("", include(router.urls)),
]
