from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from apps.users.domain.roles import UserRole
from apps.users.infrastructure.models import User


class IsAdminRole(BasePermission):
    """Allows access only to authenticated users with the admin role."""

    def has_permission(self, request: Request, view: object) -> bool:
        user = request.user
        return (
            isinstance(user, User) and user.is_authenticated and user.role == UserRole.ADMIN.value
        )
