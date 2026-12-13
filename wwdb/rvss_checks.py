"""RVSS Appendix A checks for a cruise, by winch-data-processing, on WireLog's own records.

winch-data-processing (OceanDataTools) finds the deployments in a winch's tension and payout,
checks them and the winch's setup against RVSS Appendix A, and writes a wire log, the checks,
figures and a PDF. Here it reads no files: its config is built from WireLog's records and its
data straight from MySQL.

- Config (`make_config`): the cruise, SiteSettings (vessel, institution, contact), the winch
  (manufacturer, model, tension monitoring, sheave train), the tension member (its wire type's
  kind, nominal breaking load, diameters, its factor of safety and the break tests up to the
  run's last day) and the winch's latest calibration (date, accuracy, alarm setpoint).
- Data (`read_winch_data`): the winch's readings over the run's days, idle ones dropped as they
  are read (winch-data-processing's `idle.Settler`), so a month at 10 Hz fits in memory.
- A winch whose tension member changed during the cruise is run once for each tension member,
  over the days it was on the winch.
- Times: the logger's receive time (`received_at`, milliseconds, the server's clock) when
  every reading of the run has one, else the display's (`date_time`), which the LCI-90 sends
  in whole seconds: several readings a second then share a time, so the logging rate and gap
  checks can't be made and are reported n/a, not failed.
- So are they when WireLog's logger thins a winch's data (idle thresholds or binning).

Runs are saved under persistent/rvss/<cruise id>/ (`start_run` runs one in a thread, so a
long cruise doesn't hold up the web page; `run_cruise` runs it in the caller, for the
rvss_checks command).
"""

import json
import logging
import shutil
import threading
from dataclasses import replace
from datetime import date, datetime, time as dt_time, timedelta
from pathlib import Path

import mysql.connector
import numpy as np
from django.conf import settings
from django.db import connection as django_connection

from .models import Breaktest, Calibration, Cast, SiteSettings, Winch, WireRopeData

logger = logging.getLogger(__name__)

RUNS_DIR = settings.BASE_DIR / 'persistent' / 'rvss'
# A run still marked running after this long died with its process.
STALE_RUN = timedelta(hours=2)
FETCH_ROWS = 200_000

THINNED_CHECKS = ('Tension logging rate', 'Gaps in the tension record')

_lock = threading.Lock()


class NotReady(Exception):
    """What WireLog's records are missing for a run; the message says what to enter."""


def wdp():
    """winch-data-processing's modules, imported when first used: matplotlib and the rest load
    only for a run."""
    from winch_data_processing import casts, checks, config, formats, idle, rawdata, reports, theme
    return casts, checks, config, formats, idle, rawdata, reports, theme


def kind_of(wirerope):
    from winch_data_processing.rvss import Kind
    return {
        WireRopeData.MECHANICAL: Kind.WIRE_ROPE,
        WireRopeData.ELECTRO_MECHANICAL: Kind.CABLE,
        WireRopeData.ELECTRO_OPTICAL: Kind.CABLE,
        WireRopeData.SYNTHETIC: Kind.SYNTHETIC,
    }.get(wirerope.cabletype)


def _float(value):
    return float(value) if value is not None else None


def tension_member(wire, until):
    """winch-data-processing's TensionMember for a WireLog tension member, with its dated break
    tests up to `until`. Raises NotReady naming what's missing."""
    _, _, config, *_ = wdp()
    missing = []
    rope = wire.wirerope
    if rope is None:
        missing.append('a wire type')
    else:
        if kind_of(rope) is None:
            missing.append(f'a cable type on wire type {rope}')
        if not rope.nominalbreakingload:
            missing.append(f'a nominal breaking load on wire type {rope}')
    if not wire.factorofsafety_id:
        missing.append('a factor of safety')
    if missing:
        raise NotReady(f'Tension member {wire} needs {", ".join(missing)}.')
    tests = tuple(
        config.BreakTest(t.date, float(t.testedbreakingload))
        for t in Breaktest.objects.filter(wire=wire, date__isnull=False, date__lte=until,
                                          testedbreakingload__isnull=False).order_by('date', 'id'))
    return config.TensionMember(
        id=str(wire.nsfid or wire.pk), kind=kind_of(rope),
        nominal_breaking_load=float(rope.nominalbreakingload),
        factor_of_safety=float(wire.factorofsafety.factorofsafety),
        description=rope.name or '', diameter=_float(rope.diameter),
        largest_wire_diameter=_float(rope.largest_wire_diameter), break_tests=tests)


def monitoring(winch, until):
    """The winch's tension monitoring on `until`: the load cell measuring it then, where it
    is, and that load cell's latest calibration (#26)."""
    _, _, config, *_ = wdp()
    calibration = (winch.calibrations_on(until).filter(date__isnull=False)
                   .order_by('date', 'id').last())
    where = winch.measuring_point(until)
    if where and 'load cell' not in where.lower():
        where = f'load cell {where}'  # say what it is, on the report
    return config.Monitoring(
        system=', '.join(part for part in (winch.tension_monitoring_system, where) if part),
        display_rate=winch.tension_display_rate,
        last_calibration=calibration.date if calibration else None,
        accuracy=calibration.tensionmonitoringaccuracy if calibration else None,
        alarm_tension=_float(calibration.alarmsetpoint) if calibration else None)


def make_config(cruise, winch, wire, first, last):
    """The config of one run: one winch and the tension member on it from day `first` to
    `last`."""
    _, _, config, *_ = wdp()
    site = SiteSettings.load()
    member = tension_member(wire, last)
    from winch_data_processing import rvss
    try:
        rvss.table_for(member.kind, member.factor_of_safety)
    except rvss.StandardError as error:
        raise NotReady(f'Tension member {wire}: {error}') from None
    return config.Config(
        cruise_id=str(cruise.number), winch_name=winch.name or f'winch {winch.pk}',
        cruise_name=cruise.name, cruise_pi=cruise.chief_scientist, cruise_location=cruise.location,
        tension_member=member,
        # Not read: the readings come from MySQL (read_winch_data).
        data=config.DataSource(format='delimited', files='MySQL winch_data table'),
        vessel_name=site.vessel_name, contact_institution=site.institution,
        contact_email=site.contact_email,
        winch_manufacturer=winch.manufacturer or '', winch_model=winch.model or '',
        cruise_start=first, cruise_end=last,
        # The sheave train on the run's last day, as for the tension member
        sheaves=tuple(config.Sheave(s.name, float(s.tread_diameter), _float(s.groove_width))
                      for s in winch.sheave_train(last)),
        monitoring=monitoring(winch, last))


def thinned(winch):
    """Why the stored readings aren't every reading the winch sent, or None. From the winch's
    logging settings now: they may have differed during the cruise."""
    reasons = []
    if winch.logging_tension_threshold or winch.logging_speed_threshold:
        reasons.append('idle readings are dropped')
    if winch.logging_binning_enabled:
        reasons.append(f'readings are binned every {winch.logging_bin_seconds} s')
    return ' and '.join(reasons) or None


def time_column(winch_id, start, end, db=None):
    """'received_at' when every reading from `start` to `end` (by the display's time) has a
    receive time, else 'date_time'."""
    conn = mysql.connector.connect(**(db or settings.WINCH_DATA_DB), connection_timeout=10)
    try:
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT COUNT(*), COUNT(received_at) FROM winch_data '
                           'WHERE winch_id = %s AND date_time BETWEEN %s AND %s', (winch_id, start, end))
        except mysql.connector.Error:
            return 'date_time'  # No received_at column yet.
        total, received = cursor.fetchone()
        return 'received_at' if total and total == received else 'date_time'
    finally:
        conn.close()


def read_winch_data(winch_id, start, end, thresholds, db=None, column='date_time'):
    """winch-data-processing's WinchData from a winch's readings from `start` to `end` by
    `column` (date_time or received_at), idle ones dropped as they're read (none find_casts
    needs). Times are taken as UTC."""
    _, _, _, formats, idle, rawdata, *_ = wdp()
    assert column in ('date_time', 'received_at')
    conn = mysql.connector.connect(**(db or settings.WINCH_DATA_DB), connection_timeout=10)
    try:
        cursor = conn.cursor()
        cursor.execute("SET time_zone = '+00:00'")
        where = f'WHERE winch_id = %s AND {column} BETWEEN %s AND %s'
        cursor.execute(f'SELECT COUNT(*) FROM winch_data {where}', (winch_id, start, end))
        (count,) = cursor.fetchone()
        out = formats.Columns(max(count, 1))
        settler = idle.Settler(out, thresholds)
        cursor.execute(
            f'SELECT UNIX_TIMESTAMP({column}), tension, payout, speed FROM winch_data '
            f'{where} ORDER BY {column}, id', (winch_id, start, end))
        while rows := cursor.fetchmany(FETCH_ROWS):
            columns = np.array(rows, dtype=float).T  # NULLs become NaN
            begin = out.size
            out.extend((columns[0] * 1e9).astype('int64').astype('datetime64[ns]'),
                       columns[1], columns[2], columns[3])
            settler.add(begin)
        envelope = settler.finish()
    finally:
        conn.close()
    n = out.size
    return rawdata.WinchData(
        time=out.time[:n].copy(), tension=out.tension[:n].copy(), payout=out.payout[:n].copy(),
        speed=out.speed[:n].copy(), records=count, envelope=envelope)


def segments(winch, first, last):
    """[(tension member, first day, last day)]: who was on the winch, day by day."""
    runs = []
    day = first
    while day <= last:
        wire = winch.wire_on(day)
        if runs and runs[-1][0] == wire:
            runs[-1][2] = day
        else:
            runs.append([wire, day, day])
        day += timedelta(days=1)
    return [tuple(run) for run in runs if run[0] is not None]


def has_readings(winch_id, start, end, db=None):
    conn = mysql.connector.connect(**(db or settings.WINCH_DATA_DB), connection_timeout=10)
    try:
        cursor = conn.cursor()
        cursor.execute('SELECT 1 FROM winch_data WHERE winch_id = %s AND date_time BETWEEN %s AND %s '
                       'LIMIT 1', (winch_id, start, end))
        return cursor.fetchone() is not None
    finally:
        conn.close()


def to_datetime(value):
    return value.astype('datetime64[us]').item()


def unmatched_deployments(result, winch):
    """Deployments found in the data that no WireLog cast on the winch overlaps: casts
    perhaps never started in WireLog. Each with its deployed stretch's start and end."""
    data = result.data
    casts = list(Cast.objects.filter(winch=winch, startdate__isnull=False))
    found = []
    for deployment in result.casts:
        start = to_datetime(data.time[deployment.deployed_start])
        end = to_datetime(data.time[max(deployment.deployed_stop - 1, deployment.deployed_start)])
        if any(c.startdate < end and (c.enddate or datetime.now()) > start for c in casts):
            continue
        found.append({'number': deployment.number,
                      'start': start.replace(microsecond=0).isoformat(sep=' '),
                      'end': end.replace(microsecond=0).isoformat(sep=' '),
                      'max_tension': round(float(deployment.max_tension)),
                      'max_payout': round(float(deployment.max_payout))})
    return found


def run_one(cruise, winch, wire, first, last, out_dir, db=None):
    """One winch and tension member: assess, write its reports to out_dir, and sum it up."""
    casts, checks, _, _, _, _, reports, theme = wdp()
    from winch_data_processing.assess import WinchResult
    config = make_config(cruise, winch, wire, first, last)
    start = datetime.combine(first, dt_time.min)
    end = datetime.combine(last, dt_time.max)
    column = time_column(winch.pk, start, end, db=db)
    data = read_winch_data(winch.pk, start, end, config.thresholds, db=db, column=column)
    found = casts.find_casts(data, config.thresholds)
    source = 'receive times' if column == 'received_at' else "the display's times"
    result = WinchResult(config, data, found, checks.run_checks(config, data, found),
                         Path(f'MySQL winch_data, winch {winch.pk}, by {source}'))
    reasons = [r for r in (thinned(winch),
                           "readings are timed to the whole second" if column == 'date_time' else None) if r]
    reason = ' and '.join(reasons) or None
    if reason:
        note = f"WireLog's stored readings can't show this ({reason})"
        result.checks = [replace(c, status=checks.Status.NA, detail=note)
                         if c.name in THINNED_CHECKS else c for c in result.checks]
    from .report_files import report_theme
    written = reports.write_reports(result, out_dir, theme=report_theme(),
                                    notebook=False)
    return {
        'winch': winch.name, 'winch_id': winch.pk, 'wire': str(wire), 'wire_id': wire.pk,
        'first': first.isoformat(), 'last': last.isoformat(),
        'records': int(data.records), 'deployments': len(found),
        'checks': [{'name': c.name, 'section': c.section, 'status': str(c.status), 'detail': c.detail}
                   for c in result.checks],
        'failed': sum(1 for c in result.checks if c.status is checks.Status.FAIL),
        'thinned': reason,
        'times': source,
        'unmatched': unmatched_deployments(result, winch),
        'files': sorted(str(Path(p).relative_to(out_dir)) for p in written),
        'pdf': next((str(Path(p).relative_to(out_dir)) for p in written if str(p).endswith('.pdf')), None),
    }


def run_cruise(cruise, out_dir, db=None):
    """Every winch with readings during the cruise, each tension member it had: the runs'
    summaries, and what couldn't be run and why."""
    if not (cruise.startdate and cruise.enddate):
        raise NotReady('The cruise needs a start and an end date.')
    first, last = cruise.startdate, cruise.enddate
    start, end = datetime.combine(first, dt_time.min), datetime.combine(last, dt_time.max)
    runs, problems = [], []
    for winch in Winch.objects.order_by('name'):
        if not has_readings(winch.pk, start, end, db=db):
            continue
        spans = segments(winch, first, last)
        if not spans:
            problems.append(f'{winch.name} has readings but no tension member on it during the cruise.')
        for wire, day1, day2 in spans:
            try:
                runs.append(run_one(cruise, winch, wire, day1, day2, out_dir, db=db))
            except NotReady as error:
                problems.append(f'{winch.name}: {error}')
    if not runs and not problems:
        problems.append('No winch has readings during the cruise.')
    return runs, problems


def run_dir(cruise):
    return RUNS_DIR / str(cruise.pk)


def read_status(cruise):
    """The cruise's last run: {'state': 'running'|'done'|'failed'|None, ...}."""
    try:
        status = json.loads((run_dir(cruise) / 'status.json').read_text())
    except (OSError, ValueError):
        return {'state': None}
    if status.get('state') == 'running':
        started = datetime.fromisoformat(status['started'])
        if datetime.now() - started > STALE_RUN:
            status.update(state='failed', error='The run stopped without finishing.')
    return status


def write_status(directory, status):
    directory.mkdir(parents=True, exist_ok=True)
    temp = directory / 'status.json.tmp'
    temp.write_text(json.dumps(status, indent=1))
    temp.replace(directory / 'status.json')


def _run_and_save(cruise, started):
    directory = run_dir(cruise)
    work = directory / 'output.new'
    try:
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        runs, problems = run_cruise(cruise, work)
        shutil.rmtree(directory / 'output', ignore_errors=True)
        work.rename(directory / 'output')
        write_status(directory, {'state': 'done', 'started': started,
                                 'finished': datetime.now().isoformat(timespec='seconds'),
                                 'runs': runs, 'problems': problems})
        from . import cruise_package
        if cruise_package.package_root() is not None:
            cruise_package.write_quietly(cruise)  # The new run into the cruise package
    except NotReady as error:
        write_status(directory, {'state': 'failed', 'started': started, 'error': str(error)})
    except Exception as error:  # Reported on the page, not lost in a thread.
        logger.exception('RVSS checks failed for cruise %s', cruise.pk)
        write_status(directory, {'state': 'failed', 'started': started,
                                 'error': f'{type(error).__name__}: {error}'})


def _thread(cruise, started):
    try:
        _run_and_save(cruise, started)
    finally:
        django_connection.close()  # The thread's own connection.


def start_run(cruise):
    """Start a run in a thread, unless one is under way. Returns whether it started."""
    with _lock:
        if read_status(cruise).get('state') == 'running':
            return False
        started = datetime.now().isoformat(timespec='seconds')
        write_status(run_dir(cruise), {'state': 'running', 'started': started})
    threading.Thread(target=_thread, args=(cruise, started), daemon=True,
                     name=f'rvss-{cruise.pk}').start()
    return True
