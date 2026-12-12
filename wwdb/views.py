from functools import wraps
from typing_extensions import Concatenate
from django import template
from django.db.models.query import QuerySet
from django.http import HttpResponse, Http404, HttpResponseRedirect, FileResponse, JsonResponse
from django.template import loader
from wwdb.filters import CastFilter
from .models import *
from django.views.generic import *
from django.urls import reverse_lazy
from django.urls import reverse
from bootstrap_datepicker_plus import *
from .forms import *
from django.shortcuts import render, get_object_or_404, redirect, resolve_url
import pandas as pd
from django.db.models import Count, Q
from django.db.models import Avg, Count, Min, Sum, Max
import logging
from .filters import *
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import landscape, letter, A4
from reportlab.lib import colors
from reportlab.lib.units import inch, mm
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import Table, TableStyle, Paragraph
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
import io
import csv
from datetime import datetime, timedelta, time as dt_time, date
from django.contrib.auth import logout
import json
import subprocess
import random
import time
from math import ceil
from dateutil import parser
from django.db import transaction
from django.utils import timezone
from django.contrib.auth.decorators import login_not_required, user_passes_test
from django.conf import settings
from django.contrib import messages
from django.db import IntegrityError
from django.http import HttpResponseForbidden
from django.views.decorators.http import require_http_methods, require_POST

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied


def admin_required(view):
    """Allow a function view only for administrators (superusers).

    Logged-in users who are not admins get 403 Forbidden.
    """
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_superuser:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapper


class AdminRequiredMixin(UserPassesTestMixin):
    """Allow a class-based view only for administrators (superusers).

    Logged-in users who are not admins get 403 Forbidden.
    """

    def test_func(self):
        return self.request.user.is_superuser


def edit_object(request, model, pk, form_class, title, success_url):
    """Edit one record with a ModelForm on the generic edit page.

    The Actions column's pencil opens that page's form in the edit dialog
    (static/js/edit-modal.js), which treats the redirect after a successful
    save as success and shows the page again if the input was rejected.
    """
    obj = get_object_or_404(model, pk=pk)
    return _save_form(request, form_class, title, success_url, instance=obj)


def add_object(request, form_class, title, success_url):
    """Create a record with a ModelForm on the generic form page.

    The pages' Add buttons open that form in the same dialog as edit_object.
    """
    return _save_form(request, form_class, title, success_url)


def _save_form(request, form_class, title, success_url, instance=None, initial=None):
    form = form_class(request.POST or None, request.FILES or None,
                      instance=instance, initial=initial)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect(success_url)
    return render(request, 'wwdb/edit_form.html', {
        'form': form,
        'title': title,
        'cancel_url': resolve_url(success_url),
    })


@admin_required
@require_POST
def winch_logging_edit(request, winch_id):
    """Save a winch's logging settings from its winch page."""
    winch = get_object_or_404(Winch, pk=winch_id)
    form = WinchLoggingForm(request.POST, instance=winch)
    if form.is_valid():
        form.save()
        messages.success(request, f"Logging settings for {winch} were saved.")
        return redirect(winch)
    # Show the page again with the rejected values and their errors.
    return render_winch_page(request, winch, logging_form=form)


def stream_return_url(request, stream=None):
    """Where to go after adding, editing or deleting a UDP stream: the
    stream's winch page, or the winch named by ?winch=, else the winch list."""
    if stream is not None and stream.winch_id:
        return reverse('winchdetail', args=[stream.winch_id])
    winch_id = request.GET.get('winch', '')
    if winch_id.isdigit() and Winch.objects.filter(pk=winch_id).exists():
        return reverse('winchdetail', args=[winch_id])
    return reverse('winchlist')


@admin_required
def udpstream_add(request):
    winch_id = request.GET.get('winch', '')
    initial = {'winch': winch_id} if winch_id.isdigit() else None
    form = UDPStreamForm(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        stream = form.save()
        return redirect(stream_return_url(request, stream))
    return render(request, 'wwdb/edit_form.html', {
        'form': form,
        'title': 'Add UDP stream',
        'cancel_url': stream_return_url(request),
    })


@admin_required
def udpstream_edit(request, stream_id):
    stream = get_object_or_404(UDPStream, pk=stream_id)
    form = UDPStreamForm(request.POST or None, instance=stream)
    if request.method == 'POST' and form.is_valid():
        stream = form.save()
        return redirect(stream_return_url(request, stream))
    return render(request, 'wwdb/edit_form.html', {
        'form': form,
        'title': 'Edit UDP stream',
        'cancel_url': stream_return_url(request, stream),
    })


@admin_required
def udpstream_delete(request, stream_id):
    stream = get_object_or_404(UDPStream, pk=stream_id)
    return_url = stream_return_url(request, stream)

    if request.method == 'POST':
        stream.delete()
        return redirect(return_url)

    return render(
        request,
        'wwdb/configuration/udpstream_confirm_delete.html',
        {'stream': stream, 'cancel_url': return_url}
    )




logger = logging.getLogger(__name__)

MAX_DAYS = 14
MAX_PROCESS_SECONDS = 5  
MAX_POINTS  = 2000  
MAX_CAP = 5000 
MIN_BIN_SEC = 1 

def get_fake_data_for_testing(start_date, end_date, winch=None):
    logger.debug("Generating fake data")
    simulated_delay = 6  # seconds to simulate slowness

    import time
    time.sleep(simulated_delay)

    data_points = []
    current = datetime.combine(start_date, datetime.min.time())
    end = datetime.combine(end_date, datetime.min.time())

    while current < end:
        tension = random.randint(100, 800) if random.random() > 0.05 else None
        payout = random.uniform(5.0, 30.0) if random.random() > 0.05 else None

        data_points.append((current, {
            'max_tension': tension,
            'max_payout': payout
        }))
        current += timedelta(minutes=1)

    return data_points

from collections import defaultdict

def _parse_iso(ts: str) -> datetime:
    return parser.isoparse(ts)

def chart_data_zoom(request):
    """AJAX endpoint that returns rebinned data for the visible range."""
    try:
        start = _parse_iso(request.GET["start"])
        end = _parse_iso(request.GET["end"])
        winch_id = request.GET.get("winch", "").strip()
        max_points = min(int(request.GET.get("max_points", MAX_POINTS)), MAX_CAP)

        if not winch_id.isdigit():
            raise ValueError("Invalid winch ID")

        winch = Winch.objects.get(id=int(winch_id))
        # The page sends UTC-marked times; readings are stored without a zone.
        start, end = start.replace(tzinfo=None), end.replace(tzinfo=None)
        data_pts = get_chart_data(start, end, winch.id, max_points=max_points)
        if data_pts == 'timeout':
            return JsonResponse({"error": "That range took too long to load. Zoom in further."},
                                status=503)
        if data_pts is None:
            return JsonResponse({"error": "Can't reach the winch database."}, status=503)
        return JsonResponse(chart_series(data_pts))

    except Exception as e:
        logger.exception("chart_data_zoom failed")
        return JsonResponse({"error": str(e)}, status=400)

# How long one plot query may run before MySQL stops it.
MAX_QUERY_SECONDS = 20


def get_chart_data(start_date, end_date, winch_id, max_points=MAX_POINTS, db=None):
    """Readings for the plots page: at most about `max_points` of them.

    Returns a list of (time, values) in time order, values being
    max_tension, min_tension, max_payout, speed and count. When the range
    holds no more than `max_points` readings they come back as they are
    (min and max tension equal). Otherwise MySQL groups them into equal
    time bins and returns each bin's lowest and highest tension, highest
    payout and average speed, so no peak is lost and no rows are loaded
    into Python. A bin with no readings after one with some gets a point
    of Nones, which the page shows as a gap.

    Returns None when the winch database can't be read, and 'timeout' when
    the query runs past MAX_QUERY_SECONDS.
    """
    hint = f'/*+ MAX_EXECUTION_TIME({MAX_QUERY_SECONDS * 1000}) */'
    where = 'WHERE winch_id = %s AND date_time BETWEEN %s AND %s'
    params = (winch_id, start_date, end_date)
    try:
        conn = mysql.connector.connect(**(db or settings.WINCH_DATA_DB), connection_timeout=5)
        try:
            cursor = conn.cursor()
            cursor.execute(f'SELECT {hint} COUNT(*) FROM winch_data {where}', params)
            (count,) = cursor.fetchone()

            if count <= max_points:
                cursor.execute(
                    f'SELECT {hint} date_time, tension, payout, speed FROM winch_data '
                    f'{where} ORDER BY date_time', params)
                return [
                    (when, {'max_tension': tension, 'min_tension': tension,
                            'max_payout': payout, 'speed': speed, 'count': 1})
                    for when, tension, payout, speed in cursor.fetchall()
                ]

            span = (end_date - start_date).total_seconds()
            bin_seconds = max(MIN_BIN_SEC, ceil(span / max_points))
            cursor.execute(
                f'SELECT {hint} FLOOR(TIMESTAMPDIFF(SECOND, %s, date_time) / %s) AS bucket, '
                'MIN(tension), MAX(tension), MAX(payout), AVG(speed), COUNT(*) '
                f'FROM winch_data {where} GROUP BY bucket ORDER BY bucket',
                (start_date, bin_seconds) + params)
            rows = cursor.fetchall()
        finally:
            conn.close()
    except mysql.connector.Error as error:
        if getattr(error, 'errno', None) == 3024:  # Maximum execution time exceeded.
            logger.warning('Plot query timed out: %s to %s', start_date, end_date)
            return 'timeout'
        logger.exception('Could not read the winch database')
        return None

    def number(value):
        return float(value) if value is not None else None  # AVG gives a Decimal.

    points = []
    previous = None
    for bucket, min_t, max_t, max_p, speed, n in rows:
        bucket = int(bucket)
        if previous is not None and bucket > previous + 1:
            points.append((start_date + timedelta(seconds=(previous + 1) * bin_seconds),
                           {'max_tension': None, 'min_tension': None,
                            'max_payout': None, 'speed': None, 'count': 0}))
        points.append((start_date + timedelta(seconds=bucket * bin_seconds),
                       {'max_tension': number(max_t), 'min_tension': number(min_t),
                        'max_payout': number(max_p), 'speed': number(speed), 'count': n}))
        previous = bucket
    return points


def chart_series(points):
    """The plots page's series from get_chart_data's points: lists of
    {date, value} for each of tension (the maxima), tension_min, payout
    and speed."""
    keys = {'tension': 'max_tension', 'tension_min': 'min_tension',
            'payout': 'max_payout', 'speed': 'speed'}
    return {
        name: [{'date': when.strftime('%Y-%m-%d %H:%M:%S'), 'value': values[key]}
               for when, values in points]
        for name, key in keys.items()
    }


CHART_TIME_FORMATS = ('%Y-%m-%dT%H:%M:%S', '%Y-%m-%dT%H:%M',
                      '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M')


def parse_chart_time(text, end=False):
    """Read a plots-page time: a date and time, seconds optional (a
    datetime-local input leaves them out when they are zero), or a date
    alone, which means the start of that day, or for the end of a range
    (end=True) the end of it. Raises ValueError when it can't be read."""
    text = text.strip()
    for fmt in CHART_TIME_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            pass
    day = datetime.strptime(text, '%Y-%m-%d')
    return day + timedelta(days=1) if end else day


def chart_overlays(winch, start_date, end_date):
    """What the plots page draws over the readings: the safe working tension
    of the tension member on the winch, the winch's casts in the range (as
    shaded bands), and its recent casts for the cast picker."""
    if winch is None:
        return {'swt': None, 'casts': [], 'cast_choices': []}
    wire = winch.active_wire
    in_range = (Cast.objects.filter(winch=winch, startdate__lt=end_date)
                .filter(Q(enddate__gt=start_date) | Q(enddate__isnull=True))
                .select_related('deploymenttype').order_by('startdate'))
    recent = (Cast.objects.filter(winch=winch, startdate__isnull=False)
              .select_related('deploymenttype').order_by('-startdate')[:100])

    def label(cast):
        return f"{cast.startdate:%Y-%m-%d %H:%M} {cast.deploymenttype or 'Cast'}"

    def url_time(when):
        return when.strftime('%Y-%m-%dT%H:%M:%S') if when else ''

    return {
        'swt': wire.safe_working_tension if wire else None,
        'swt_wire': str(wire) if wire else None,
        'casts': [{'start': url_time(c.startdate), 'end': url_time(c.enddate or min(end_date, datetime.now())),
                   'label': str(c.deploymenttype or 'Cast')} for c in in_range],
        'cast_choices': [{'label': label(c), 'start': url_time(c.startdate), 'end': url_time(c.enddate)}
                         for c in recent],
    }


def charts(request):
    db_connected = True
    error_message = None

    start_date_str = request.GET.get('start_date')
    end_date_str = request.GET.get('end_date')
    winch_id = request.GET.get("winch")

    # Get the selected winch, or use the last winch if none was specified
    try:
        winch = (
            Winch.objects.get(id=int(winch_id))
            if winch_id
            else Winch.objects.last()
        )
    except (Winch.DoesNotExist, ValueError, TypeError):
        winch = Winch.objects.last()

    # Determine the requested date/time range. Problems with it are
    # explained above the chart, which then shows what it can.
    try:
        start_date = parse_chart_time(start_date_str) if start_date_str else None
        end_date = parse_chart_time(end_date_str, end=True) if end_date_str else None
    except ValueError:
        error_message = "Couldn't read the dates asked for, so this shows the last 24 hours."
        start_date = end_date = None

    if start_date is None:
        # Default to the previous 24 hours
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=1)
    elif end_date is None:
        # A cast still open: up to now.
        end_date = max(datetime.now(), start_date + timedelta(minutes=1))

    # Make sure the end is after the start
    if end_date <= start_date:
        error_message = "The end wasn't after the start, so this shows one day from the start."
        end_date = start_date + timedelta(days=1)

    # Enforce the maximum date range
    if (end_date - start_date) > timedelta(days=MAX_DAYS):
        error_message = (
            f"Please select a date range of {MAX_DAYS} days or less. "
            f"This shows the first {MAX_DAYS} days."
        )
        end_date = start_date + timedelta(days=MAX_DAYS)

    series = chart_series([])

    # Get chart data
    if winch:
        data_points = get_chart_data(start_date, end_date, winch.id)

        if data_points == 'timeout':
            error_message = (
                "That range took too long to load. "
                "Please select a smaller date range."
            )
        elif data_points is None:
            db_connected = False
        else:
            series = chart_series(data_points)

    data_json_tension = json.dumps(series['tension'])
    data_json_tension_min = json.dumps(series['tension_min'])
    data_json_payout = json.dumps(series['payout'])
    data_json_speed = json.dumps(series['speed'])

    form = DataFilterForm(initial={
        'start_date': start_date.date(),
        'end_date': end_date.date(),
        'winch': winch,
    })

    context = {
        'form': form,
        'data_json_tension': data_json_tension,
        'data_json_tension_min': data_json_tension_min,
        'overlays': chart_overlays(winch, start_date, end_date),
        'data_json_payout': data_json_payout,
        'data_json_speed': data_json_speed,
        'db_connected': db_connected,
        'no_db_connection': not db_connected,
        'start_date': start_date.strftime(
            '%Y-%m-%dT%H:%M:%S'
        ),
        'end_date': end_date.strftime(
            '%Y-%m-%dT%H:%M:%S'
        ),
        'max_days': MAX_DAYS,
        'max_points': MAX_POINTS,
        'winch': winch,
        'error_message': error_message,
    }

    return render(
        request,
        'wwdb/reports/charts.html',
        context
    )


def custom_logout(request):
    logout(request)  # Logs out the user
    return redirect('home')  # Redirects to the homepage

# The home page is a public landing page; everything else requires a login.
@login_not_required
def home(request):
    template = loader.get_template('wwdb/home.html')
    context = {
        'template_name': 'home.html'
        }
    return HttpResponse(template.render(context, request))

"""
CASTS
Classes related to create, update, delete, view Cast model
"""

def caststart(request):
    """Start cast (the header's button). Goes on to the cast's End cast page."""
    form = StartCastForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        cast = form.save(commit=False)
        cast.startcast_get_datetime()  # A blank start time means now.
        cast.get_active_wire()
        cast.save()
        return redirect('castend', id=cast.pk)
    return render(request, "wwdb/casts/caststart.html", {'form': form})


def caststartend(request):
    """Add past cast: max tension and payout are worked out from the
    logged data."""
    form = StartEndCastForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            cast = form.save()
            cast.get_active_wire()
            cast.endcastcal()
            cast.get_active_length()
            cast.get_active_safeworkingtension()
            cast.get_active_factorofsafety()
            cast.get_cast_duration()
            cast.save()
            return redirect('castreport')
        logger.debug("Cast form errors: %s", form.errors.as_json())
    return render(request, "wwdb/casts/caststartend.html", {'form': form})


def cast_end(request):
    last = Cast.objects.order_by('-pk').first()
    if last is None:
        # No casts recorded yet: send the user to start one instead.
        return redirect('caststart')
    return redirect('castend', id=last.pk)


def castend(request, id):
    """End cast. A blank end time means now; then the cast's max tension
    and payout are worked out from the logged data."""
    cast = get_object_or_404(Cast, id=id)
    form = EndCastForm(request.POST or None, instance=cast)
    if request.method == 'POST' and form.is_valid():
        cast = form.save(commit=False)
        cast.endcast_get_datetime()
        cast.save()
        cast.get_active_wire()
        cast.endcastcal()
        cast.get_cast_duration()
        cast.get_active_length()
        cast.get_active_safeworkingtension()
        cast.get_active_factorofsafety()
        cast.save()
        return redirect('castenddetail', cast.pk)
    return render(request, "wwdb/casts/castend.html", {'form': form, 'cast': cast})


@admin_required
def castedit(request, id):
    cast = get_object_or_404(Cast, id=id)
    form = EditCastForm(request.POST or None, instance=cast)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            cast = form.save(commit=False)
            cast.get_active_wire()
            cast.endcastcal()
            cast.get_cast_duration()
            cast.save()
        return redirect('castreport')
    return render(request, "wwdb/casts/castedit.html", {"form": form, "cast": cast})


def castmanualenter(request):
    """Add cast without calculation: nothing is worked out."""
    form = ManualCastForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        cast = form.save()
        return redirect('castenddetail', cast.pk)
    return render(request, "wwdb/casts/castmanualenter.html", {'form': form})


@admin_required
def castmanualedit(request, id):
    cast = get_object_or_404(Cast, id=id)
    form = ManualCastForm(request.POST or None, instance=cast)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('castreport')
    return render(request, "wwdb/casts/castmanualedit.html", {"form": form, "cast": cast})


def castdetail(request, pk):
    context ={}
    context["cast"] = get_object_or_404(Cast, pk=pk)
    return render(request, "wwdb/casts/castdetail.html", context)

class CastDelete(AdminRequiredMixin, DeleteView):
    model = Cast
    template_name="wwdb/casts/castdelete.html"
    success_url= reverse_lazy('castreport')

def castenddetail(request, id):
    context ={}
    context["cast"] = Cast.objects.get(id = id)
    return render(request, "wwdb/casts/castenddetail.html", context)

"""
PRECRUISE CONFIGURATION
Classes related to starting a cruise including updating WinchOperators and DeploymentType models
"""

def cruiseconfigurehome(request):
    """Cruises: add, edit and delete cruises, and open each one's report."""
    return render(request, 'wwdb/configuration/cruiseconfiguration.html', {'cruises': Cruise.objects.all()})



"""
WINCH WIRE REPORTING
Classes related to winch and wire reporting 
"""

def wirereport(request, pk):
    """The old wire history report: now part of the wire's page."""
    return redirect('wiredetail', pk)

def castreport(request):
    # Initialize form with data from GET request (if any)
    form = CastFilterForm(request.GET)
    casts = Cast.objects.all().order_by('-startdate')
 
    # Handle form submission and filtering
    if form.is_valid():
        casts = Cast.objects.all()
        deploymenttype = form.cleaned_data.get('deploymenttype')
        winch = form.cleaned_data.get('winch')
        startdate = form.cleaned_data.get('startdate')
        enddate = form.cleaned_data.get('enddate')
        wire = form.cleaned_data.get('wire')
        operator = form.cleaned_data.get('operator')
        if deploymenttype:
            casts = casts.filter(deploymenttype=deploymenttype)
        if winch:
            casts = casts.filter(winch=winch)
        if startdate:
            casts = casts.filter(startdate__gte=startdate)
        if enddate:
            # The whole end day counts; a cast still open counts by its start.
            day_after = datetime.combine(enddate.date(), dt_time.min) + timedelta(days=1)
            casts = casts.filter(Q(enddate__lt=day_after)
                                 | Q(enddate__isnull=True, startdate__lt=day_after))
        if wire:
            casts = casts.filter(wire=wire)
        if operator:
            casts = casts.filter(Q(startoperator=operator) | Q(endoperator=operator))

    context = {
        'casts': casts,
        'form': form,
       }
    # Render the template with form and filtered products
    return render(request, 'wwdb/reports/castreport.html', context)

def build_cruise_report(pk):

    cruise = get_object_or_404(Cruise, pk=pk)

    # Casts started from the cruise's first day through the whole of its last.
    casts = Cast.objects.all()
    if cruise.startdate:
        casts = casts.filter(startdate__gte=cruise.startdate)
    if cruise.enddate:
        casts = casts.filter(startdate__lt=cruise.enddate + timedelta(days=1))
    casts = casts.order_by("startdate")

    # Group casts by active winch.
    casts_by_winch = {}

    for c in casts:
        winch = c.active_winch

        if winch not in casts_by_winch:
            casts_by_winch[winch] = []

        casts_by_winch[winch].append(c)

    # Build the summary for each winch.
    winch_reports = []

    for winch, winch_casts in casts_by_winch.items():

        tensions = [
            c.maxtension for c in winch_casts
            if c.maxtension is not None
        ]

        payouts = [
            c.maxpayout for c in winch_casts
            if c.maxpayout is not None
        ]

        winch_reports.append({
            "winch": winch,
            "cast_count": len(winch_casts),
            "max_tension": max(tensions) if tensions else None,
            "max_payout": max(payouts) if payouts else None,
        })

    return cruise, casts, winch_reports


def cruisereport(request, pk):

    cruise, cast, winch_reports = build_cruise_report(pk)

    context = {
        "cruise": cruise,
        "cast": cast,
        "winch_reports": winch_reports,
    }

    return render(
        request,
        "wwdb/reports/cruisereport.html",
        context
    )

def cruise_report_file(request, pk):

    cruise, casts, winch_reports = build_cruise_report(pk)

    response = HttpResponse(content_type="text/csv")
    response['Content-Disposition'] = (
        f'attachment; filename="cruise_report_{cruise.number}.csv"'
    )

    # Cruise information
    response.write(f'#{cruise.number}\n')
    response.write(f'#Start date: {cruise.startdate}\n')
    response.write(f'#End date: {cruise.enddate}\n')

    # Winch summary
    response.write('#\n# Winch Report\n#\n')

    for report in winch_reports:

        response.write(f'#{report["winch"]}\n')
        response.write(f'#  Cast count: {report["cast_count"]}\n')
        response.write(
            f'#  Max tension: {report["max_tension"]}\n'
        )
        response.write(
            f'#  Max payout: {report["max_payout"]}\n'
        )
        response.write('#\n')

    # Individual cast data
    writer = csv.writer(response)

    writer.writerow([
        'starttime',
        'endtime',
        'winch',
        'deploymenttype',
        'startoperator',
        'endoperator',
        'maxtension',
        'maxpayout',
        'payoutmaxtension',
        'metermaxtension',
        'timemaxtension',
        'wetendtag',
        'dryendtag',
        'notes'
    ])

    for c in casts:

        writer.writerow([
            c.startdate,
            c.enddate,
            c.active_winch,
            c.deploymenttype,
            c.startoperator,
            c.endoperator,
            c.maxtension,
            c.maxpayout,
            c.payoutmaxtension,
            c.metermaxtension,
            c.timemaxtension,
            c.wetendtag,
            c.dryendtag,
            c.notes
        ])

    return response

"""
Postings
"""

def safeworkingtensions(request):
    wires = Wire.objects.all()
    # Filter in Python based on the active_winch property
    wires_with_active_winch = [wire for wire in wires if wire.active_winch is not None]
    
    context = {
        'wires': wires_with_active_winch
    }
    
    return render(request, 'wwdb/reports/safeworkingtensions.html', context)

def safeworkingtensions_file(request):

    wires = Wire.objects.all()

    buffer = io.BytesIO()
    c = canvas.Canvas(buffer)

    # Page setup
    page_width, page_height = landscape(A4)
    c.setPageSize((page_width, page_height))

    # -------------------------------
    # Title
    # -------------------------------
    c.setFont("Helvetica", 36)
    c.drawString(1 * inch, page_height - 1.25 * inch, "Safe Working Tensions")

    # Date
    now = datetime.now()
    date_display = now.strftime('%m/%d/%Y')
    date_filename = now.strftime('%Y%m%d')

    c.setFont("Helvetica", 12)
    c.drawString(1 * inch, 0.75 * inch, f"Date posted: {date_display}")

    # -------------------------------
    # Table data
    # -------------------------------
    active_wires = [w for w in wires if w.active_winch is not None]

    stylesheet = getSampleStyleSheet()
    header_style = ParagraphStyle(
        'HeaderStyle',
        fontName="Helvetica-Bold",
        fontSize=16,
        parent=stylesheet['Normal'],
        alignment=TA_LEFT
    )

    body_style = ParagraphStyle(
        'BodyStyle',
        fontName="Helvetica",
        fontSize=14,
        parent=stylesheet['Normal'],
        alignment=TA_LEFT
    )

    lines = []

    # Header row
    lines.append([
        Paragraph("Winch", header_style),
        Paragraph("Tension member ID", header_style),
        Paragraph("Length", header_style),
        Paragraph("Factor of Safety", header_style),
        Paragraph("Safe Working Tension", header_style),
    ])

    # Data rows
    for wire in active_wires:
        lines.append([
            Paragraph(str(wire.active_winch.name), body_style),
            Paragraph(str(wire.nsfid), body_style),
            Paragraph(f"{wire.active_length:.0f}", body_style),
            Paragraph(str(wire.factorofsafety), body_style),
            Paragraph(f"{wire.safe_working_tension:.0f}", body_style),
        ])

    # -------------------------------
    # Table layout
    # -------------------------------
    num_rows = len(lines)
    row_heights = [50] * num_rows  # dynamic + consistent

    table = Table(
        lines,
        colWidths=[150, 175, 80, 120, 160],
        rowHeights=row_heights
    )

    table.setStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("LINEABOVE", (0, 1), (-1, -1), 0.75, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
    ])

    # -------------------------------
    # Center table on page
    # -------------------------------
    table_width, table_height = table.wrapOn(c, page_width, page_height)

    x = (page_width - table_width) / 2
    y = (page_height - table_height) / 2

    table.drawOn(c, x, y)

    # -------------------------------
    # Finalize PDF
    # -------------------------------
    c.save()
    buffer.seek(0)

    return FileResponse(
        buffer,
        as_attachment=True,
        filename=f"safe_working_tension_{date_filename}.pdf"
    )


"""
Maintenance
"""

def wirelocationlist(request):
    # Newest first; moves on the same day in the order they were entered.
    wirelocations = WireLocation.with_previous(WireLocation.objects.select_related(
        'wireid', 'winch', 'location').order_by('-date', '-id'))

    context = {
        'wirelocations': wirelocations,
        }

    return render(request, 'wwdb/inventories/wirelocationlist.html', context=context)

def wirelocationadd(request):
    """Record a wire move. With ?wire=<id> (the wire page's Move button)
    the wire is filled in, and saving returns to its page."""
    wire_id = request.GET.get('wire', '')
    wire = Wire.objects.filter(pk=wire_id).first() if wire_id.isdigit() else None
    initial = {'date': date.today()}
    if wire:
        initial['wireid'] = wire.pk
    form = WireLocationForm(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        move = form.save(commit=False)
        move.enteredby = request.user
        move.save()
        if wire:
            return redirect('wiredetail', wire.pk)
        return redirect('wirelocationlist')
    return render(request, 'wwdb/inventories/wirelocationadd.html', {'form': form})

def wirelocationedit(request, id):
    move = get_object_or_404(WireLocation, id=id)
    form = WireLocationForm(request.POST or None, instance=move)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('wirelocationlist')
    return render(request, "wwdb/inventories/wirelocationedit.html", {'form': form})

@require_http_methods(['POST', 'DELETE'])
def wirelocationdelete(request, id):
    # Only administrators can delete wire location records.
    if not request.user.is_superuser:
        return JsonResponse(
            {'success': False,
             'message': 'You must be logged in as an admin to delete this movement.'},
            status=403,
        )

    wirelocation = get_object_or_404(WireLocation, pk=id)
    wirelocation.delete()
    return HttpResponse()

def cruiseadd(request):
    return add_object(request, CruiseForm, 'Add cruise', 'cruiseconfigurehome')

def cruiseedit(request, id):
    return edit_object(request, Cruise, id, CruiseForm, 'Edit cruise', 'cruiseconfigurehome')

def locationadd(request):
    return add_object(request, LocationForm, 'Add location', 'locationlist')

def locationedit(request, id):
    return edit_object(request, Location, id, LocationForm, 'Edit location', 'locationlist')

def wireropedataadd(request):
    return add_object(request, WireRopeDataForm, 'Add wire type', 'wireropedatalist')

def wireropedataedit(request, id):
    return edit_object(request, WireRopeData, id, WireRopeDataForm, 'Edit wire type', 'wireropedatalist')

def locationlist(request):
    locations = Location.objects.all()
    
    context = {
        'locations': locations,
        }

    return render(request, 'wwdb/inventories/locationlist.html', context=context)



@require_POST
def locationdelete(request, id):

    # Only administrators can delete locations
    if not request.user.is_authenticated or not request.user.is_superuser:
        return HttpResponseForbidden(
            "You must be logged in as an admin to delete locations."
        )

    location = get_object_or_404(Location, pk=id)

    # Check whether this location is being used by a wire location record
    if WireLocation.objects.filter(location=location).exists():
        messages.error(
            request,
            f"Cannot delete '{location}': it is associated with wire location records."
        )
        return redirect('locationlist')

    # Attempt deletion, with a safeguard for other database relationships
    try:
        with transaction.atomic():
            location.delete()
    except IntegrityError:
        messages.error(
            request,
            f"Cannot delete '{location}': it is referenced by other database records."
        )
    else:
        messages.success(request, f"Location '{location}' was deleted.")

    return redirect('locationlist')

def wirelist(request):
    """Tension members: ID, type, length, where each one is now, and when
    it is next due for lubrication. Retired ones only with ?retired=1."""
    show_retired = request.GET.get('retired') == '1'
    wires = Wire.objects.select_related('wirerope')
    retired = wires.filter(status=False)
    shown = list(wires if show_retired else wires.exclude(status=False))
    for wire in shown:
        wire.lubrication_due = LubricationDue(wire) if wire.status else None
    return render(request, 'wwdb/inventories/wirelist.html', {
        'wires': shown,
        'show_retired': show_retired,
        'retired_count': retired.count(),
    })

def wireropedatalist(request):
    wireropes = WireRopeData.objects.all()
    
    context = {
        'wireropes': wireropes,
        }

    return render(request, 'wwdb/inventories/wireropedatalist.html', context=context)



@require_POST
def wireropedatadelete(request, id):
    # Only administrators can delete wire rope data.
    if not request.user.is_superuser:
        return JsonResponse(
            {'success': False,
             'message': 'You must be logged in as an admin to delete wire rope data.'},
            status=403,
        )

    wireropedata = get_object_or_404(WireRopeData, pk=id)
    wireropedata.delete()
    return HttpResponse()

"""
WIRES
Classes related to create, update, view Wire model
"""

def wiredetail(request, pk):
    """One tension member: where it is, its length and strength, how much
    it has been used, and its move, cutback, break test and lubrication
    history."""
    wire = get_object_or_404(Wire.objects.select_related(
        'wirerope', 'factorofsafety'), pk=pk)
    cutback = wire.active_wire_cutback
    casts = Cast.objects.filter(wire=wire).select_related('winch', 'deploymenttype')
    # Casts are counted from the latest cutback that resets the count.
    count_reset = wire.last_cast_count_reset
    casts_since_cutback = None
    if count_reset and count_reset.date:
        casts_since_cutback = casts.filter(
            startdate__gte=datetime.combine(count_reset.date, dt_time.min)).count()
    location = wire.active_wire_location
    return render(request, 'wwdb/inventories/wiredetail.html', {
        'wire': wire,
        'location': location,
        'cutback': cutback,
        'break_test': wire.active_break_test,
        'cast_count': casts.count(),
        'casts_since_cutback': casts_since_cutback,
        'count_reset': count_reset,
        'recent_casts': casts.order_by('-startdate')[:10],
        'moves': WireLocation.with_previous(wire.wirelocation_set.select_related('winch', 'location', 'enteredby')
                     .order_by('-date', '-id')),
        'cutbacks': wire.wire_cutback_retermination.select_related('terminationtype')
                        .order_by('-date', '-id'),
        'break_tests': wire.wire_break_test.order_by('-date', '-id'),
        'lubrications': Lubrication.objects.filter(wire=wire).select_related('lubricationtype').order_by('-date', '-id'),
        'lubrication_due': LubricationDue(wire) if wire.status else None,
        'wire_pool_interval': LUBRICATION_INTERVAL_MONTHS,
        'move_url': reverse('wirelocationadd') + f'?wire={wire.pk}',
        'min_factor_of_safety': MIN_FACTOR_OF_SAFETY,
        'cutback_url': reverse('cutbackreterminationadd') + f'?wire={wire.pk}',
        'lubrication_url': reverse('lubricationadd') + f'?wire={wire.pk}',
        'breaktest_url': reverse('breaktestadd') + f'?wire={wire.pk}',
    })


def wireedit(request, id):
    """Edit details (the tension member page's dialog)."""
    wire = get_object_or_404(Wire, id=id)
    form = WireEditForm(request.POST or None, instance=wire)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('wiredetail', wire.pk)
    return render(request, "wwdb/inventories/wireedit.html", {
        'form': form,
        'wire': wire,
        # Recorded elsewhere, so shown, not edited.
        'move': wire.active_wire_location,
        'cutback': wire.active_wire_cutback,
        'break_test': wire.active_break_test,
        'move_url': reverse('wirelocationadd') + f'?wire={wire.pk}',
        'cutback_url': reverse('cutbackreterminationadd') + f'?wire={wire.pk}',
        'breaktest_url': reverse('breaktestadd') + f'?wire={wire.pk}',
    })

def wireadd(request):
    if request.method == "POST":
        form = WireAddForm(request.POST, request.FILES)

        if form.is_valid():
            try:
                with transaction.atomic():
                    # Save the new wire
                    wire = form.save()

                    # Create its initial location history record
                    WireLocation.objects.create(
                        date=date.today(),
                        enteredby=request.user if request.user.is_authenticated else None,
                        wireid=wire,
                        winch=form.cleaned_data.get('winch'),
                        location=form.cleaned_data['location'],
                        notes=''
                    )

                    # Create the initial cutback/retermination record
                    wetendtag = round(form.cleaned_data['wetendtag'])

                    cutback = CutbackRetermination(
                        wire=wire,
                        wetendtag=wetendtag,
                        dryendtag=wire.dryendtag,
                        date=date.today(),
                        notes='Initial wire setup'
                    )

                    cutback.submit_length()
                    cutback.save()

                    # Create initial breaktest record if a value was entered
                    testedbreakingload = form.cleaned_data.get(
                        'initial_testedbreakingload'
                    )

                    if testedbreakingload is not None:
                        Breaktest.objects.create(
                            wire=wire,
                            date=date.today(),
                            testedbreakingload=testedbreakingload,
                            notes='Initial wire setup'
                        )

            except Exception:
                logger.exception("Error while adding wire")
                raise

            return redirect('wirelist')

    else:
        form = WireAddForm()

    context = {
        'form': form
    }

    return render(request, "wwdb/inventories/wireadd.html", context)

@require_POST
def wiredelete(request, id):
    # Only administrators can delete wires.
    if not request.user.is_superuser:
        return JsonResponse(
            {'success': False,
             'message': 'You must be logged in as an admin to delete wires.'},
            status=403,
        )

    wire = get_object_or_404(Wire, pk=id)
    wire.delete()
    return HttpResponse()

"""
WINCHES
Classes related to create, update, view Winch model
"""
def admin_table_delete(request, model, pk, noun):
    """Delete one row from a configuration table, for admins only.

    The table rows send these deletes through HTMX. A refusal comes back as
    JSON with a message, which static/js/delete-modal.js shows to the user.
    """
    if not request.user.is_superuser:
        return JsonResponse(
            {'success': False,
             'message': f'You must be logged in as an admin to delete this {noun}.'},
            status=403,
        )

    obj = get_object_or_404(model, pk=pk)
    # Records pointing at it (the database would refuse too, but SQLite
    # only says so when the change is committed).
    in_use = any(
        rel.related_model._default_manager.filter(**{rel.field.name: obj}).exists()
        for rel in obj._meta.related_objects if rel.one_to_many or rel.one_to_one)
    try:
        if in_use:
            raise IntegrityError
        obj.delete()
    except IntegrityError:
        # Casts and other records point at this row, and the database
        # refuses to leave them pointing at nothing.
        return JsonResponse(
            {'success': False,
             'message': f'This {noun} cannot be deleted because other records '
                        f'in the database, such as casts, use it.'},
            status=409,
        )
    return HttpResponse()


def sitesettings(request):
    """Setup > Vessel: the vessel name and operating institution.
    Admins edit them; everyone else sees them read-only."""
    settings_obj = SiteSettings.load()
    if request.method == 'POST':
        if not request.user.is_superuser:
            raise PermissionDenied
        form = SiteSettingsForm(request.POST, instance=settings_obj)
        if form.is_valid():
            form.save()
            messages.success(request, 'Vessel settings were saved.')
            return redirect('sitesettings')
    else:
        form = SiteSettingsForm(instance=settings_obj)
    if not request.user.is_superuser:
        for field in form.fields.values():
            field.disabled = True
    return render(request, 'wwdb/configuration/sitesettings.html', {'form': form},
                  status=400 if form.errors else 200)


def winchlist(request):
    """Winches, with whether each one's logger is listening now (as on the
    winch's page), its last packet and a summary of its logging settings.
    Edit opens the winch's page."""
    logger_status, _ = read_logger_status()
    winches = list(Winch.objects.prefetch_related('udp_streams'))
    for winch in winches:
        statuses = [stream_status(stream, logger_status) for stream in winch.udp_streams.all()]
        winch.listening = winch_listening(statuses, logger_status)
        winch.last_packet = latest_packet_age(statuses)
    return render(request, 'wwdb/configuration/winchlist.html', {'winches': winches})


def winchdetail(request, pk):
    """One winch: its details, UDP streams and logging settings together."""
    return render_winch_page(request, get_object_or_404(Winch, pk=pk))


def render_winch_page(request, winch, logging_form=None):
    logger_status, logger_active = read_logger_status()
    statuses = [stream_status(stream, logger_status)
                for stream in winch.udp_streams.all()]
    if logging_form is None:
        logging_form = WinchLoggingForm(instance=winch)
    if not request.user.is_superuser:
        for field in logging_form.fields.values():
            field.disabled = True
    return render(request, 'wwdb/configuration/winchdetail.html', {
        'winch': winch,
        'wire': winch.active_wire,
        'stream_statuses': statuses,
        'last_packet': latest_packet_age(statuses),
        'last_written': max((s['runtime'].get('last_written') or '' for s in statuses),
                            default='') or None,
        'last_error': next((s['runtime']['last_error'] for s in statuses
                            if s['runtime'].get('last_error')), None),
        'logger_status': logger_status,
        'logger_active': logger_active,
        'logging_form': logging_form,
        'stream_add_url': reverse('udpstream_add') + f'?winch={winch.pk}',
    }, status=400 if logging_form.errors else 200)

@admin_required
def winchtableadd(request):
    return add_object(request, WinchTableForm, 'Add winch', 'winchlist')

@require_http_methods(['POST', 'DELETE'])
def winchtabledelete(request, winch_pk):
    return admin_table_delete(request, Winch, winch_pk, 'winch')

@admin_required
def winchtableedit(request, winch_pk):
    return edit_object(request, Winch, winch_pk, WinchTableForm, 'Edit winch',
                       'winchlist')



"""
WINCH OPERATORS
Classes related to create, update, view WinchOperators model
"""

def name_list(request, model, noun, add, edit, delete, used_for):
    """A Setup page listing choices that are just a name
    (configuration/namelist.html)."""
    return render(request, 'wwdb/configuration/namelist.html', {
        'items': model.objects.order_by('name'), 'noun': noun, 'used_for': used_for,
        'add_name': add, 'edit_name': edit, 'delete_name': delete})


def terminationtypelist(request):
    return name_list(request, TerminationType, 'termination type', 'terminationtypeadd',
                     'terminationtypeedit', 'terminationtypedelete',
                     "the choices for a cutback or retermination's termination")

def terminationtypeadd(request):
    return add_object(request, TerminationTypeForm, 'Add termination type', 'terminationtypelist')

def terminationtypeedit(request, pk):
    return edit_object(request, TerminationType, pk, TerminationTypeForm, 'Edit termination type',
                       'terminationtypelist')

@require_http_methods(['POST', 'DELETE'])
def terminationtypedelete(request, pk):
    return admin_table_delete(request, TerminationType, pk, 'termination type')


def lubricationtypelist(request):
    return name_list(request, LubricationType, 'lubrication type', 'lubricationtypeadd',
                     'lubricationtypeedit', 'lubricationtypedelete',
                     "the choices for a lubrication's lubricant")

def lubricationtypeadd(request):
    return add_object(request, LubricationTypeForm, 'Add lubrication type', 'lubricationtypelist')

def lubricationtypeedit(request, pk):
    return edit_object(request, LubricationType, pk, LubricationTypeForm, 'Edit lubrication type',
                       'lubricationtypelist')

@require_http_methods(['POST', 'DELETE'])
def lubricationtypedelete(request, pk):
    return admin_table_delete(request, LubricationType, pk, 'lubrication type')

def operatorlist(request):
    return render(request, 'wwdb/configuration/operatorlist.html', {'winchoperator': WinchOperator.objects.all()})

def operatortableadd(request):
    return add_object(request, WinchOperatorTableForm, 'Add operator', 'operatorlist')

@require_http_methods(['POST', 'DELETE'])
def operatortabledelete(request, winchoperator_pk):
    return admin_table_delete(request, WinchOperator, winchoperator_pk, 'operator')

def operatortableedit(request, winchoperator_pk):
    return edit_object(request, WinchOperator, winchoperator_pk, WinchOperatorTableForm, 'Edit operator',
                       'operatorlist')





class OperatorAdd(CreateView):
    model = WinchOperator
    template_name="wwdb/configuration/operatoradd.html"
    fields=['name','status']



"""
CALIBRATIONS
Classes related to calibrations
"""

class CalibrationDelete(AdminRequiredMixin, DeleteView):
    model = Calibration
    template_name="wwdb/maintenance/calibrationdelete.html"
    success_url= reverse_lazy('calibrationlist')

def linear_fit(points):
    """Least-squares line through (x, y) points: slope, intercept and R²,
    or None with fewer than two distinct x values."""
    if len(points) < 2:
        return None
    n = len(points)
    sx = sum(x for x, _ in points)
    sy = sum(y for _, y in points)
    sxx = sum(x * x for x, _ in points)
    sxy = sum(x * y for x, y in points)
    denominator = n * sxx - sx * sx
    if denominator == 0:
        return None
    slope = (n * sxy - sx * sy) / denominator
    intercept = (sy - slope * sx) / n
    mean_y = sy / n
    ss_tot = sum((y - mean_y) ** 2 for _, y in points)
    ss_res = sum((y - (slope * x + intercept)) ** 2 for x, y in points)
    r_squared = 1 - ss_res / ss_tot if ss_tot else 1.0
    return {'slope': slope, 'intercept': intercept, 'r_squared': r_squared,
            # For showing the equation: "+ 12.3" or "− 12.3".
            'sign': '+' if intercept >= 0 else '−', 'abs_intercept': abs(intercept)}


def calibrationdetail(request, pk):
    """One calibration: its details and setpoints, the three sets of
    readings with each one's error (flagged when outside the monitoring
    accuracy), and the standard curve of the calibration verification."""
    calibration = get_object_or_404(
        Calibration.objects.select_related('wire', 'winch'), id=pk)
    accuracy = calibration.tensionmonitoringaccuracy

    def readings(model):
        rows = list(model.objects.filter(calibration=calibration).order_by('id'))
        for row in rows:
            try:
                applied = float(row.appliedload)
                tension = float(row.loadcelltension)
                row.error_lbs = tension - applied
                row.error_pct = row.error_lbs / applied * 100 if applied else None
            except (TypeError, ValueError):
                row.error_lbs = row.error_pct = None
            row.out_of_tolerance = (accuracy is not None and row.error_pct is not None
                                    and abs(row.error_pct) > accuracy)
        return rows

    # Not 'sections': that name is the header menu's (navigation.section_nav).
    reading_sections = [
        ('Tension verification', 'Before calibrating: how far the load cell reads from the applied load.',
         readings(TensionVerification)),
        ('Tension calibration', 'The loads applied while calibrating.',
         readings(TensionCalibration)),
        ('Calibration verification', 'After calibrating: the readings the standard curve is drawn from.',
         readings(CalibrationVerification)),
    ]
    curve_points = [(float(r.appliedload), float(r.loadcelltension)) for r in reading_sections[2][2]
                    if r.appliedload is not None and r.loadcelltension is not None]
    return render(request, 'wwdb/maintenance/calibrationdetail.html', {
        'calibration': calibration,
        'reading_sections': reading_sections,
        'out_of_tolerance': sum(r.out_of_tolerance for _, _, rows in reading_sections for r in rows),
        'fit': linear_fit(curve_points),
        'curve_points': curve_points,
    })

def calibration_readings(request, calibration, new):
    """The readings editor, shared by step 2 of adding a calibration (new:
    empty rows to fill in) and Edit readings (the saved readings, each of
    which can be removed). Saving goes to the calibration's page."""
    kinds = [
        ('tv1', 'Tension verification', 'Before calibrating: load the cell and record what it reads.',
         TensionVerificationFormSet, TensionVerification),
        ('tc1', 'Tension calibration', 'The loads applied while calibrating.',
         TensionCalibrationFormSet, TensionCalibration),
        ('cv1', 'Calibration verification', 'After calibrating: the readings the standard curve is drawn from.',
         CalibrationVerificationFormSet, CalibrationVerification),
    ]
    sections = []
    for prefix, title, description, formset_class, model in kinds:
        queryset = model.objects.none() if new else model.objects.filter(calibration=calibration).order_by('id')
        formset = formset_class(request.POST or None, queryset=queryset, prefix=prefix)
        sections.append({'prefix': prefix, 'title': title, 'description': description, 'formset': formset})

    if request.method == 'POST' and all(s['formset'].is_valid() for s in sections):
        with transaction.atomic():
            for section in sections:
                formset = section['formset']
                for reading in formset.save(commit=False):
                    reading.calibration = calibration
                    reading.save()
                for reading in formset.deleted_objects:
                    reading.delete()
        return redirect('calibrationdetail', pk=calibration.pk)

    return render(request, 'wwdb/maintenance/calibrationreadings.html', {
        'calibration': calibration,
        'reading_sections': sections,  # Not 'sections': the header menu's.
        'new': new,
    })


def calibrationedit(request, pk):
    """Edit readings, from the calibration's page."""
    return calibration_readings(request, get_object_or_404(Calibration, id=pk), new=False)


def calibrationlist(request):
    calibrations=Calibration.objects.select_related('wire', 'winch').order_by('-date', '-id')
    context={
        'calibrations': calibrations,
        }
    return render(request, 'wwdb/maintenance/calibrationlist.html', context)

def calibrationlogsheet(request, pk):
    """Step 2 of adding a calibration: its readings."""
    return calibration_readings(request, get_object_or_404(Calibration, id=pk), new=True)


def calibrationworksheet(request):

    form = CalibrationWorksheetForm(request.POST or None)

    if request.method == 'POST':
        if form.is_valid():
            obj = form.save(commit=False)  
            obj.worksheet_calculation()
            obj.save()
            return redirect('calibrationlogsheet', pk=obj.id)

    context = {
        'form':form,
    }

    return render(request, "wwdb/maintenance/calibrationworksheet.html", context)

def calibrationeditdetails(request, pk):
    calibration = get_object_or_404(Calibration, pk=pk)
    form = CalibrationWorksheetForm(request.POST or None, instance=calibration)

    if request.method == 'POST':
        if form.is_valid():
            obj = form.save(commit=False)
            obj.worksheet_calculation()
            obj.save()
            return redirect('calibrationdetail', pk=obj.id)

    context = {
        'form': form,
        'calibration': calibration,
    }

    return render(request, "wwdb/maintenance/calibrationeditdetails.html", context)

"""
DEPLOYMENTS 
Classes related to create, update, view DeploymentType model
"""
def deploymentlist(request):
    return render(request, 'wwdb/configuration/deploymentlist.html', {'deployment': DeploymentType.objects.all()})

def deploymenttableadd(request):
    return add_object(request, DeploymentTableForm, 'Add deployment type', 'deploymentlist')

@require_http_methods(['POST', 'DELETE'])
def deploymenttabledelete(request, deployment_pk):
    return admin_table_delete(request, DeploymentType, deployment_pk, 'deployment type')

def deploymenttableedit(request, deployment_pk):
    return edit_object(request, DeploymentType, deployment_pk, DeploymentTableForm, 'Edit deployment type',
                       'deploymentlist')






"""
BREAKTESTS 
Classes related to create, update, view Breaktest model
"""

class BreaktestDelete(AdminRequiredMixin, DeleteView):
    model = Breaktest
    template_name="wwdb/maintenance/breaktestdelete.html"
    success_url= reverse_lazy('breaktestlist')

def breaktestlist(request):
    break_test = Breaktest.objects.order_by('-date')

    context = {
        'break_test': break_test, 
        }

    return render(request, 'wwdb/maintenance/breaktestlist.html', context=context)

def breaktestadd(request):
    """Record a break test. With ?wire=<id> (the tension member page's
    Record break test button) the wire is filled in, and saving returns to
    its page."""
    wire_id = request.GET.get('wire', '')
    wire = Wire.objects.filter(pk=wire_id).first() if wire_id.isdigit() else None
    form = BreaktestForm(request.POST or None, request.FILES or None,
                         initial={'wire': wire.pk} if wire else None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        if wire:
            return redirect('wiredetail', wire.pk)
        return redirect('breaktestlist')
    return render(request, 'wwdb/maintenance/breaktestadd.html', {'form': form})

def breaktestedit(request, id):
    obj = get_object_or_404(Breaktest, id=id)
    form = BreaktestForm(request.POST or None, request.FILES or None, instance=obj)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('breaktestlist')
    return render(request, 'wwdb/maintenance/breaktestedit.html', {'form': form})


"""
LUBRICATION
Classes related to create, update, view Lubrication model
"""

def lubricationlist(request):
    lubrication = Lubrication.objects.select_related('lubricationtype').order_by('-date')

    context = {
        'lubrication': lubrication, 
        }

    return render(request, 'wwdb/maintenance/lubricationlist.html', context=context)

def lubricationadd(request):
    """Record a lubrication. With ?wire=<id> (the tension member page's
    Record lubrication button) the wire is filled in, and saving returns to
    its page."""
    wire_id = request.GET.get('wire', '')
    wire = Wire.objects.filter(pk=wire_id).first() if wire_id.isdigit() else None
    form = LubricationForm(request.POST or None, initial={'wire': wire.pk} if wire else None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        if wire:
            return redirect('wiredetail', wire.pk)
        return redirect('lubricationlist')
    return render(request, 'wwdb/maintenance/lubricationadd.html', {'form': form})

def lubricationedit(request, id):
    obj = get_object_or_404(Lubrication, id=id)
    form = LubricationForm(request.POST or None, instance=obj)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('lubricationlist')
    return render(request, 'wwdb/maintenance/lubricationedit.html', {'form': form})

class LubricationDelete(AdminRequiredMixin, DeleteView):
    model = Lubrication
    template_name="wwdb/maintenance/lubricationdelete.html"
    success_url= reverse_lazy('lubricationlist')

"""
CUTBACKRETERMINATION
Classes related to create, update, view CutbackRetermination model
"""

def cutbackreterminationlist(request):
    cutbacks_reterminations = CutbackRetermination.objects.order_by('-date')

    context = {
        'cutbacks_reterminations': cutbacks_reterminations, 
        }

    return render(request, 'wwdb/maintenance/cutbackreterminationlist.html', context=context)


def dry_end_tag_in_force(wire, when, cutback=None):
    """The wire's dry end tag just before a cutback dated `when` (`cutback`
    itself left out), from the cutback before it: a dry-end cutback's new
    tag, or the tag a wet-end one kept. None when no earlier cutback has
    one."""
    previous = CutbackRetermination.previous_for(wire, when, cutback)
    return previous.dryendtag if previous is not None else None


def refresh_wire_dry_end_tag(wire, removed=None):
    """Set the wire's dry end tag from its latest dry-end cutback.

    `removed` is the state of a dry-end cutback that no longer counts
    (deleted, switched to wet, moved to another wire): its date and id.
    With no dry-end cutback left, the wire goes back to the tag in force
    before that one. The tag is left alone when nothing says what it was.
    """
    if wire is None:
        return
    dry_cutbacks = wire.wire_cutback_retermination.filter(end=CutbackRetermination.DRY)
    if removed is not None:
        dry_cutbacks = dry_cutbacks.exclude(pk=removed.pk)
    latest_dry = dry_cutbacks.order_by('date', 'id').last()
    if latest_dry is not None:
        tag = latest_dry.dryendtag
    elif removed is not None:
        tag = dry_end_tag_in_force(wire, removed.date, removed)
    else:
        tag = None
    if tag is not None and tag != wire.dryendtag:
        wire.dryendtag = tag
        wire.save(update_fields=['dryendtag'])


def save_cutback(form):
    """Save a cutback or retermination from AddCutbackReterminationForm.

    Wet end: the record keeps the dry end tag in force on its date: the
    wire's, unless a later dry-end cutback has changed it since, in which
    case the one before that cutback (as the form's check works it out).
    Editing keeps the tag it already has unless its date moves it behind a
    dry-end cutback, or it was a dry-end cutback until now. Dry end: the wet end tag carries over from the cutback
    before this one. The length is worked out from the two.

    Then the wire's dry end tag follows its latest dry-end cutback, for the
    wire the cutback was on before too, so deleting, switching, moving or
    re-dating one is reflected.
    """
    with transaction.atomic():
        cutback = form.save(commit=False)
        # The form has already copied the new values onto the instance.
        old = (CutbackRetermination.objects.filter(pk=cutback.pk).first()
               if cutback.pk else None)
        wire = cutback.wire
        if cutback.end == CutbackRetermination.DRY:
            previous = CutbackRetermination.previous_for(wire, cutback.date, cutback)
            cutback.wetendtag = previous.wetendtag if previous else None
        elif wire is not None:
            later_dry = wire.wire_cutback_retermination.filter(
                end=CutbackRetermination.DRY)
            if cutback.pk:
                later_dry = later_dry.exclude(pk=cutback.pk)
            if cutback.date is not None:
                later_dry = later_dry.filter(date__gt=cutback.date)
            switched_from_dry = old is not None and old.end == CutbackRetermination.DRY
            if later_dry.exists() or switched_from_dry:
                in_force = dry_end_tag_in_force(wire, cutback.date, cutback)
                cutback.dryendtag = in_force if in_force is not None else cutback.dryendtag
            elif cutback.dryendtag is None:
                cutback.submit_dry_end_tag()
        cutback.submit_length()
        cutback.save()

        old_was_dry = old is not None and old.end == CutbackRetermination.DRY
        if old_was_dry and (old.wire_id != cutback.wire_id
                            or cutback.end != CutbackRetermination.DRY):
            # No longer a dry-end cutback of its old wire.
            refresh_wire_dry_end_tag(old.wire, removed=old)
        if cutback.end == CutbackRetermination.DRY:
            refresh_wire_dry_end_tag(wire)
    return cutback


def cutbackreterminationedit(request, id):
    context ={}
    obj = get_object_or_404(CutbackRetermination, id = id)

    if request.method == 'POST':
        form = AddCutbackReterminationForm(request.POST, instance = obj)
        if form.is_valid():
            save_cutback(form)
            return redirect('cutbackreterminationlist')
    else:
        form =AddCutbackReterminationForm(instance = obj)

    context["form"] = form
    return render(request, "wwdb/maintenance/cutbackreterminationedit.html", context)


def cutbackreterminationadd(request):
    """Record a cutback or retermination. With ?wire=<id> (the tension
    member page's Record cutback button) the wire is filled in, and saving
    returns to its page."""
    submitted = False
    wire_id = request.GET.get('wire', '')
    wire = Wire.objects.filter(pk=wire_id).first() if wire_id.isdigit() else None

    if request.method == "POST":
        form = AddCutbackReterminationForm(request.POST, request.FILES)
        if form.is_valid():
            save_cutback(form)
            if wire:
                return redirect('wiredetail', wire.pk)
            return redirect('cutbackreterminationlist')
    else:
        form = AddCutbackReterminationForm(initial={'wire': wire.pk} if wire else None)
        submitted = request.GET.get('submitted', False)

    context = {'form': form, 'submitted': submitted}
    return render(request, 'wwdb/maintenance/cutbackreterminationadd.html', context)

class CutbackreterminationDelete(AdminRequiredMixin, DeleteView):
    model = CutbackRetermination
    template_name="wwdb/maintenance/cutbackreterminationdelete.html"
    success_url= reverse_lazy('cutbackreterminationlist')

    def form_valid(self, form):
        # A deleted dry-end cutback hands the wire's dry end tag back.
        cutback = self.get_object()
        with transaction.atomic():
            response = super().form_valid(form)
            if cutback.end == CutbackRetermination.DRY:
                refresh_wire_dry_end_tag(cutback.wire, removed=cutback)
        return response

"""
Cruises
Classes related to create, update, view Cruise model
"""



class CruiseDelete(AdminRequiredMixin, DeleteView):
    model = Cruise
    template_name="wwdb/configuration/cruisedelete.html"
    success_url= reverse_lazy('cruiseconfigurehome')

def check_docker_logger_status():
    """Check whether the Docker logger is updating its status file."""
    status_file = settings.BASE_DIR / 'persistent' / 'logging_status.json'

    try:
        with open(status_file, 'r', encoding='utf-8') as file:
            logger_status = json.load(file)

        updated_at = logger_status.get('updated_at')
        if not updated_at:
            return False

        status_time = datetime.fromisoformat(updated_at)
        current_time = datetime.now(status_time.tzinfo)
        age_seconds = (current_time - status_time).total_seconds()

        # The logger updates this file every second.
        return 0 <= age_seconds <= 10

    except (OSError, json.JSONDecodeError, ValueError, TypeError):
        return False

@user_passes_test(lambda user: user.is_superuser)
def servicestatus(request):
    service_data = []

    # Read container statuses and logs written by service_status_reporter.py.
    host_status_file = settings.BASE_DIR / 'persistent' / 'host_service_status.json'

    try:
        with open(host_status_file, 'r', encoding='utf-8') as file:
            status_data = json.load(file)

        host_status = status_data.get('services', {})
        logs = status_data.get('logs', {})

    except (OSError, json.JSONDecodeError):
        host_status = {}
        logs = {}

    # Containers reported by service_status_reporter.py on the Docker host.
    containers = [
        ('mysql', 'MySQL'),
        ('web', 'Web (gunicorn)'),
        ('logger', 'UDP logger'),
    ]

    for key, label in containers:
        is_active = host_status.get(key, False)

        # The logger must also be writing its heartbeat file.
        if key == 'logger':
            is_active = is_active and check_docker_logger_status()

        service_data.append({
            'name': label,
            'is_active': is_active,
            'logs': logs.get(key, 'No logs available. Is service_status_reporter.py running on the host?'),
        })

    context = {
        'service_data': service_data,
    }

    return render(request, 'wwdb/reports/servicestatus.html', context)

def read_logger_status():
    """Read the status file the UDP logger rewrites every second.

    Returns (status, is_active): the file's contents (with an 'error' key
    if it could not be read) and whether it is fresh and every stream in
    it is listening.
    """
    status_file = settings.BASE_DIR / 'persistent' / 'logging_status.json'
    try:
        with open(status_file, 'r', encoding='utf-8') as file:
            status = json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        return {'updated_at': None, 'streams': [], 'error': str(error)}, False
    status['error'] = None
    streams = status.get('streams') or []
    listening = bool(streams) and all(item.get('listening', False) for item in streams)
    return status, logger_is_fresh(status) and listening


def logger_is_fresh(status):
    """Whether the logger rewrote its status file in the last 30 seconds
    (it does every second while running)."""
    try:
        status_time = datetime.fromisoformat(status.get('updated_at') or '')
        age_seconds = (datetime.now(status_time.tzinfo) - status_time).total_seconds()
        return 0 <= age_seconds <= 30
    except (ValueError, TypeError):
        return False


def winch_listening(statuses, logger_status):
    """A winch's live logging state from its streams' statuses
    (stream_status): 'unknown' (no logger status), 'none' (no streams),
    'off' (all streams disabled), 'listening' (every enabled stream is
    listening and the logger is running) or 'not listening'."""
    if not statuses:
        return 'none'
    enabled = [s for s in statuses if s['stream'].enabled]
    if not enabled:
        return 'off'
    if logger_status.get('error'):
        return 'unknown'
    if logger_is_fresh(logger_status) and all(s['runtime'].get('listening') for s in enabled):
        return 'listening'
    return 'not listening'


def format_age(seconds):
    if seconds < 60:
        return f"{seconds} seconds ago"
    if seconds < 3600:
        return f"{seconds // 60} minutes ago"
    return f"{seconds // 3600} hours ago"


# A winch display clock further than this from the server's is flagged.
CLOCK_OFFSET_WARN_SECONDS = 60


def clock_offset(latest):
    """How far a winch display's clock is from the server's, in seconds
    (positive: ahead), from the latest reading the logger reported: its
    display time minus when the logger received it. None without one.
    Display times are whole seconds, so they're compared with the receive
    time cut to the second: in step reads 0 (or -1 across a second)."""
    try:
        received = datetime.fromisoformat(latest['received_at']).replace(microsecond=0)
        return round((datetime.fromisoformat(latest['time']) - received).total_seconds())
    except (KeyError, TypeError, ValueError):
        return None


def format_offset(seconds):
    """A clock offset in words: 'In step', or '3 h 5 min ahead'."""
    if seconds is None:
        return 'No readings yet'
    if abs(seconds) <= 2:
        return 'In step'
    size = abs(seconds)
    parts = []
    for unit, length in (('d', 86400), ('h', 3600), ('min', 60), ('s', 1)):
        if size >= length:
            parts.append(f'{size // length} {unit}')
            size %= length
        if len(parts) == 2:
            break
    return ' '.join(parts) + (' ahead' if seconds > 0 else ' behind')


def stream_status(stream, logger_status):
    """A UDP stream with what the logger last reported about it."""
    runtime = next(
        (item for item in logger_status.get('streams', [])
         if (item.get('winch_id'), item.get('port')) == (stream.winch_id, stream.port)),
        {},
    )
    age_seconds = None
    last_received = runtime.get('last_received')
    if last_received:
        try:
            received_at = datetime.fromisoformat(last_received)
            now = timezone.now()
            if timezone.is_naive(received_at):
                received_at = received_at.replace(tzinfo=now.tzinfo)
            age_seconds = max(0, int((now - received_at).total_seconds()))
            packet_age = format_age(age_seconds)
        except (ValueError, TypeError):
            packet_age = "Timestamp unavailable"
    else:
        packet_age = "Never received"
    offset = clock_offset(runtime.get('latest'))
    return {'stream': stream, 'runtime': runtime,
            'packet_age': packet_age, 'age_seconds': age_seconds,
            'clock_offset': offset, 'clock_offset_text': format_offset(offset),
            'clock_off': offset is not None and abs(offset) > CLOCK_OFFSET_WARN_SECONDS}


def latest_packet_age(statuses):
    """The most recent packet age among a winch's streams, or None."""
    received = [s for s in statuses if s['age_seconds'] is not None]
    if not received:
        return None
    return min(received, key=lambda s: s['age_seconds'])['packet_age']


@user_passes_test(lambda user: user.is_superuser)
def logging_status(request):
    logger_status, is_active = read_logger_status()
    streams = UDPStream.objects.select_related('winch').order_by('winch__name', 'port')
    statuses = [stream_status(stream, logger_status) for stream in streams]
    return render(request, 'wwdb/system/logging_status.html', {
        'logger_service': 'docker logger',
        'is_active': is_active,
        'service_logs': 'Logger status is read from logging_status.json.',
        'streams': streams,
        'stream_statuses': statuses,
        'clocks_off': [s for s in statuses if s['clock_off']],
        'clock_warn_seconds': CLOCK_OFFSET_WARN_SECONDS,
        'logger_status': logger_status,
    })


"""
import win32serviceutil

def check_service_status(service_name):
    try:
        # Get the status of the service
        status = win32serviceutil.QueryServiceStatus(service_name)[1]
        # Service status codes: 1 = SERVICE_STOPPED, 2 = SERVICE_START_PENDING, 3 = SERVICE_STOP_PENDING, 4 = SERVICE_RUNNING
        return status == 4  # Check if the service is running
    except Exception as e:
        return False

def servicestatus(request):
    service_name = 'MySQL80'  # Change this to your service name
    is_active = check_service_status(service_name)
    context = {
        'service_name': service_name,
        'is_active': is_active,
    }
    return render(request, 'wwdb/reports/servicestatus.html', context)
"""


"""
LIVE DASHBOARD
Each winch's latest reading, from the logger's status file, polled by the page
"""

# A reading older than this is shown as stale.
LIVE_STALE_SECONDS = 5
# How much stored history seeds each winch's trace.
LIVE_TRACE_MINUTES = 15


def live_winches():
    """The winches on the dashboard: active ones with an enabled UDP stream."""
    return (Winch.objects.filter(status=True, udp_streams__enabled=True)
            .distinct().order_by('name'))


def latest_readings(logger_status):
    """Each winch's latest reading from the logger's status file
    (winch id -> reading), the newest when it has several streams."""
    latest = {}
    for stream in logger_status.get('streams') or []:
        reading = stream.get('latest')
        winch_id = stream.get('winch_id')
        if not reading or winch_id is None:
            continue
        if winch_id not in latest or reading['received_at'] > latest[winch_id]['received_at']:
            latest[winch_id] = reading
    return latest


def meter_mark_at(wire, payout):
    """The tension member's meter mark at the block for a payout: counted
    from the wet end tag towards the dry end tag, as end of cast does."""
    if wire is None or payout is None:
        return None
    wet = wire.active_wetendtag
    dry = wire.dryendtag
    if wet is None:
        return None
    return round(wet - payout if dry is None or wet > dry else wet + payout)


def cast_peak(winch, start, end):
    """(max tension, its time) in the winch's stored readings from start to
    end, matched as end of cast does (cast_readings_query), or (None, None)
    when there are none or the database can't be read."""
    query, params = cast_readings_query(winch.id, start, end, winch.cast_times_by_receive_time)
    try:
        conn = mysql.connector.connect(**settings.WINCH_DATA_DB, connection_timeout=5)
        try:
            cursor = conn.cursor()
            cursor.execute(
                f'SELECT /*+ MAX_EXECUTION_TIME({MAX_QUERY_SECONDS * 1000}) */ '
                f'tension, COALESCE(received_at, date_time) FROM ({query}) AS r '
                'ORDER BY tension DESC LIMIT 1', params)
            row = cursor.fetchone()
        finally:
            conn.close()
    except mysql.connector.Error:
        logger.exception('Could not read the open cast peak')
        return None, None
    return (row[0], row[1]) if row else (None, None)


def live_dashboard(request):
    """Live: a card per winch with its tension gauge, readings, a scrolling
    trace and its open cast (casts/live.html). The page polls live_data."""
    return render(request, 'wwdb/casts/live.html', {
        'winches': live_winches(),
        'stale_seconds': LIVE_STALE_SECONDS,
        'trace_minutes': LIVE_TRACE_MINUTES,
    })


def live_data(request):
    """JSON for the live dashboard: every dashboard winch's latest reading,
    how old it is, its tension member, safe working tension, alarm setpoint
    and open cast. With ?full=1 (the page's first load and every so often)
    also the last LIVE_TRACE_MINUTES of stored readings and the open cast's
    peak so far."""
    status, _ = read_logger_status()
    running = logger_is_fresh(status)
    readings = latest_readings(status) if running else {}
    full = request.GET.get('full') == '1'
    now = datetime.now()
    winches = []
    for winch in live_winches():
        wire = winch.active_wire
        reading = readings.get(winch.id)
        age = None
        if reading:
            age = (now - datetime.fromisoformat(reading['received_at'])).total_seconds()
        calibration = (Calibration.objects.filter(winch=winch, alarmsetpoint__isnull=False)
                       .order_by('date', 'id').last())
        cast = (Cast.objects.filter(winch=winch, enddate__isnull=True, startdate__isnull=False)
                .select_related('deploymenttype', 'startoperator').order_by('startdate').last())
        entry = {
            'id': winch.id,
            'name': winch.name,
            'reading': reading,
            'age_seconds': age,
            'meter_mark': meter_mark_at(wire, reading['payout']) if reading else None,
            'wire': str(wire) if wire else None,
            'swt': wire.safe_working_tension if wire else None,
            'alarm': calibration.alarmsetpoint if calibration else None,
            'cast': None,
        }
        if cast:
            entry['cast'] = {
                'start': cast.startdate.strftime('%Y-%m-%d %H:%M:%S'),
                'deployment': str(cast.deploymenttype or ''),
                'operator': str(cast.startoperator or ''),
                'end_url': reverse('castend', args=[cast.pk]),
            }
        if full:
            # Stored readings are on the winch display's clock, like the
            # live ones, so the window ends at the latest reading's time.
            until = datetime.fromisoformat(reading['time']) if reading else now
            points = get_chart_data(until - timedelta(minutes=LIVE_TRACE_MINUTES), until, winch.id,
                                    max_points=LIVE_TRACE_MINUTES * 60)
            entry['trace'] = chart_series(points if isinstance(points, list) else [])
            if cast:
                peak, peak_time = cast_peak(winch, cast.startdate, now)
                entry['cast']['peak'] = peak
                entry['cast']['peak_time'] = peak_time.strftime('%Y-%m-%d %H:%M:%S') if peak_time else None
        winches.append(entry)
    return JsonResponse({'logger_running': running, 'now': now.isoformat(timespec='seconds'),
                         'winches': winches})
