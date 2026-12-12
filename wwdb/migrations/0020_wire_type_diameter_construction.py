"""Give wire types a diameter, a construction and a fixed list of cable types.

Existing wire types are filled in from what they already hold:

- Cable type: free text is sorted into Mechanical, Electro-mechanical
  (including coaxial), Electro-optical or Synthetic. Text that fits none
  of them is kept as it was, for someone to choose by hand.
- Diameter (inches): from a name that starts with a size: a fraction such
  as "9/16" or "1 1/4", a decimal such as ".322", or a three-digit
  designation such as "322 EM" (0.322 in).
- Construction: a part number such as "3x19AA" is a strand construction,
  not a part number, and moves to Construction.

Units (lbf, lb/ft) are added to the breaking load and weight labels; the
stored numbers don't change.
"""

import re
from decimal import Decimal

import wwdb.models

from django.db import migrations, models


def cable_type_key(text):
    t = (text or '').strip().lower()
    if not t:
        return None
    if 'optic' in t:
        return 'electro-optical'
    if 'electr' in t or 'coax' in t:
        return 'electro-mechanical'
    if 'synth' in t:
        return 'synthetic'
    if 'mech' in t:
        return 'mechanical'
    return text  # Kept for someone to choose by hand.


def diameter_from_name(name):
    name = (name or '').strip()
    m = re.match(r'^(\d+)\s+(\d+)/(\d+)\b', name)        # 1 1/4
    if m:
        return Decimal(m[1]) + Decimal(m[2]) / Decimal(m[3])
    m = re.match(r'^(\d+)/(\d+)\b', name)                  # 9/16
    if m:
        return Decimal(m[1]) / Decimal(m[2])
    m = re.match(r'^(0?\.\d+)\b', name)                      # .322 or 0.322
    if m:
        return Decimal(m[1])
    m = re.match(r'^(\d{3})(?!\d)', name)                    # 322 EM
    if m:
        return Decimal(m[1]) / 1000
    return None


CONSTRUCTION = re.compile(r'^\s*\d+\s*[xX]\s*\d+')


def fill_in(apps, schema_editor):
    WireRopeData = apps.get_model('wwdb', 'WireRopeData')
    for rope in WireRopeData.objects.using(schema_editor.connection.alias):
        rope.cabletype = cable_type_key(rope.cabletype)
        if rope.diameter is None:
            d = diameter_from_name(rope.name)
            rope.diameter = d.quantize(Decimal('0.0001')) if d is not None else None
        if not rope.construction and CONSTRUCTION.match(rope.manufacturerpartnumber or ''):
            rope.construction, rope.manufacturerpartnumber = rope.manufacturerpartnumber, None
        rope.save()


def put_back(apps, schema_editor):
    """Undo the construction move; the cable type keys read fine as text."""
    WireRopeData = apps.get_model('wwdb', 'WireRopeData')
    for rope in WireRopeData.objects.using(schema_editor.connection.alias):
        if rope.construction and not rope.manufacturerpartnumber:
            rope.manufacturerpartnumber = rope.construction
            rope.save()



class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0019_winch_model_serial_number'),
    ]

    operations = [
        migrations.AddField(
            model_name='wireropedata',
            name='construction',
            field=models.TextField(blank=True, help_text='e.g. 3x19 or 1x19.', null=True, validators=[wwdb.models.validate_commas], verbose_name='Construction'),
        ),
        migrations.AddField(
            model_name='wireropedata',
            name='diameter',
            field=models.DecimalField(blank=True, decimal_places=4, help_text='Nominal diameter in inches, e.g. 0.322.', max_digits=6, null=True, verbose_name='Diameter (in)'),
        ),
        migrations.AlterField(
            model_name='breaktest',
            name='testedbreakingload',
            field=models.IntegerField(blank=True, db_column='TestedBreakingLoad', null=True, verbose_name='Tested breaking load (lbf)'),
        ),
        migrations.AlterField(
            model_name='wireropedata',
            name='cabletype',
            field=models.TextField(blank=True, choices=[('mechanical', 'Mechanical'), ('electro-mechanical', 'Electro-mechanical'), ('electro-optical', 'Electro-optical'), ('synthetic', 'Synthetic')], db_column='CableType', null=True, verbose_name='Cable type'),
        ),
        migrations.AlterField(
            model_name='wireropedata',
            name='name',
            field=models.TextField(db_column='Name', help_text='A short label, e.g. "322 EM" or "9/16 3x19".', null=True, validators=[wwdb.models.validate_commas], verbose_name='Name'),
        ),
        migrations.AlterField(
            model_name='wireropedata',
            name='nominalbreakingload',
            field=models.IntegerField(blank=True, db_column='nominalbreakingload', null=True, verbose_name='Nominal breaking load (lbf)'),
        ),
        migrations.AlterField(
            model_name='wireropedata',
            name='weightperfoot',
            field=models.FloatField(blank=True, db_column='WeightPerFoot', null=True, verbose_name='Weight per foot (lb/ft)'),
        ),
        migrations.RunPython(fill_in, put_back),
    ]
