from django.db import migrations


def add_default_locations(apps, schema_editor):
    Location = apps.get_model('wwdb', 'Location')

    Location.objects.get_or_create(location='Shore')
    Location.objects.get_or_create(location='Ship')


class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0008_insert_common_wire_rope_data'),
    ]

    operations = [
        migrations.RunPython(add_default_locations),
    ]
