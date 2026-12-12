"""Lubrication types: a Setup table that lubrications choose from, in
place of the free-text lube type. Each distinct lube type already
entered becomes a lubrication type, and its lubrications point at it."""
from django.db import migrations, models
import django.db.models.deletion
import wwdb.models


def text_to_types(apps, schema_editor):
    Lubrication = apps.get_model('wwdb', 'Lubrication')
    LubricationType = apps.get_model('wwdb', 'LubricationType')
    for lube in Lubrication.objects.exclude(lubetype__isnull=True):
        name = (lube.lubetype or '').strip()
        if name:
            lube.lubricationtype = LubricationType.objects.get_or_create(name=name)[0]
            lube.save(update_fields=['lubricationtype'])


def types_to_text(apps, schema_editor):
    Lubrication = apps.get_model('wwdb', 'Lubrication')
    for lube in Lubrication.objects.select_related('lubricationtype').exclude(lubricationtype__isnull=True):
        lube.lubetype = lube.lubricationtype.name
        lube.save(update_fields=['lubetype'])


class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0025_retire_with_active_status'),
    ]

    operations = [
        migrations.CreateModel(
            name='LubricationType',
            fields=[
                ('id', models.AutoField(db_column='Id', primary_key=True, serialize=False)),
                ('name', models.TextField(db_column='Name', unique=True, validators=[wwdb.models.validate_commas], verbose_name='Lubrication type')),
            ],
            options={'db_table': 'LubricationType', 'managed': True, 'ordering': ['name']},
        ),
        migrations.AddField(
            model_name='lubrication',
            name='lubricationtype',
            field=models.ForeignKey(blank=True, db_column='LubricationType', null=True, on_delete=django.db.models.deletion.DO_NOTHING, related_name='lubrications', to='wwdb.lubricationtype', verbose_name='Lubrication type'),
        ),
        migrations.RunPython(text_to_types, types_to_text),
        migrations.RemoveField(model_name='lubrication', name='lubetype'),
    ]
