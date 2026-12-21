from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0005_hierarchy_fields"),
        ("tasks", "0004_hierarchy"),
    ]

    operations = [
        migrations.RemoveField(model_name="user", name="department"),
        migrations.DeleteModel(name="Department"),
    ]
