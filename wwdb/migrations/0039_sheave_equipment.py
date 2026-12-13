# Sheaves become equipment of their own (#24): where each one is moves to SheaveMove.

import datetime
import decimal

import django.core.validators
import django.db.models.deletion
import wwdb.models
from django.conf import settings
from django.db import migrations, models


def place_existing_sheaves(apps, schema_editor):
    """Each sheave stays on its winch at its position, from before records began (no date),
    so RVSS checks of past cruises still find it."""
    Sheave = apps.get_model('wwdb', 'Sheave')
    SheaveMove = apps.get_model('wwdb', 'SheaveMove')
    for sheave in Sheave.objects.all():
        SheaveMove.objects.create(sheave=sheave, winch_id=sheave.winch_id, position=sheave.position or 1,
                                  notes='On this winch when sheaves became equipment of their own.')


def put_sheaves_back(apps, schema_editor):
    Sheave = apps.get_model('wwdb', 'Sheave')
    SheaveMove = apps.get_model('wwdb', 'SheaveMove')
    for sheave in Sheave.objects.all():
        move = SheaveMove.objects.filter(sheave=sheave, winch__isnull=False).order_by('-id').first()
        if move is None:
            sheave.delete()  # the old sheave had to be on a winch
        else:
            sheave.winch_id, sheave.position = move.winch_id, move.position
            sheave.save()


class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0038_auto_casts'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='sheave',
            name='serial_number',
            field=models.CharField(blank=True, default='', max_length=100, verbose_name='Serial number'),
        ),
        migrations.AddField(
            model_name='sheave',
            name='manufacturer',
            field=models.CharField(blank=True, default='', max_length=100, verbose_name='Manufacturer'),
        ),
        migrations.AddField(
            model_name='sheave',
            name='status',
            field=models.BooleanField(default=True, verbose_name='Active'),
        ),
        migrations.AddField(
            model_name='sheave',
            name='notes',
            field=models.TextField(blank=True, default='', validators=[wwdb.models.validate_commas], verbose_name='Notes'),
        ),
        migrations.CreateModel(
            name='SheaveMove',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('date', models.DateField(blank=True, null=True, validators=[django.core.validators.MaxValueValidator(limit_value=datetime.date.today)], verbose_name='Date')),
                ('position', models.PositiveSmallIntegerField(blank=True, help_text='In the sheave train, from the winch (1) to the water.', null=True, validators=[django.core.validators.MinValueValidator(1)], verbose_name='Position')),
                ('notes', models.TextField(blank=True, default='', validators=[wwdb.models.validate_commas], verbose_name='Notes')),
                ('enteredby', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name='Entered by')),
                ('sheave', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='moves', to='wwdb.sheave', verbose_name='Sheave')),
                ('winch', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='sheave_moves', to='wwdb.winch', verbose_name='Winch')),
            ],
            options={
                'ordering': [models.F('date').asc(nulls_first=True), 'id'],
            },
        ),
        migrations.RunPython(place_existing_sheaves, put_sheaves_back),
        migrations.RemoveField(model_name='sheave', name='winch'),
        migrations.RemoveField(model_name='sheave', name='position'),
        migrations.AlterModelOptions(name='sheave', options={'ordering': ['name', 'id']}),
        migrations.AlterField(
            model_name='sheave',
            name='name',
            field=models.TextField(help_text='e.g. A-frame block, Level wind.', validators=[wwdb.models.validate_commas], verbose_name='Name'),
        ),
    ]
