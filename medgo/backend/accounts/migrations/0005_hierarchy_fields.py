from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("accounts", "0004_emails")]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="role",
            field=models.CharField(
                choices=[("admin", "Admin"), ("place_admin", "Place admin"), ("manager", "Manager"),
                         ("helper", "Floor staff")],
                default="helper", max_length=12,
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="parent",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                related_name="team", to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
