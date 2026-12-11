"""Remove 0.0 from the factor of safety choices.

0005 seeded 0.0 to 5.0. A factor of safety of 0.0 is never valid: the
safe working tension (absolute breaking load / factor of safety) divides
by it. The row is removed only if no wire uses it, so an install where
someone already chose it keeps its data; those wires should be given a
real factor of safety, after which this can be removed by hand.
"""

from django.db import migrations


def remove_zero(apps, schema_editor):
    FactorOfSafety = apps.get_model('wwdb', 'FactorOfSafety')
    Wire = apps.get_model('wwdb', 'Wire')
    db_alias = schema_editor.connection.alias

    for fos in FactorOfSafety.objects.using(db_alias).filter(factorofsafety=0):
        if Wire.objects.using(db_alias).filter(factorofsafety=fos).exists():
            print(f"\n  Kept factor of safety {fos.factorofsafety}: wires use it.")
            continue
        fos.delete()


def restore_zero(apps, schema_editor):
    FactorOfSafety = apps.get_model('wwdb', 'FactorOfSafety')
    FactorOfSafety.objects.using(schema_editor.connection.alias).get_or_create(
        factorofsafety=0.0
    )


class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0010_require_key_fields'),
    ]

    operations = [
        migrations.RunPython(remove_zero, restore_zero),
    ]
