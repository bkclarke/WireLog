"""Fill in the wet and dry end tags of casts that never got them.

End of cast only stored them when the winch database couldn't be read.
Each cast gets the tags its tension member had when the cast started (as
Cast.tags_in_force works them out). Tags a cast already has are kept.
"""
from django.db import migrations


def tags_in_force(cast, Cutback):
    wire = cast.wire
    cutbacks = Cutback.objects.filter(wire=wire)
    if cast.startdate is not None:
        cutbacks = cutbacks.filter(date__lte=cast.startdate.date())
    previous = cutbacks.order_by('date', 'id').last()
    if previous is None:
        return None, wire.dryendtag
    dry = previous.dryendtag if previous.dryendtag is not None else wire.dryendtag
    return previous.wetendtag, dry


def backfill(apps, schema_editor):
    Cast = apps.get_model('wwdb', 'Cast')
    Cutback = apps.get_model('wwdb', 'CutbackRetermination')
    casts = (Cast.objects.filter(wire__isnull=False)
             .filter(wetendtag__isnull=True) | Cast.objects.filter(
                 wire__isnull=False, dryendtag__isnull=True))
    for cast in casts.select_related('wire'):
        wet, dry = tags_in_force(cast, Cutback)
        changed = []
        if cast.wetendtag is None and wet is not None:
            cast.wetendtag = wet
            changed.append('wetendtag')
        if cast.dryendtag is None and dry is not None:
            cast.dryendtag = dry
            changed.append('dryendtag')
        if changed:
            cast.save(update_fields=changed)


class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0031_maintenance_operator'),
    ]

    operations = [
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
