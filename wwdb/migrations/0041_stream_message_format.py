# Each UDP stream says what its monitor sends (#25): a message format from wwdb/formats, and
# the device ID when the format has one. The device ID was the winch's controller ID.

from django.db import migrations, models


def stream_device_ids(apps, schema_editor):
    """Every stream is an LCI-90 (the default) with its winch's controller ID, so the logger
    accepts exactly what it did before."""
    UDPStream = apps.get_model('wwdb', 'UDPStream')
    for stream in UDPStream.objects.select_related('winch'):
        controller = stream.winch.controller_id
        stream.device_id = str(controller if controller is not None else stream.winch.pk)
        stream.save(update_fields=['device_id'])


def winch_controller_ids(apps, schema_editor):
    """Back: each winch's controller ID from its first LCI-90 stream's device ID, else its id."""
    Winch = apps.get_model('wwdb', 'Winch')
    UDPStream = apps.get_model('wwdb', 'UDPStream')
    for winch in Winch.objects.all():
        stream = UDPStream.objects.filter(winch=winch, message_format='lci90').exclude(device_id='') \
            .order_by('pk').first()
        winch.controller_id = int(stream.device_id) if stream and stream.device_id.isdigit() else winch.pk
        winch.save(update_fields=['controller_id'])


class Migration(migrations.Migration):

    dependencies = [
        ('wwdb', '0040_load_cells'),
    ]

    operations = [
        migrations.AddField(
            model_name='udpstream',
            name='device_id',
            field=models.CharField(blank=True, help_text="For formats whose messages name the device, e.g. the LCI-90's controller ID. Messages from another device are refused. Leave blank to accept any.", max_length=40, verbose_name='Device ID'),
        ),
        migrations.AddField(
            model_name='udpstream',
            name='message_format',
            field=models.CharField(default='lci90', help_text="The winch monitor's model. Each sends its own message format.", max_length=40, verbose_name='Message format'),
        ),
        migrations.RunPython(stream_device_ids, winch_controller_ids),
        migrations.RemoveField(
            model_name='winch',
            name='controller_id',
        ),
    ]
