import random
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from chat.models import Message
from tasks import services
from tasks.models import Location, Task, TaskAssignment, TaskEvent

from .seed_locations import PASSWORD, ensure_hierarchy, spread_tasks_over_places

TITLES = {
    "PHARM": ["Deliver insulin to ICU", "Take discharge meds to Ward 4", "Collect controlled drugs"],
    "LAB": ["Run blood samples to Lab 2", "Urgent culture to Microbiology", "Collect specimen box"],
    "RAD": ["Move patient films to OPD", "Deliver CT report to ER", "Transport patient to MRI"],
    "ER": ["Fetch blood units from bank", "Bring wheelchair to Gate 2", "Escort patient to X-ray"],
    "SURG": ["Deliver sterile kit to OT 3", "Take samples from OT to Lab", "Return instruments to CSSD"],
}
REJECT_REASONS = ["On another urgent task", "Off shift soon", "Too far from my location",
                  "Equipment not available", "On break"]


class Command(BaseCommand):
    help = "Create the demo hierarchy (admin, place admins, managers, floor staff) and ~30 days of task history."

    @transaction.atomic
    def handle(self, *args, **options):
        if Task.objects.exists():
            self.stdout.write("Tasks already exist; skipping seed (flush the DB to reseed).")
            return
        rng = random.Random(42)

        admin, _ = User.objects.get_or_create(
            username="admin",
            defaults={"email": "admin@medgo.local", "role": User.Role.ADMIN, "first_name": "Ada", "last_name": "Admin",
                      "is_staff": True, "is_superuser": True},
        )
        admin.set_password(PASSWORD)
        admin.save()

        teams = ensure_hierarchy()

        now = timezone.now()
        for code, team in teams.items():
            everyone = [h for hs in team["helpers"].values() for h in hs]
            for _ in range(rng.randint(25, 45)):
                self._historic_task(rng, now, everyone, TITLES[code])

        # A few live tasks per place, each manager handing work to their own team.
        for code, team in teams.items():
            m1, m2 = team["managers"]
            a1, a2 = team["helpers"][m1.id]
            b1, b2 = team["helpers"][m2.id]
            home = team["place"]
            ward = Location.objects.get(name="Ward 4")
            t1 = services.create_task(m1, a1, title=TITLES[code][0], priority="urgent",
                                      description="Needed as soon as possible.")
            t2 = services.create_task(m1, a2, title=TITLES[code][1])
            services.accept(t2.id, a2)
            t3 = services.create_task(m2, b1, title=TITLES[code][2], pickup=home, dropoff=ward)
            services.accept(t3.id, b1)
            services.start(t3.id, b1)
            t4 = services.create_task(m2, b2, title="Move equipment to storage")
            services.reject(t4.id, b2, "On another urgent task")
            Message.objects.create(task=t1, sender=m1, kind="text", body="Please confirm when you can.")

        spread_tasks_over_places()
        self.stdout.write(self.style.SUCCESS(
            f"Seeded. Sign in with admin@medgo.local (admin), pharm_pa@medgo.local (place admin), "
            f"pharm_m1@medgo.local (manager), pharm_h1@medgo.local (floor staff); password: {PASSWORD}"
        ))

    def _historic_task(self, rng, now, team, titles):
        day = now - timedelta(days=rng.randint(1, 29))
        hour = min(23, max(0, int(rng.gauss(12, 3.5))))
        assigned_at = day.replace(hour=hour, minute=rng.randint(0, 59), second=0, microsecond=0)
        helper, at = rng.choice(team), assigned_at
        manager_of_task = helper.parent  # the manager who handed it out
        task = Task.objects.create(
            title=rng.choice(titles), manager=helper.parent, created_by=manager_of_task,
            priority=rng.choice(["low", "normal", "normal", "urgent"]),
            assigned_to=helper, status=Task.Status.ASSIGNED, created_at=assigned_at,
        )

        def assign(helper, at):
            task.assigned_to, task.manager = helper, helper.parent
            task.save(update_fields=["assigned_to", "manager"])
            return TaskAssignment.objects.create(task=task, helper=helper, assigned_at=at)

        def event(actor, a, b, at):
            TaskEvent.objects.create(task=task, actor=actor, from_status=a, to_status=b, created_at=at)

        event(manager_of_task, "", "assigned", at)
        a = assign(helper, at)
        if rng.random() < 0.15:  # rejected, then reassigned to someone else
            at += timedelta(minutes=rng.randint(1, 15))
            a.response, a.responded_at = "rejected", at
            a.rejection_reason = rng.choice(REJECT_REASONS)
            a.save()
            event(helper, "assigned", "rejected", at)
            at += timedelta(minutes=rng.randint(1, 10))
            helper = rng.choice([h for h in team if h != helper])
            event(manager_of_task, "rejected", "assigned", at)
            a = assign(helper, at)

        at += timedelta(minutes=rng.randint(1, 20))
        a.response, a.responded_at = "accepted", at
        a.save()
        task.accepted_at = at
        event(helper, "assigned", "accepted", at)
        at += timedelta(minutes=rng.randint(1, 10))
        task.started_at = at
        event(helper, "accepted", "in_progress", at)
        at += timedelta(minutes=rng.randint(8, 90))
        task.completed_at, task.status = at, Task.Status.COMPLETED
        event(helper, "in_progress", "completed", at)
        task.save()
