"""Reusable role-based access control (RBAC) permission classes."""
from rest_framework.permissions import SAFE_METHODS, BasePermission


def roles_required(*roles):
    """Permission class: the user must be authenticated AND have one of the given roles."""

    class _RolesRequired(BasePermission):
        message = "You do not have the required role to perform this action."

        def has_permission(self, request, view):
            user = request.user
            return bool(user and user.is_authenticated and user.role in roles)

    _RolesRequired.__name__ = f"RolesRequired_{'_'.join(roles)}"
    return _RolesRequired


def read_any_write_roles(*roles):
    """Any authenticated user may read (GET/HEAD/OPTIONS). Only the given roles may modify."""

    class _ReadAnyWriteRoles(BasePermission):
        message = "You do not have the required role to modify this resource."

        def has_permission(self, request, view):
            user = request.user
            if not (user and user.is_authenticated):
                return False
            return request.method in SAFE_METHODS or user.role in roles

    _ReadAnyWriteRoles.__name__ = f"ReadAnyWriteRoles_{'_'.join(roles)}"
    return _ReadAnyWriteRoles
