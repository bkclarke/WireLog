"""Starting and ending casts from the payout, as the operator "Winch Wench".

The logger (listen_write.py) feeds every reading, before the idle filter and binning, to a
Detector for its winch. The rules follow winch-data-processing's (casts.py), so live casts
and the RVSS checks' deployments agree:
- The package is deployed while the payout exceeds the winch's deploy payout (10 m).
- It's deployed only if the payout crosses into that from at or below it by a step the wire
  could have moved (300 m/min): a payout counter jumping from a stale value isn't a cast.
  Nor is a deployment under way when the logger starts: it picks up as deployed, without
  starting a cast, and can still end one.
- Deployed less than a minute is spooling or a deck test: no cast.
- A dip back under the deploy payout shorter than the winch's time on deck (120 s) stays in
  the cast (a soak near the surface, a tow-yo coming up); the cast ends only after that long.
- The start is put 5 minutes before the payout crossed (for the lift off the deck), but never
  before the winch's previous cast ended.

Operators stay in charge: Start cast and End cast still work. A cast is started only when
none is open on the winch, and an open cast, started by hand or not, is ended only after a
deployment the detector saw.
"""

import logging
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.db import close_old_connections, transaction

MAX_WIRE_SPEED = 300.0  # [m/min] faster payout steps are counter resets
MIN_DEPLOYED = timedelta(seconds=60)  # shorter is spooling or a deck test
LIFT = timedelta(minutes=5)  # the start goes this far back, for the lift off the deck

log = logging.getLogger(__name__)


@dataclass
class Settings:
    """A winch's automatic cast settings (Winch.auto_*)."""
    auto_start: bool = False
    auto_end: bool = False
    payout: float = 10.0  # [m]
    idle_seconds: float = 120.0

    @classmethod
    def of(cls, winch):
        return cls(winch.auto_start_casts, winch.auto_end_casts,
                   winch.auto_cast_payout, winch.auto_cast_idle_seconds)

    @property
    def enabled(self):
        return self.auto_start or self.auto_end


class Detector:
    """One winch's deployments, from its readings in order. `reading` returns 'start' or
    'end' (with the cast's time) when a cast should be started or ended, else None."""

    def __init__(self):
        self.last = None  # (time, payout)
        self.deployed = False
        self.crossed_at = None  # when the payout crossed out, if a start is due
        self.below_since = None  # when the payout came back under, while deployed

    def reading(self, settings, when, payout):
        last, self.last = self.last, (when, payout)
        if payout is None:
            return None
        out = payout > settings.payout

        if last is None or last[1] is None:
            # Picked up part way: deployed or not, but no cast to start
            self.deployed = out
            return None

        if out:
            self.below_since = None
            if not self.deployed:
                seconds = (when - last[0]).total_seconds()
                plausible = seconds > 0 and abs(payout - last[1]) / seconds * 60 <= MAX_WIRE_SPEED
                if last[1] > settings.payout or not plausible:
                    return None  # not a crossing the wire made
                self.deployed = True
                self.crossed_at = when
            if self.crossed_at is not None and when - self.crossed_at >= MIN_DEPLOYED:
                crossed, self.crossed_at = self.crossed_at, None
                return ('start', crossed - LIFT) if settings.auto_start else None
            return None

        if not self.deployed:
            return None
        if self.below_since is None:
            self.below_since = when
        if (when - self.below_since).total_seconds() < settings.idle_seconds:
            return None
        self.deployed = False
        self.below_since = None
        if self.crossed_at is not None:  # back before a minute out: no cast
            self.crossed_at = None
            return None
        return ('end', when) if settings.auto_end else None


def open_cast(winch_id):
    from wwdb.models import Cast
    return (Cast.objects.filter(winch_id=winch_id, startdate__isnull=False, enddate__isnull=True)
            .order_by('-startdate').first())


def start_cast(winch_id, start):
    """Start a cast on the winch as Winch Wench, from `start` but not before its last cast
    ended, unless one is open. Returns the cast started, or None."""
    from wwdb.models import Cast, Winch, WinchOperator
    with transaction.atomic():
        if open_cast(winch_id) is not None:
            return None
        winch = Winch.objects.get(pk=winch_id)
        previous = (Cast.objects.filter(winch=winch, enddate__isnull=False, enddate__lte=datetime.now())
                    .order_by('-enddate').values_list('enddate', flat=True).first())
        if previous is not None and previous > start:
            start = previous
        cast = Cast(winch=winch, startdate=start, startoperator=WinchOperator.automatic(),
                    deploymenttype=winch.auto_cast_deployment_type)
        cast.get_active_wire()
        if cast.wire is None:
            # Winch Wench can't refuse like Start cast does: the use is recorded, for review.
            cast.flagforreview = True
            cast.notes = f'No tension member on {winch}: record the wire move.'
        cast.save()
    log.info('Started cast %s on %s from %s', cast.pk, winch, start)
    return cast


def end_cast(winch_id, end):
    """End the winch's open cast as Winch Wench, with the same steps as End cast. Returns
    the cast ended, or None if none was open."""
    from wwdb import cruise_package
    from wwdb.models import WinchOperator
    cast = open_cast(winch_id)
    if cast is None:
        return None
    cast.enddate = end
    cast.endoperator = WinchOperator.automatic()
    cast.save()
    cast.get_active_wire()
    cast.endcastcal()
    cast.get_cast_duration()
    cast.get_active_length()
    cast.get_active_safeworkingtension()
    cast.get_active_factorofsafety()
    cast.save()
    cruise_package.refresh_after_cast(cast)
    log.info('Ended cast %s on winch %s at %s', cast.pk, winch_id, end)
    return cast


class AutoCasts:
    """The logger's detectors, one per winch. Starting and ending casts runs on a worker
    thread, one at a time, so the database work (end of cast reads MySQL) never holds up
    the readings."""

    def __init__(self):
        self.detectors = {}
        self.settings = {}
        self.lock = threading.Lock()

    def load(self):
        """The winches' settings, from Django (the logger reloads every few seconds)."""
        from wwdb.models import Winch
        self.settings = {w.pk: Settings.of(w) for w in Winch.objects.all()}

    def reading(self, winch_id, when, payout):
        settings = self.settings.get(winch_id)
        if settings is None or not settings.enabled:
            self.detectors.pop(winch_id, None)  # turned off: start afresh when turned on
            return None
        action = self.detectors.setdefault(winch_id, Detector()).reading(settings, when, payout)
        if action is not None:
            threading.Thread(target=self.act, args=(winch_id, *action), daemon=True).start()
        return action

    def act(self, winch_id, action, when):
        with self.lock:
            try:
                cast = (start_cast if action == 'start' else end_cast)(winch_id, when)
                if cast is not None:
                    print(f'Winch Wench {action}ed cast {cast.pk} on winch {winch_id}', flush=True)
            except Exception as error:
                print(f'Automatic cast {action} failed on winch {winch_id}: {error}', flush=True)
            finally:
                close_old_connections()
