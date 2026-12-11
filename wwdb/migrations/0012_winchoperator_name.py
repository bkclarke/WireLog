"""Give each winch operator one name instead of first, last and user names.

The user name was optional but was the only name shown outside the
operator list (cast dropdowns, cast report, UNOLS and CSV exports), so an
operator without one appeared as "None". Each operator's name becomes
"First Last"; if both are empty, the old user name; if that is empty too,
"Operator <id>". New operators are active by default.

Reversing puts the name back in the user name and splits it into first
and last name at the first space.
"""

from django.db import migrations, models

import wwdb.models


def merge_names(apps, schema_editor):
    WinchOperator = apps.get_model('wwdb', 'WinchOperator')
    for op in WinchOperator.objects.using(schema_editor.connection.alias).all():
        parts = [(op.firstname or '').strip(), (op.lastname or '').strip()]
        op.name = (' '.join(p for p in parts if p)
                   or (op.username or '').strip()
                   or f'Operator {op.pk}')
        op.save(update_fields=['name'])


def split_names(apps, schema_editor):
    WinchOperator = apps.get_model('wwdb', 'WinchOperator')
    for op in WinchOperator.objects.using(schema_editor.connection.alias).all():
        first, _, last = (op.name or '').partition(' ')
        op.firstname, op.lastname, op.username = first, last, op.name
        op.save(update_fields=['firstname', 'lastname', 'username'])


class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0011_remove_zero_factor_of_safety'),
    ]

    operations = [
        migrations.AddField(
            model_name='winchoperator',
            name='name',
            field=models.TextField(db_column='Name', null=True, verbose_name='Name',
                                   validators=[wwdb.models.validate_commas]),
        ),
        migrations.RunPython(merge_names, split_names),
        migrations.RemoveField(model_name='winchoperator', name='firstname'),
        migrations.RemoveField(model_name='winchoperator', name='lastname'),
        migrations.RemoveField(model_name='winchoperator', name='username'),
        migrations.AlterField(
            model_name='winchoperator',
            name='name',
            field=models.TextField(db_column='Name', verbose_name='Name',
                                   validators=[wwdb.models.validate_commas]),
        ),
        migrations.AlterField(
            model_name='winchoperator',
            name='status',
            field=models.BooleanField(blank=True, db_column='Status', default=True,
                                      null=True, verbose_name='Active'),
        ),
        migrations.AlterModelOptions(
            name='winchoperator',
            options={'managed': True, 'ordering': ['name'],
                     'verbose_name_plural': 'WinchOperator'},
        ),
    ]
