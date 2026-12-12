"""Label deployment type and winch status "Active" and default it to active.

Only active deployment types and winches are offered when starting a cast
(and, for winches, when assigning a wire), but the field was labelled
"Status" and new records were saved as inactive, so they did not appear on
the cast forms. New records are now active by default.

Records whose status was never set (blank) were also left off the cast
forms; they are made active. Reversing keeps them active, since which ones
were blank is not recorded.
"""

from django.db import migrations, models


def activate_blank_statuses(apps, schema_editor):
    db = schema_editor.connection.alias
    for name in ('DeploymentType', 'Winch'):
        model = apps.get_model('wwdb', name)
        model.objects.using(db).filter(status__isnull=True).update(status=True)


class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0012_winchoperator_name'),
    ]

    operations = [
        migrations.AlterField(
            model_name='deploymenttype',
            name='status',
            field=models.BooleanField(blank=True, db_column='Status', default=True, help_text='Only active deployment types can be chosen for new casts.', null=True, verbose_name='Active'),
        ),
        migrations.AlterField(
            model_name='winch',
            name='status',
            field=models.BooleanField(blank=True, db_column='Status', default=True, help_text='Only active winches can be chosen for new casts and wire assignments.', null=True, verbose_name='Active'),
        ),
        migrations.RunPython(activate_blank_statuses, migrations.RunPython.noop),
    ]
