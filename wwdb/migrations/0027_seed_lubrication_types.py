"""Starting lubrication types: Grignard products named by the UNOLS Wire
Pool (2015 maintenance policy, 2024 RVSS training) and WHOI's R/V Oceanus
winch and wire page. Existing entries are kept; unapplying keeps them too,
since lubrications may use them."""
from django.db import migrations

NAMES = ['Grignard OLL-D-2', 'Grignard PreLube 19', 'Grignard StranCore', 'Grignard PreLube 6']


def seed(apps, schema_editor):
    LubricationType = apps.get_model('wwdb', 'LubricationType')
    for name in NAMES:
        LubricationType.objects.get_or_create(name=name)


class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0026_lubrication_types'),
    ]

    operations = [
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
