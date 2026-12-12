"""Give each winch an editable UDP id.

The first field of every UDP message identifies the winch. It had to be
the winch's database id, which nobody can choose or change, so a winch's
data system had to be set to whatever WireLog assigned. Now each winch
has a UDP id the logger matches instead; readings are still stored under
the database id.

Existing winches start with their database id, so the messages their
senders already send keep matching.
"""

from django.db import migrations, models
from django.db.models import F


def udp_id_from_database_id(apps, schema_editor):
    Winch = apps.get_model('wwdb', 'Winch')
    Winch.objects.using(schema_editor.connection.alias).filter(
        udp_id__isnull=True).update(udp_id=F('pk'))


class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0016_vessel_name_help_text'),
    ]

    operations = [
        migrations.AddField(
            model_name='winch',
            name='udp_id',
            field=models.PositiveIntegerField(blank=True, help_text="The number at the start of each UDP message this winch sends. Leave blank to use the winch's database id.", null=True, verbose_name='UDP id'),
        ),
        migrations.RunPython(udp_id_from_database_id, migrations.RunPython.noop),
    ]
