"""python manage.py simulate_winch: a simulated LCI-90 feed, to see WireLog work without a winch.

Sends `<controller id>,<YYYY-mm-dd HH:MM:SS>,<payout m>,<speed m/min>,<tension lbs>` over UDP to
the logger, as the winch display does, `--rate` times a second, forever: idle on deck, then a
cast (lower to `--depth`, a short soak, haul back), then idle again. The tension is the
package's weight, the wire's weight in water, drag while the wire moves and the ship's heave; on
the way up it now and then snatches, past the alarm setpoint and sometimes the safe working
tension, so every band of the live dashboard's gauge shows.

    --demo-setup   gives the winch a demo tension member (SIM-DEMO: 322 EM, factor of safety 2.5,
                   safe working tension 4000 lbs, wet end tag 0 m and dry end tag 3000 m from a
                   demo termination), a break test, a calibration (alarm 3500 lbs)
                   and a cruise covering today, so the gauge, reports and RVSS checks have limits
    --auto-casts   starts and ends a cast in WireLog for each simulated deployment, as the
                   operator would with Start cast and End cast. Not needed when the winch starts
                   and ends casts itself (Winch Wench, in its logging settings): left to it then
    --clean        stops nothing, sends nothing: deletes everything the simulator made (the demo
                   records, its casts and Winch Wench's on the demo tension member, and the
                   readings it logged into MySQL)

What it makes is listed in persistent/simulator_records.json, which --clean reads.
Run it in a container of its own, so restarting web doesn't stop it:

    docker compose run -d --rm --no-deps --name wirelog-simulator web \
        python -u manage.py simulate_winch --demo-setup --auto-casts
    docker logs -f wirelog-simulator                          # what it's doing
    docker stop wirelog-simulator                             # stop
    docker compose exec web python manage.py simulate_winch --clean

A cast it started and couldn't end (it was stopped mid-cast) is ended when it next starts, or
deleted by --clean.
"""

import json
import math
import random
import socket
import time
from datetime import date, datetime, timedelta, timezone

import mysql.connector
from django.conf import settings
from django.db.models import Q
from django.core.management.base import BaseCommand, CommandError

from wwdb import formats
from wwdb.models import (
    Breaktest, Calibration, Cast, Cruise, CutbackRetermination, DeploymentType, FactorOfSafety,
    TerminationType, Winch, Wire, WireLocation, WireRopeData,
)

RECORDS = settings.BASE_DIR / 'persistent' / 'simulator_records.json'
DEMO = 'SIM-DEMO'


def load_records():
    try:
        return json.loads(RECORDS.read_text())
    except (OSError, ValueError):
        return {}


def save_records(records):
    RECORDS.write_text(json.dumps(records, indent=1))


def remember(records, kind, pk):
    """Add a record to the list --clean reads. Merged with the file as it is now, so a
    record another run added meanwhile (e.g. --demo-setup while one is sending) is kept."""
    for kind_on_disk, pks in load_records().items():
        if isinstance(pks, list):
            records[kind_on_disk] = sorted(set(records.get(kind_on_disk, [])) | set(pks))
        else:
            records.setdefault(kind_on_disk, pks)
    records.setdefault(kind, [])
    if pk not in records[kind]:
        records[kind].append(pk)
    save_records(records)


class Profile:
    """One deployment after another: where the wire is at each moment, in seconds since the
    deployment's start. Speeds in m/min, positive paying out."""

    def __init__(self, depth, speed, idle, soak):
        self.depth, self.speed, self.idle, self.soak = depth, speed, idle, soak
        self.ramp = 20.0  # [s] to reach full speed
        self.travel = depth / (speed / 60) + self.ramp / 2  # [s] each way: half speed through the ramps
        self.length = idle + self.travel + soak + self.travel + idle

    def at(self, t):
        """(phase, payout m, speed m/min) at t seconds into the cycle."""
        t %= self.length
        if t < self.idle:
            return 'idle', 0.0, 0.0
        t -= self.idle
        if t < self.travel:
            return ('lowering',) + self._leg(t)
        t -= self.travel
        if t < self.soak:
            return 'soak', self.depth, 0.0
        t -= self.soak
        if t < self.travel:
            payout, speed = self._leg(t)
            return 'hauling', self.depth - payout, -speed
        return 'idle', 0.0, 0.0

    def _leg(self, t):
        """(distance m, speed m/min) t s into a leg: ramp up, run, ramp down."""
        v = self.speed / 60  # m/s
        run = self.travel - self.ramp  # time at full speed, between the half ramps
        if t < self.ramp / 2:
            s = v * t * t / self.ramp
            return s, 60 * v * (2 * t / self.ramp)
        if t < self.ramp / 2 + run:
            return v * self.ramp / 4 + v * (t - self.ramp / 2), self.speed
        left = self.travel - t
        return self.depth - v * left * left / self.ramp, 60 * v * (2 * left / self.ramp)


class Command(BaseCommand):
    help = 'Send a simulated winch feed to the logger (see the module docstring).'

    def add_arguments(self, parser):
        parser.add_argument('--winch', type=int, default=1, help='Winch id (default 1)')
        parser.add_argument('--host', default='logger', help="The logger's address (default logger)")
        parser.add_argument('--port', type=int, help="The winch's UDP port (default its first enabled stream's)")
        parser.add_argument('--rate', type=float, default=10, help='Readings a second (default 10)')
        parser.add_argument('--depth', type=float, default=600, help='Deepest payout, m (default 600)')
        parser.add_argument('--speed', type=float, default=60, help='Winch speed, m/min (default 60)')
        parser.add_argument('--idle', type=float, default=180,
                            help="Seconds on deck between casts (default 180: past automatic casts' 120 s time on deck)")
        parser.add_argument('--soak', type=float, default=60, help='Seconds at depth (default 60)')
        parser.add_argument('--demo-setup', action='store_true', help='Give the winch demo limits and a cruise')
        parser.add_argument('--auto-casts', action='store_true', help='Start and end a cast for each deployment')
        parser.add_argument('--format', choices=sorted(formats.FORMATS),
                            help="Message format to send (default the stream's; see wwdb/formats)")
        parser.add_argument('--device-id', help="Device ID in each message (default the stream's)")
        parser.add_argument('--clean', action='store_true', help='Delete everything the simulator made')

    def handle(self, *args, **opts):
        if opts['clean']:
            return self.clean()
        winch = Winch.objects.filter(pk=opts['winch']).first()
        if winch is None:
            raise CommandError(f"No winch {opts['winch']}.")
        stream = winch.udp_streams.filter(enabled=True).first()
        port = opts['port'] or (stream.port if stream else None)
        if port is None:
            raise CommandError(f'{winch.name} has no enabled UDP stream: add one on its page, or give --port.')
        opts['format'] = formats.get(opts['format'] or (stream.message_format if stream else formats.DEFAULT))
        if opts['device_id'] is None:
            opts['device_id'] = (stream.device_id if stream else '') or str(winch.pk)
        records = load_records()
        if 'first_reading_id' not in records:
            records['first_reading_id'] = self.max_reading_id() + 1
            records['winch_id'] = winch.pk
            save_records(records)
        if opts['demo_setup']:
            self.demo_setup(winch, records)
        for cast in Cast.objects.filter(pk__in=records.get('casts', []), enddate__isnull=True):
            self.stdout.write(f'Ending cast {cast.pk}, left open when the simulator last stopped.')
            self.end_cast(cast)
        if opts['auto_casts'] and (winch.auto_start_casts or winch.auto_end_casts):
            self.stdout.write('The winch starts or ends casts automatically (Winch Wench): '
                              '--auto-casts left to it.')
            opts['auto_casts'] = False
        self.run(winch, opts, port, records)

    # -- The feed

    def run(self, winch, opts, port, records):
        profile = Profile(opts['depth'], opts['speed'], opts['idle'], opts['soak'])
        wire = winch.active_wire
        per_metre = 2.0  # [lbs/m] the wire's weight in water (heavy, so a short cast nears the limits)
        package = 1100.0  # [lbs] the CTD in water
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        period = 1 / opts['rate']
        self.stdout.write(
            f"Sending {winch.name} as {opts['format'].name} (device {opts['device_id']}) to {opts['host']}:{port} at "
            f"{opts['rate']:g} Hz: casts to {opts['depth']:g} m at {opts['speed']:g} m/min, "
            f"{profile.length / 60:.1f} min each. Tension member: {wire or 'none'}.")
        start = time.monotonic()
        snatch_until, snatch_size = -1.0, 0.0
        phase_was, cast = None, None
        cycle_was = -1
        tick = 0
        while True:
            t = time.monotonic() - start
            cycle = int(t // profile.length)
            phase, payout, speed = profile.at(t)
            if cycle != cycle_was:
                cycle_was = cycle
                # This cast's biggest snatch: past the alarm on most casts, past the SWT on some
                snatch_size = random.choice((300, 900, 900, 1400))
            heave = 120 * math.sin(2 * math.pi * t / 9) + 40 * math.sin(2 * math.pi * t / 3.7)
            in_water = payout > 2
            tension = 350 + (package + per_metre * payout if in_water else 0)
            tension += 2.2 * speed * -1 if in_water else 0  # drag: more hauling, less lowering
            tension += heave * min(payout / 50, 1)
            if phase == 'hauling' and snatch_until < t and random.random() < 0.005 * period:  # about 3 a haul
                snatch_until = t + 2.5
            if t < snatch_until:
                tension += snatch_size * math.sin(math.pi * (snatch_until - t) / 2.5)
            tension += random.gauss(0, 8)
            now = datetime.now(timezone.utc)
            message = opts['format'].encode(
                formats.Reading(payout=payout, speed=speed, tension=tension, time=now), opts['device_id'])
            sock.sendto(message.encode(), (opts['host'], port))

            if opts['auto_casts'] and phase != phase_was:
                if phase == 'lowering':
                    cast = self.start_cast(winch, records)
                elif phase == 'idle' and phase_was == 'hauling' and cast is not None:
                    time.sleep(2)  # Let the logger write the last readings
                    self.end_cast(cast)
                    cast = None
            if phase != phase_was:
                self.stdout.write(f'{now:%H:%M:%S} {phase}')
                phase_was = phase
            tick += 1
            time.sleep(max(0.0, start + tick * period - time.monotonic()))

    def start_cast(self, winch, records):
        cast = Cast(winch=winch, deploymenttype=DeploymentType.objects.filter(name='CTD Cast').first(),
                    notes='Simulated cast (simulate_winch)')
        cast.startcast_get_datetime()
        cast.get_active_wire()
        cast.save()
        remember(records, 'casts', cast.pk)
        self.stdout.write(f'  started cast {cast.pk}')
        return cast

    def end_cast(self, cast):
        cast.refresh_from_db()
        if cast.enddate is not None:  # Ended by hand meanwhile
            return
        cast.endcast_get_datetime()
        cast.save()
        cast.get_active_wire()
        cast.endcastcal()
        cast.get_cast_duration()
        cast.get_active_length()
        cast.get_active_safeworkingtension()
        cast.get_active_factorofsafety()
        cast.save()
        from wwdb import cruise_package
        cruise_package.refresh_after_cast(cast)
        self.stdout.write(f'  ended cast {cast.pk}: max tension {cast.maxtension} lbs, payout {cast.maxpayout} m')

    # -- Demo records

    def demo_setup(self, winch, records):
        """Demo limits for the winch, unless it has a tension member already."""
        today = date.today()
        if winch.active_wire is None:
            rope = WireRopeData.objects.filter(name='322 EM', nominalbreakingload__isnull=False).first()
            if rope is None:
                rope = WireRopeData.objects.create(
                    name=f'{DEMO} 322 EM', cabletype=WireRopeData.ELECTRO_MECHANICAL,
                    nominalbreakingload=10000, diameter='0.322')
                remember(records, 'wire_types', rope.pk)
            fs, _ = FactorOfSafety.objects.get_or_create(factorofsafety=2.5)
            wire = Wire.objects.create(nsfid=DEMO, wirerope=rope, factorofsafety=fs, dryendtag=3000,
                                       notes='Demo tension member (simulate_winch)')
            remember(records, 'wires', wire.pk)
            move = WireLocation.objects.create(wireid=wire, winch=winch, date=today - timedelta(days=1))
            remember(records, 'wire_moves', move.pk)
            test = Breaktest.objects.create(wire=wire, date=today - timedelta(days=60),
                                            testedbreakingload=rope.nominalbreakingload)
            remember(records, 'break_tests', test.pk)
            self.stdout.write(f'Put demo tension member {DEMO} on {winch.name} '
                              f'(safe working tension {wire.safe_working_tension:,.0f} lbs).')
        wire = winch.active_wire
        if wire is not None and wire.nsfid == DEMO and wire.active_wetendtag is None:
            # Where its meter marks start: the live page and end of cast count from the wet end
            # tag to give the meter mark at the block.
            cut = CutbackRetermination.objects.create(
                wire=wire, date=today - timedelta(days=60), end=CutbackRetermination.WET, wetendtag=0,
                dryendtag=wire.dryendtag, lengthaftercutback=wire.dryendtag, operator='Demo',
                terminationtype=TerminationType.objects.first(),
                notes='Demo termination (simulate_winch)')
            remember(records, 'cutbacks', cut.pk)
            self.stdout.write(f'Recorded a demo termination on {DEMO}: wet end tag 0 m, dry end tag {wire.dryendtag} m.')
        cell = winch.load_cell_on()
        if cell is None:
            from wwdb.models import LoadCell, LoadCellMove
            cell = LoadCell.objects.create(name=f'Load pin ({DEMO})', capacity=10000)
            LoadCellMove.objects.create(load_cell=cell, winch=winch, date=today - timedelta(days=60),
                                        notes='Demo load cell (simulate_winch)')
            remember(records, 'load_cells', cell.pk)  # its installs go with it
        if not winch.calibrations_on().exists():
            calibration = Calibration.objects.create(winch=winch, load_cell=cell, date=today - timedelta(days=30),
                                                     alarmsetpoint=3500, tensionmonitoringaccuracy=2.0)
            remember(records, 'calibrations', calibration.pk)
            self.stdout.write('Added a demo calibration: alarm setpoint 3500 lbs.')
        if not winch.tension_display_rate:
            winch.tension_monitoring_system = winch.tension_monitoring_system or 'LCI-90i (simulated)'
            winch.tension_display_rate = 10
            winch.save(update_fields=['tension_monitoring_system', 'tension_display_rate'])
        if not winch.sheave_train():
            from wwdb.models import Sheave, SheaveMove
            for position, name in enumerate(('Level wind', 'A-frame block'), start=1):
                sheave = Sheave.objects.create(name=f'{name} ({DEMO})', tread_diameter=16, groove_width='0.4')
                SheaveMove.objects.create(sheave=sheave, winch=winch, position=position, date=today - timedelta(days=1),
                                          notes='Demo sheave (simulate_winch)')
                remember(records, 'sheaves', sheave.pk)  # its moves go with it
        if not Cruise.objects.filter(startdate__lte=today, enddate__gte=today).exists():
            cruise = Cruise.objects.create(number=DEMO, name='Simulated cruise', chief_scientist='Demo',
                                           startdate=today, enddate=today + timedelta(days=7))
            remember(records, 'cruises', cruise.pk)
            self.stdout.write(f'Added cruise {DEMO} from {today} for a week.')

    # -- Cleaning up

    def max_reading_id(self):
        conn = mysql.connector.connect(**settings.WINCH_DATA_DB)
        try:
            cursor = conn.cursor()
            cursor.execute('SELECT COALESCE(MAX(id), 0) FROM winch_data')
            return int(cursor.fetchone()[0])
        finally:
            conn.close()

    def clean(self):
        records = load_records()
        if not records:
            self.stdout.write('Nothing to clean: the simulator has made nothing.')
            return
        from wwdb.models import LoadCell, Sheave
        for kind, model in (('casts', Cast), ('break_tests', Breaktest), ('cutbacks', CutbackRetermination),
                            ('wire_moves', WireLocation),
                            ('calibrations', Calibration), ('load_cells', LoadCell), ('sheaves', Sheave),
                            ('wires', Wire),
                            ('wire_types', WireRopeData), ('cruises', Cruise)):
            found = model.objects.filter(pk__in=records.get(kind, []))
            if model is Cast:  # and those Winch Wench made on the demo tension member
                found = Cast.objects.filter(Q(pk__in=records.get(kind, [])) | Q(wire__in=records.get('wires', [])))
            count, _ = found.delete()
            if count:
                self.stdout.write(f'Deleted {count} {kind.replace("_", " ")}.')
        if 'first_reading_id' in records:
            conn = mysql.connector.connect(**settings.WINCH_DATA_DB)
            try:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM winch_data WHERE winch_id = %s AND id >= %s',
                               (records['winch_id'], records['first_reading_id']))
                conn.commit()
                self.stdout.write(f'Deleted {cursor.rowcount} simulated readings from MySQL.')
            finally:
                conn.close()
        RECORDS.unlink(missing_ok=True)
        self.stdout.write('The winch\'s monitoring settings (display rate, system) were left as they are.')
