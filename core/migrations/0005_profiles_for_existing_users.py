from django.db import migrations


def forwards(apps, schema_editor):
    User = apps.get_model("auth", "User")
    Profile = apps.get_model("core", "Profile")
    for user in User.objects.all():
        Profile.objects.get_or_create(
            user=user, defaults={"email_verified": True, "phone": ""}
        )


def backwards(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0004_emailcode_profile"),
    ]

    operations = [migrations.RunPython(forwards, backwards)]
