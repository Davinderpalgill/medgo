"""Who can see and manage whom.

    Admin                        sees everything
      Place admin (one per place)  sees their place: all their managers, those managers' staff and tasks
        Manager                      sees only their own staff and tasks
          Floor staff (helper, courier, wardboy ...)   sees only tasks assigned to them
"""
from django.db.models import Q

from .models import User

R = User.Role


def visible_people(user):
    """Everyone this person may see in lists (themselves included for non-admins)."""
    if user.role == R.ADMIN:
        return User.objects.all()
    if user.role == R.PLACE_ADMIN:
        return User.objects.filter(Q(pk=user.pk) | Q(parent=user) | Q(parent__parent=user))
    if user.role == R.MANAGER:
        return User.objects.filter(Q(pk=user.pk) | Q(parent=user))
    return User.objects.filter(pk=user.pk)


def assignable_staff(user):
    """Floor staff this person may give tasks to."""
    staff = User.objects.filter(role=R.HELPER, is_active=True)
    if user.role == R.MANAGER:
        return staff.filter(parent=user)
    if user.role == R.PLACE_ADMIN:
        return staff.filter(parent__parent=user)
    return staff.none()


def is_above(boss, person):
    """True if `person` is somewhere below `boss` (or boss is the admin)."""
    if boss.role == R.ADMIN:
        return person.pk != boss.pk
    node = person.parent
    for _ in range(3):
        if node is None:
            return False
        if node.pk == boss.pk:
            return True
        node = node.parent
    return False


def team_is_active(person):
    return User.objects.filter(parent=person, is_active=True).exists()
