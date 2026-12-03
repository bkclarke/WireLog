from django.db import migrations


def populate_ownership_status(apps, schema_editor):
    OwnershipStatus = apps.get_model('wwdb', 'OwnershipStatus')

    for status in ['retired', 'active ownership']:
        OwnershipStatus.objects.get_or_create(
            status=status
        )


class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0005_populate_factor_of_safety'),
    ]

    operations = [
        migrations.RunPython(populate_ownership_status),
    ]
