import re

from django.core.management.base import BaseCommand

from accounts.models import StaffRole, User
from tasks.models import Location, Task

# Five places each have a place admin, two managers and four floor staff (two under each manager).
# (code, place name). The code only names the demo accounts: <code>_pa, <code>_m1, <code>_m2, <code>_h1 ...
TEAMS = [
    ("PHARM", "Pharmacy"), ("LAB", "Laboratory"), ("RAD", "Radiology Reception"),
    ("ER", "Emergency Desk"), ("SURG", "Surgery Store"),
]
# Places tasks are delivered to. They have no place admin until the admin chooses one.
SHARED_PLACES = ["Ward 4", "ICU", "OT 3", "OPD Reception", "Blood Bank"]
STAFF_ROLES = ["Helper", "Courier", "Wardboy"]
DEMO_ROLE_BY_NUMBER = {"1": "Courier", "2": "Wardboy"}  # pharm_h1 is a Courier, pharm_h2 a Wardboy ...
FIRST = ["Aarav", "Maya", "Liam", "Noor", "Omar", "Sofia", "Ethan", "Priya", "Lucas", "Zara",
         "Kofi", "Hana", "Mateo", "Ines", "Ravi", "Elena", "Tariq", "Mei", "Jonas", "Amara"]
LAST = ["Shah", "Okafor", "Nguyen", "Khan", "Garcia", "Rossi", "Kim", "Silva", "Novak", "Haddad"]
PASSWORD = "medgo1234"


def _staff_roles():
    return {name: StaffRole.objects.get_or_create(name=name)[0] for name in STAFF_ROLES}


def _person(username, role, parent, index, **extra):
    """Get or create a demo account <username>@medgo.local; an existing one is kept as it is."""
    user = User.objects.filter(username=username).first()
    if user is not None and not user.has_usable_password():  # e.g. made by the data migration
        user.set_password(PASSWORD)
        user.save(update_fields=["password"])
    if user is None:
        user = User(
            username=username, email=f"{username}@medgo.local", role=role, parent=parent,
            first_name=FIRST[index % len(FIRST)], last_name=LAST[(index * 3) % len(LAST)], **extra,
        )
        user.set_password(PASSWORD)
        user.save()
    return user


def _legacy_names():
    """Earlier demo data called each place's boss <code>_ic: rename them to <code>_pa."""
    for code, _ in TEAMS:
        old = User.objects.filter(username=f"{code.lower()}_ic", role=User.Role.PLACE_ADMIN).first()
        if old and not User.objects.filter(username=f"{code.lower()}_pa").exists():
            old.username = f"{code.lower()}_pa"
            old.email = f"{code.lower()}_pa@medgo.local"
            old.save(update_fields=["username", "email"])


def ensure_hierarchy():
    """Create the demo places and their place admin / managers / floor staff if missing (safe to re-run).

    Returns {code: {"place", "admin", "managers": [m1, m2], "helpers": {manager_id: [..]}}}."""
    roles = _staff_roles()
    _legacy_names()
    for name in SHARED_PLACES:
        Location.objects.get_or_create(name=name)
    result = {}
    for n, (code, place_name) in enumerate(TEAMS):
        c = code.lower()
        place, _ = Location.objects.get_or_create(name=place_name)
        admin = place.admin or _person(f"{c}_pa", User.Role.PLACE_ADMIN, None, n * 7)
        if place.admin_id is None:
            place.admin = admin
            place.save(update_fields=["admin"])
        m1 = _person(f"{c}_m1", User.Role.MANAGER, admin, n * 7 + 1)
        m2 = _person(f"{c}_m2", User.Role.MANAGER, admin, n * 7 + 2)
        helpers = {m1.id: [], m2.id: []}
        for i in range(1, 5):
            boss = m1 if i <= 2 else m2
            role = roles[DEMO_ROLE_BY_NUMBER.get(str(i), "Helper")]
            h = _person(f"{c}_h{i}", User.Role.HELPER, boss, n * 7 + 2 + i, staff_role=role, phone=f"+1555{n}{i}00100")
            if h.parent_id == m1.id and boss.id == m2.id:  # from before there were two managers
                h.parent = m2
                h.save(update_fields=["parent"])
                Task.objects.filter(assigned_to=h).update(manager=m2)
            if h.staff_role_id is None:
                h.staff_role = role
                h.save(update_fields=["staff_role"])
            helpers.setdefault(h.parent_id, []).append(h)
        result[code] = {"place": place, "admin": admin, "managers": [m1, m2], "helpers": helpers}
    return result


def spread_tasks_over_places(team_places=None):
    """Give demo tasks that have no route a pick-up (their team's own place) and a drop-off (one of the
    shared places, in rotation), so every place has tasks going to it. Returns how many."""
    shared = list(Location.objects.filter(name__in=SHARED_PLACES).order_by("id"))
    todo = Task.objects.filter(pickup__isnull=True, dropoff__isnull=True).select_related(
        "manager__parent__place_administered"
    )
    count = 0
    for task in todo.order_by("id"):
        home = task.manager.place if task.manager_id else None
        if home is None or not shared:
            continue
        away = shared[task.id % len(shared)]
        task.pickup, task.dropoff = home, away
        task.pickup_location, task.dropoff_location = home.name, away.name
        task.save(update_fields=["pickup", "dropoff", "pickup_location", "dropoff_location"])
        count += 1
    return count


class Command(BaseCommand):
    help = "Create the demo hierarchy (places, place admins, managers, floor staff) and give place-less demo tasks a route. Safe to re-run."

    def handle(self, *args, **options):
        built = ensure_hierarchy()
        moved = spread_tasks_over_places()
        self.stdout.write(self.style.SUCCESS(f"{len(built)} places with a full team ready; {moved} tasks given a route."))
