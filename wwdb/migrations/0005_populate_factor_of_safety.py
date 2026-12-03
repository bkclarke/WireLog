from django.db import migrations


def populate_defaults(apps, schema_editor):
    FactorOfSafety = apps.get_model('wwdb', 'FactorOfSafety')

    # Populate Factor of Safety
    for i in range(11):
        FactorOfSafety.objects.get_or_create(
            factorofsafety=i * 0.5
        )

class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0004_breaktest_pdf_file'),
    ]

    operations = [
        migrations.RunPython(populate_defaults),
    ]
