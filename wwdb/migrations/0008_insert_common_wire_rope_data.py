
from django.db import migrations


def insert_common_wire_rope_data(apps, schema_editor):
    WireRopeData = apps.get_model('wwdb', 'WireRopeData')
    db_alias = schema_editor.connection.alias

    wire_types = [
        {
            'name': '9/16',
            'manufacturer': '',
            'manufacturerpartnumber': '3x19AA',
            'cabletype': 'Mechanical',
            'nominalbreakingload': 32500,
            'weightperfoot': 0.492,
        },
        {
            'name': '681 EO',
            'manufacturer': 'Rochester',
            'manufacturerpartnumber': 'A302351',
            'cabletype': '681 Electric-Optical',
            'nominalbreakingload': 42000,
            'weightperfoot': 0.747,
        },
        {
            'name': '680 EM',
            'manufacturer': 'Rochester',
            'manufacturerpartnumber': 'A301241',
            'cabletype': 'Coaxial',
            'nominalbreakingload': 37000,
            'weightperfoot': 0.693,
        },
        {
            'name': '322 EM',
            'manufacturer': 'Rochester',
            'manufacturerpartnumber': 'A201592',
            'cabletype': 'Electric-Mechanical',
            'nominalbreakingload': 10000,
            'weightperfoot': 0.175,
        },
        {
            'name': '1/4',
            'manufacturer': 'MacWhyte',
            'manufacturerpartnumber': '3x19AA',
            'cabletype': 'Mechanical',
            'nominalbreakingload': 6750,
            'weightperfoot': 0.0997,
        },
    ]

    for wire in wire_types:
        WireRopeData.objects.using(db_alias).get_or_create(
            name=wire['name'],
            manufacturer=wire['manufacturer'],
            defaults={
                'manufacturerpartnumber': wire['manufacturerpartnumber'],
                'cabletype': wire['cabletype'],
                'nominalbreakingload': wire['nominalbreakingload'],
                'weightperfoot': wire['weightperfoot'],
            }
        )


class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0007_populate_common_wire_rope_data'),
    ]

    operations = [
        migrations.RunPython(insert_common_wire_rope_data),
    ]
