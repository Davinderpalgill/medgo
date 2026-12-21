"""Departments and in-charges become places, place admins and managers.

Each department's home place gets the department's in-charge as its place admin; that place gets a
manager (another in-charge of the department if there was one, else a new account without a password
that the place admin can send a setup link to); the department's floor staff report to that manager and
the department's tasks belong to that manager. Nothing is deleted from the task history.
"""
from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.db import migrations, models
import django.db.models.deletion


def convert(apps, schema_editor):
    Department = apps.get_model("accounts", "Department")
    User = apps.get_model("accounts", "User")
    Location = apps.get_model("tasks", "Location")
    Task = apps.get_model("tasks", "Task")

    for dept in Department.objects.all().order_by("id"):
        home = Location.objects.filter(department=dept).order_by("id").first()
        if home is None:
            home = Location.objects.create(name=dept.name, department=dept)
        incharges = list(User.objects.filter(role="incharge", department=dept, is_active=True).order_by("id"))
        if not incharges:
            continue  # nobody to put in charge: staff and tasks stay unparented (the admin still sees them)
        boss, extra = incharges[0], incharges[1:]
        boss.role = "place_admin"
        boss.save(update_fields=["role"])
        home.admin = boss
        home.save(update_fields=["admin"])
        for person in extra:
            person.role, person.parent = "manager", boss
            person.save(update_fields=["role", "parent"])
        manager = extra[0] if extra else None
        if manager is None:
            code = dept.code.lower()
            email = f"{code}_m1@medgo.local"
            if User.objects.filter(email__iexact=email).exists():
                email = ""
            manager = User.objects.create(
                username=f"{code}_m1", email=email, first_name=dept.name, last_name="Manager", role="manager",
                parent=boss, password=make_password(None),
            )
        User.objects.filter(role="helper", department=dept).update(parent=manager)
        Task.objects.filter(department=dept).update(manager=manager)

    User.objects.filter(role="incharge").update(role="manager")


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0005_hierarchy_fields"),
        ("tasks", "0003_remove_location_code_remove_location_latitude_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="location",
            name="admin",
            field=models.OneToOneField(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name="place_administered", to=settings.AUTH_USER_MODEL,
                limit_choices_to={"role": "place_admin"},
            ),
        ),
        migrations.AddField(
            model_name="task",
            name="manager",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                related_name="managed_tasks", to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.RunPython(convert, migrations.RunPython.noop),
        migrations.RemoveIndex(model_name="task", name="tasks_task_departm_22225e_idx"),
        migrations.RemoveField(model_name="location", name="incharges"),
        migrations.RemoveField(model_name="location", name="department"),
        migrations.RemoveField(model_name="task", name="department"),
        migrations.AddIndex(
            model_name="task", index=models.Index(fields=["manager", "status"], name="tasks_task_manager_idx"),
        ),
    ]
