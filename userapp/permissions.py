from rest_framework.permissions import BasePermission


class IsSuperAdmin(BasePermission):
    """
    Allows access only to:
    - active users
    - staff users
    - superusers
    - role = Super Admin
    """

    message = "You do not have permission to access this resource."

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        if not user.is_active:
            return False

        if not user.is_staff:
            return False

        if not user.is_superuser:
            return False

        if not user.role or user.role.name != "Super Admin":
            return False

        return True
