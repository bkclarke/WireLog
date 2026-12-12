"""python manage.py cast_positions CRUISE [--file PATH]: give a cruise's casts their positions
from nav-qa-processing's one-minute file (cast_positions.py)."""

from django.core.management.base import BaseCommand, CommandError

from wwdb import cast_positions, reports
from wwdb.models import Cruise


class Command(BaseCommand):
    help = "Set a cruise's cast positions from its <CRUISE>_1min.geoCSV."

    def add_arguments(self, parser):
        parser.add_argument('cruise', help='The cruise number, or its id')
        parser.add_argument('--file', help="A one-minute file to read instead of the cruise's own")

    def handle(self, *args, cruise, file=None, **options):
        found = Cruise.objects.filter(number=cruise).first()
        if found is None and cruise.isdigit():
            found = Cruise.objects.filter(pk=int(cruise)).first()
        if found is None:
            raise CommandError(f'No cruise {cruise}.')
        casts = reports.cruise_report(found).casts
        try:
            if file:
                track = cast_positions.read_track(file)
                placed = cast_positions.set_positions(casts, track)
            else:
                placed, track = cast_positions.load_cruise_positions(found, casts)
        except cast_positions.NavFileError as error:
            raise CommandError(str(error)) from None
        self.stdout.write(f'{placed} of {len(casts)} casts have positions, from {track.path} ({len(track)} fixes).')
