# The OpenVDM address and the cruise package, navigation and report theme paths move from
# Setup › Vessel to .env: they describe the installation, and must agree with its mounts.

from django.db import migrations

MOVED = (
    ('openvdm_url', 'OPENVDM_URL'),
    ('cruise_package_dir', 'WIRELOG_CRUISE_PACKAGE_DIR'),
    ('nav_one_minute_path', 'WIRELOG_NAV_ONE_MINUTE_PATH'),
    ('report_theme_path', 'WIRELOG_REPORT_THEME_PATH'),
)


def say_what_moves(apps, schema_editor):
    """The database can't write .env: print each value set, as the line to add to it."""
    SiteSettings = apps.get_model('wwdb', 'SiteSettings')
    lines = []
    for row in SiteSettings.objects.all():
        for field, variable in MOVED:
            value = (getattr(row, field) or '').strip()
            if value:
                lines.append(f"{variable}='{value}'")
    if lines:
        print('\n  These Setup › Vessel settings now belong in .env. Add these lines to it, '
              'then run docker compose up -d:\n    ' + '\n    '.join(lines))


class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0042_openvdm_help_text'),
    ]

    operations = [
        migrations.RunPython(say_what_moves, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='sitesettings',
            name='cruise_package_dir',
        ),
        migrations.RemoveField(
            model_name='sitesettings',
            name='nav_one_minute_path',
        ),
        migrations.RemoveField(
            model_name='sitesettings',
            name='openvdm_url',
        ),
        migrations.RemoveField(
            model_name='sitesettings',
            name='report_theme_path',
        ),
    ]
