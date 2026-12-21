from rest_framework.permissions import BasePermission

from accounts.models import User

R = User.Role


def _role_in(request, *roles):
    return request.user.is_authenticated and request.user.role in roles


class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return _role_in(request, R.ADMIN)


class CanManagePeople(BasePermission):
    """Admin, place admins and managers each manage the people below them."""

    def has_permission(self, request, view):
        return _role_in(request, R.ADMIN, R.PLACE_ADMIN, R.MANAGER)


class CanAssignTasks(BasePermission):
    """Place admins and managers hand out tasks to the floor staff under them."""

    def has_permission(self, request, view):
        return _role_in(request, R.PLACE_ADMIN, R.MANAGER)


class CanSeeDashboards(BasePermission):
    def has_permission(self, request, view):
        return _role_in(request, R.ADMIN, R.PLACE_ADMIN, R.MANAGER)
