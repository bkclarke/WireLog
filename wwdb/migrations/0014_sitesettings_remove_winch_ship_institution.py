"""Move the vessel name and institution from each winch to one site setting.

Every winch on an installation belongs to the same vessel, so ship and
institution were repeated on each winch and could disagree (the UNOLS
report then listed every spelling). They become SiteSettings.vessel_name
and SiteSettings.institution, taken from the value most winches have;
winches with none are ignored.

Reversing copies the site settings back onto every winch.
"""

from collections import Counter

from django.db import migrations, models

import wwdb.models


def most_common(values):
    values = [v.strip() for v in values if v and v.strip()]
    return Counter(values).most_common(1)[0][0] if values else ''


def winches_to_site_settings(apps, schema_editor):
    db = schema_editor.connection.alias
    Winch = apps.get_model('wwdb', 'Winch')
    SiteSettings = apps.get_model('wwdb', 'SiteSettings')
    winches = list(Winch.objects.using(db).values('ship', 'institution'))
    SiteSettings.objects.using(db).update_or_create(pk=1, defaults={
        'vessel_name': most_common(w['ship'] for w in winches),
        'institution': most_common(w['institution'] for w in winches),
    })


def site_settings_to_winches(apps, schema_editor):
    db = schema_editor.connection.alias
    Winch = apps.get_model('wwdb', 'Winch')
    SiteSettings = apps.get_model('wwdb', 'SiteSettings')
    site = SiteSettings.objects.using(db).filter(pk=1).first()
    if site:
        Winch.objects.using(db).update(ship=site.vessel_name or None,
                                       institution=site.institution or None)


class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0013_active_deployments_and_winches'),
    ]

    operations = [
        migrations.CreateModel(
            name='SiteSettings',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('vessel_name', models.TextField(blank=True, default='', help_text='Shown in the header and on reports, e.g. the UNOLS tension member report.', validators=[wwdb.models.validate_commas], verbose_name='Vessel name')),
                ('institution', models.TextField(blank=True, default='', help_text='The institution that operates the vessel.', validators=[wwdb.models.validate_commas], verbose_name='Operating institution')),
            ],
            options={
                'verbose_name': 'Site settings',
                'verbose_name_plural': 'Site settings',
            },
        ),
        migrations.RunPython(winches_to_site_settings, site_settings_to_winches),
        migrations.RemoveField(model_name='winch', name='ship'),
        migrations.RemoveField(model_name='winch', name='institution'),
    ]
