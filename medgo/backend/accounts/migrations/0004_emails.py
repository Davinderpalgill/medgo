from django.db import migrations, models
import django.db.models.functions.text


def fill_emails(apps, schema_editor):
    """Existing accounts sign in by email now: give blank ones <username>@medgo.local."""
    User = apps.get_model("accounts", "User")
    for user in User.objects.filter(email=""):
        user.email = f"{user.username.lower()}@medgo.local"
        user.save(update_fields=["email"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_default_staff_roles")]

    operations = [
        migrations.RunPython(fill_emails, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.UniqueConstraint(
                django.db.models.functions.text.Lower("email"),
                condition=models.Q(("email", ""), _negated=True),
                name="unique_email_ci",
            ),
        ),
    ]
