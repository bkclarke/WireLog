"""Call the winch's UDP id its Controller ID.

The first field of each message is the ID of the winch's LCI-90
controller, which is how the logger tells which controller sent it. The
field is renamed, keeping every winch's value.
"""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0017_winch_udp_id'),
    ]

    operations = [
        migrations.RenameField(model_name='winch', old_name='udp_id', new_name='controller_id'),
        migrations.AlterField(
            model_name='winch',
            name='controller_id',
            field=models.PositiveIntegerField(blank=True, help_text="The ID set on this winch's LCI-90 controller. The controller puts it at the start of each message, which is how the logger tells which controller sent it. Leave blank to use the winch's database id.", null=True, verbose_name='Controller ID'),
        ),
    ]
