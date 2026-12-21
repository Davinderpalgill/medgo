from django.db import migrations

DEFAULT_ROLES = ["Helper", "Courier", "Wardboy"]


def create_roles(apps, schema_editor):
    StaffRole = apps.get_model("accounts", "StaffRole")
    User = apps.get_model("accounts", "User")
    roles = {name: StaffRole.objects.get_or_create(name=name)[0] for name in DEFAULT_ROLES}
    User.objects.filter(role="helper", staff_role__isnull=True).update(staff_role=roles["Helper"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_staffrole_alter_user_role_user_staff_role")]

    operations = [migrations.RunPython(create_roles, migrations.RunPython.noop)]
