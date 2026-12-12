"""python manage.py rvss_checks CRUISE: a cruise's RVSS Appendix A checks, run here and saved
where the cruise's RVSS page shows them (wwdb/rvss_checks.py)."""

from datetime import datetime

from django.core.management.base import BaseCommand, CommandError

from wwdb import rvss_checks
from wwdb.models import Cruise


class Command(BaseCommand):
    help = "Run a cruise's RVSS Appendix A checks (winch-data-processing) and save them."

    def add_arguments(self, parser):
        parser.add_argument('cruise', help='The cruise number, or its id')

    def handle(self, *args, cruise, **options):
        found = Cruise.objects.filter(number=cruise).first()
        if found is None and cruise.isdigit():
            found = Cruise.objects.filter(pk=int(cruise)).first()
        if found is None:
            raise CommandError(f'No cruise {cruise}.')
        started = datetime.now().isoformat(timespec='seconds')
        rvss_checks.write_status(rvss_checks.run_dir(found), {'state': 'running', 'started': started})
        rvss_checks._run_and_save(found, started)
        status = rvss_checks.read_status(found)
        if status['state'] != 'done':
            raise CommandError(status.get('error', 'The run failed.'))
        for run in status['runs']:
            self.stdout.write(f"{run['winch']} / {run['wire']} ({run['first']} to {run['last']}): "
                              f"{run['deployments']} deployments, {run['failed']} checks failed")
        for problem in status['problems']:
            self.stdout.write(self.style.WARNING(problem))
        self.stdout.write(f'Saved in {rvss_checks.run_dir(found) / "output"}')
