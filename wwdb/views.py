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


def test_plots(request):
    base_time = datetime.now() - timedelta(days=1)
    timestamps = [base_time + timedelta(minutes=30 * i) for i in range(48)]  # 24h data

    tension_data = [
        {'date': t.isoformat(), 'value': None if i % 2 == 0 else i * 10}
        for i, t in enumerate(timestamps)
    ]
    payout_data = [
        {'date': t.isoformat(), 'value': i * 0.5}
        for i, t in enumerate(timestamps)
    ]

    context = {
        'data_json_tension': json.dumps(tension_data),
        'data_json_payout': json.dumps(payout_data),
        'form': {
            'start_date': {'value': (base_time).date()},
            'end_date': {'value': (base_time + timedelta(days=1)).date()},
            'winch': '',  # If you have a winch field, you can pass it here
        }
    }

    return render(request, 'wwdb/tests/test_plots.html', context)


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
        data_pts = get_data_from_external_db(start, end, winch.id)
        data_pts = auto_bin_to_target(data_pts, max_points=max_points)

        data_t = [
            {"date": dt.strftime("%Y-%m-%d %H:%M:%S"), "value": v["max_tension"]}
            for dt, v in data_pts
        ]
        data_p = [
            {"date": dt.strftime("%Y-%m-%d %H:%M:%S"), "value": v["max_payout"]}
            for dt, v in data_pts
        ]
        data_s = [
            {"date": dt.strftime("%Y-%m-%d %H:%M:%S"), "value": v["speed"]}
            for dt, v in data_pts
        ]
        return JsonResponse({
            "tension": data_t,
            "payout": data_p,
            "speed": data_s
        })

    except Exception as e:
        logger.exception("chart_data_zoom failed")
        return JsonResponse({"error": str(e)}, status=400)

def bin_data(data_points, *, bin_minutes: float) -> list:

    if not data_points:
        return []

    bin_delta = timedelta(minutes=bin_minutes)
    binned = []

    bin_start = data_points[0][0]
    bin_end = bin_start + bin_delta

    bin_tens = []
    bin_payouts = []
    bin_speeds = []

    for dt, vals in data_points:
        while dt >= bin_end:
            avg_t = (
                sum(t for t in bin_tens if t is not None)
                / len([t for t in bin_tens if t is not None])
                if any(t is not None for t in bin_tens) else None
            )

            avg_p = (
                sum(p for p in bin_payouts if p is not None)
                / len([p for p in bin_payouts if p is not None])
                if any(p is not None for p in bin_payouts) else None
            )

            avg_s = (
                sum(s for s in bin_speeds if s is not None)
                / len([s for s in bin_speeds if s is not None])
                if any(s is not None for s in bin_speeds) else None
            )

            binned.append((bin_start, {
                'max_tension': avg_t,
                'max_payout': avg_p,
                'speed': avg_s
            }))

            bin_start = bin_end
            bin_end = bin_start + bin_delta

            bin_tens = []
            bin_payouts = []
            bin_speeds = []

        bin_tens.append(vals['max_tension'])
        bin_payouts.append(vals['max_payout'])
        bin_speeds.append(vals['speed'])

    # Final partially filled bin
    if bin_tens:
        avg_t = (
            sum(t for t in bin_tens if t is not None)
            / len([t for t in bin_tens if t is not None])
            if any(t is not None for t in bin_tens) else None
        )

        avg_p = (
            sum(p for p in bin_payouts if p is not None)
            / len([p for p in bin_payouts if p is not None])
            if any(p is not None for p in bin_payouts) else None
        )

        avg_s = (
            sum(s for s in bin_speeds if s is not None)
            / len([s for s in bin_speeds if s is not None])
            if any(s is not None for s in bin_speeds) else None
        )

        binned.append((bin_start, {
            'max_tension': avg_t,
            'max_payout': avg_p,
            'speed': avg_s
        }))

    return binned

def auto_bin_to_target(data_points, max_points=MAX_POINTS):

    n = len(data_points)
    if n <= max_points:
        return data_points                        # already small

    # overall timespan in seconds
    total_sec = (data_points[-1][0] - data_points[0][0]).total_seconds()
    if total_sec <= 0:
        return data_points[:max_points]           # degenerate, just clip

    bin_sec = max(MIN_BIN_SEC, ceil(total_sec / max_points))
    bin_minutes = bin_sec / 60.0

    binned = bin_data(data_points, bin_minutes=bin_minutes)

    if len(binned) > max_points:
        step = ceil(len(binned) / max_points)
        binned = binned[::step]

    return binned

def get_data_from_external_db(start_date, end_date, winch_id):
    try:
        conn = mysql.connector.connect(
            **settings.WINCH_DATA_DB,
            connection_timeout=5,
        )
        cursor = conn.cursor()

        query = """
            SELECT date_time, tension, payout, speed
            FROM winch_data
            WHERE winch_id = %s
              AND date_time BETWEEN %s AND %s
            ORDER BY date_time
        """

        cursor.execute(query, (winch_id, start_date, end_date))
        rows = cursor.fetchall()

        cursor.close()
        conn.close()

        return [
            (
                row[0],
                {
                    'max_tension': row[1],
                    'max_payout': row[2],
                    'speed': row[3]
                }
            )
            for row in rows
        ]

    except Exception as e:
        logger.exception("Error fetching data")
        return None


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

    # Determine the requested date/time range
    try:
        if start_date_str and end_date_str:
            start_date = datetime.strptime(
                start_date_str,
                '%Y-%m-%dT%H:%M:%S'
            )
            end_date = datetime.strptime(
                end_date_str,
                '%Y-%m-%dT%H:%M:%S'
            )

            # Make sure the end is after the start
            if end_date <= start_date:
                end_date = start_date + timedelta(days=1)

            # Enforce the maximum date range
            if (end_date - start_date) > timedelta(days=MAX_DAYS):
                error_message = (
                    f"Please select a date range of {MAX_DAYS} days or less."
                )
                end_date = start_date + timedelta(days=MAX_DAYS)

        else:
            # Default to the previous 24 hours
            end_date = datetime.utcnow()
            start_date = end_date - timedelta(days=1)

    except ValueError:
        error_message = "Invalid date format."
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=1)

    data_tension = []
    data_payout = []
    data_speed = []

    # Get chart data
    if not error_message and winch:
        data_points = get_data_from_external_db(
            start_date,
            end_date,
            winch.id
        )

        if data_points == 'timeout':
            error_message = (
                "Data processing timed out. "
                "Please select a smaller date range."
            )
            db_connected = False
            data_points = []

        elif data_points is None:
            db_connected = False
            data_points = []

        # Reduce the number of points sent to the browser
        data_points = auto_bin_to_target(
            data_points,
            MAX_POINTS
        )

        for dt, vals in data_points:
            data_tension.append({
                'date': dt.strftime('%Y-%m-%d %H:%M:%S'),
                'value': vals['max_tension']
            })

            data_payout.append({
                'date': dt.strftime('%Y-%m-%d %H:%M:%S'),
                'value': vals['max_payout']
            })
 
            data_speed.append({
                'date': dt.strftime('%Y-%m-%d %H:%M:%S'),
                'value': vals['speed']
            })

    data_json_tension = json.dumps(data_tension)
    data_json_payout = json.dumps(data_payout)
    data_json_speed = json.dumps(data_speed)

    form = DataFilterForm(initial={
        'start_date': start_date.date(),
        'end_date': end_date.date(),
        'winch': winch,
    })

    context = {
        'form': form,
        'data_json_tension': data_json_tension,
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
    context ={}
    form = StartCastForm(request.POST or None)
    if request.method == "POST":
        form = StartCastForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            cast=Cast.objects.last()
            cast.refresh_from_db()
            cast.get_active_wire()
            if cast.startdate == None:
                cast.startcast_get_datetime()
            cast.save()
            return HttpResponseRedirect("%i/castend" % cast.pk)
    else:
        form = StartCastForm 
        if 'submitted' in request.GET:
            submitted = True
            return render(request, 'wwdb/casts/caststart.html', {'form':form, 'submitted':submitted, 'id':id})

    template_name = 'caststart.html'

    context = {
        'form':form,
        'template_name':template_name}

    return render(request, "wwdb/casts/caststart.html", context)

def caststartend(request):
    form = StartEndCastForm(request.POST or None)

    if request.method == "POST":
        if form.is_valid():
            cast = form.save()
            cast.refresh_from_db()
            cast.get_active_wire()
            cast.endcastcal()
            cast.get_active_length()
            cast.get_active_safeworkingtension()
            cast.get_active_factorofsafety()
            cast.save()
            cast.refresh_from_db()
            cast.get_cast_duration()
            cast.save()
            return HttpResponseRedirect('/wwdb/reports/castreport')  # This should redirect to the cast report
        else:
            logger.debug("Cast form errors: %s", form.errors.as_json())

    # No need to redefine form if it's already defined
    submitted = 'submitted' in request.GET

    context = {
        'form': form,
        'submitted': submitted,
    }

    return render(request, "wwdb/casts/caststartend.html", context)

def cast_end(request):
    last = Cast.objects.order_by('-pk').first()
    if last is None:
        # No casts recorded yet: send the user to start one instead.
        return redirect('caststart')
    return redirect('castend', id=last.pk)
	
def castend(request, id):
    context ={}
    obj = Cast.objects.get(id=id)
    form = EndCastForm(request.POST or None, instance = obj)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            if obj.enddate == None:
                obj.endcast_get_datetime()
            obj.save()
            obj.refresh_from_db()
            obj.get_active_wire()
            obj.endcastcal()
            obj.get_cast_duration()
            obj.get_active_length()
            obj.get_active_safeworkingtension()
            obj.get_active_factorofsafety()
            obj.save()

            return HttpResponseRedirect("/wwdb/casts/%i/castenddetail" % obj.pk)
    context["form"] = form

    template_name = 'castend.html'

    context = {
        'form':form,
        'template_name':template_name}

    return render(request, "wwdb/casts/castend.html", context)

@admin_required
def castedit(request, id):
    cast = get_object_or_404(Cast, id=id)

    if request.method == "POST":
        form = EditCastForm(request.POST, instance=cast)
        if form.is_valid():
            with transaction.atomic():
                cast = form.save(commit=False)       
                cast.get_active_wire()
                cast.endcastcal()                    
                cast.get_cast_duration()
                cast.save()                         
                form.save_m2m()                      
            return redirect("/wwdb/reports/castreport")
    else:
        form = EditCastForm(instance=cast)

    return render(request, "wwdb/casts/castedit.html", {"form": form})

def castmanualenter(request):
    context ={}
    form = ManualCastForm(request.POST or None)
    if request.method == "POST":
        form = ManualCastForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            cast=Cast.objects.last()
            return HttpResponseRedirect("/wwdb/casts/%i/castenddetail" % cast.pk)
    else:
        form = ManualCastForm
        if 'submitted' in request.GET:
            submitted = True
            return render(request, 'wwdb/casts/castmanualenter.html', {'form':form, 'submitted':submitted, 'id':id})

    context['form']= form

    return render(request, "wwdb/casts/castmanualenter.html", context)

@admin_required
def castmanualedit(request, id):
    context ={}
    obj = get_object_or_404(Cast, id=id)
    if request.method == 'POST':
        form = ManualCastForm(request.POST, instance = obj)
        if form.is_valid():
            form.save()
            obj.save()
            return HttpResponseRedirect('/wwdb/reports/castreport')
    else:
        form = ManualCastForm(instance = obj)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect('/wwdb/casts/%i/manualedit' % cast.pk)

    context["form"] = form
    return render(request, "wwdb/casts/castmanualedit.html", context)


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

def wireeditfactorofsafety(request, id):
    context ={}
    obj = get_object_or_404(Wire, id = id)

    if request.method == 'POST':
        form = EditFactorofSafetyForm(request.POST, instance = obj)
        if form.is_valid():
            form.save()
            wireid=Wire.objects.get(id=id)
            return redirect('wirelist')
    else:
        form = EditFactorofSafetyForm(instance = obj)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect("/wwdb/inventories/wire/%i/editfactorofsafety" % wireid.pk)

    context["form"] = form
    return render(request, "wwdb/inventories/wireeditfactorofsafety.html", context)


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
            casts = casts.filter(enddate__lte=enddate)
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

"""
def is_valid_queryparam(param):
    return param != '' and param is not None


def cast_table_filter(request):
    
    qs = Cast.objects.all()
    wire = request.GET.get('wire_nsfid')
    winch = request.GET.get('winch_id')
    deployment = request.GET.get('deployment_id')
    date_min = request.GET.get('date_min')
    date_max = request.GET.get('date_max')

    if is_valid_queryparam(date_min):
        qs=qs.filter(startdate__gte=date_min)

    if is_valid_queryparam(date_max):
        qs=qs.filter(enddate__lt=date_max)

    if is_valid_queryparam(wire):
        if wire!='Wire':
            wire_obj=Wire.objects.filter(nsfid=wire).last()
            qs=qs.filter(wire=wire_obj)

    if is_valid_queryparam(winch):
        if winch!='Winch':
            winch_obj=Winch.objects.filter(name=winch).last()
            qs=qs.filter(winch=winch_obj)

    if is_valid_queryparam(deployment):
        if deployment!='Deployment':
            deployment_obj=DeploymentType.objects.filter(name=deployment).last()
            qs=qs.filter(deploymenttype=deployment_obj)

    return qs

def castreport(request):
    wire=Wire.objects.all()
    winch=Winch.objects.all()
    deployment=DeploymentType.objects.all()
    qs = cast_table_filter(request)



    context = {
        'qs':qs,
        'wire':wire,
        'winch':winch,
        'deployment':deployment,
        }

    return render(request, "wwdb/reports/castreport.html", context)
"""

def cast_table_csv(request):
    cast = cast_table_filter(request)

    response = HttpResponse(content_type="text/plain")
    response['Content-Disposition']='attachement; filename=cast_table.csv'
    
    lines = []

    date_min=cast.order_by('startdate').first()
    date_max=cast.order_by('enddate').last()

    lines.append('\n#Start date:' + str(date_min))
    lines.append('\n#End Date:' + str(date_max))
    lines.append('\n#\n#')
    lines.append('\n#\nstarttime, endtime, winch, wire, deploymenttype, startoperator, endoperator, maxtension, maxpayout, payoutmaxtension, metermaxtension, timemaxtension, wetendtag, dryendtag, notes')

    for c in cast:
            lines.append('\n' + str(c.startdate) + ',' 
            +  str(c.enddate) + ',' 
            +  str(c.active_winch) + ',' 
            +  str(c.wire) + ','
            +  str(c.deploymenttype) + ',' 
            +  str(c.startoperator) + ',' 
            +  str(c.endoperator) + ',' 
            +  str(c.maxtension) + ',' 
            +  str(c.maxpayout) + ',' 
            +  str(c.payoutmaxtension) + ',' 
            +  str(c.metermaxtension) + ',' 
            +  str(c.timemaxtension) + ','
            +  str(c.wetendtag) + ',' 
            +  str(c.dryendtag) + ',' 
            +  str(c.notes) + ',' )


    response.writelines(lines)


    return response


def build_cruise_report(pk):

    cruise = get_object_or_404(Cruise, pk=pk)

    casts = Cast.objects.filter(
        startdate__range=[cruise.startdate, cruise.enddate]
    ).order_by("startdate")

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
        Paragraph("Wire ID", header_style),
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
    wirelocations = WireLocation.objects.select_related(
        'wireid', 'winch', 'location').order_by('-date', '-id')

    context = {
        'wirelocations': wirelocations,
        }

    return render(request, 'wwdb/inventories/wirelocationlist.html', context=context)

def wirelocationadd(request):
    """Record a wire move. With ?wire=<id> (the wire page's Move button)
    the wire is filled in, and saving returns to its page."""
    wire_id = request.GET.get('wire', '')
    wire = Wire.objects.filter(pk=wire_id).first() if wire_id.isdigit() else None
    initial = {'date': date.today(), 'enteredby': request.user.pk}
    if wire:
        initial['wireid'] = wire.pk
    form = WireLocationForm(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        form.save()
        if wire:
            return redirect('wiredetail', wire.pk)
        return redirect('wirelocationlist')
    return render(request, 'wwdb/inventories/wirelocationadd.html', {'form': form})

def wirelocationedit(request, id):
    context ={}
    obj = WireLocation.objects.get(id=id)
    if request.method == 'POST':
        form = WireLocationForm(request.POST, instance = obj)
        if form.is_valid():
            form.save()
            obj.save()
            return HttpResponseRedirect('/wwdb/inventories/wirelocationlist')
    else:
        form = WireLocationForm(instance = obj)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect('/wwdb/inventories/%i/wirelocationedit' % obj.pk)

    context["form"] = form
    return render(request, "wwdb/inventories/wirelocationedit.html", context)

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

def locationlist(request):
    locations = Location.objects.all()
    
    context = {
        'locations': locations,
        }

    return render(request, 'wwdb/inventories/locationlist.html', context=context)

def locationadd(request):
    context ={}
    form = LocationForm(request.POST or None)
    if request.method == "POST":
        form = LocationForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect('/wwdb/inventories/locationlist')
    else:
        form = LocationForm 
        if 'submitted' in request.GET:
            submitted = True
            return render(request, 'wwdb/inventories/locationadd.html', {'form':form, 'submitted':submitted, 'id':id})
 
    context['form']= form

    return render(request, "wwdb/inventories/locationadd.html", context)

def locationedit(request, id):
    context ={}
    obj = Location.objects.get(id=id)
    if request.method == 'POST':
        form = LocationForm(request.POST, instance = obj)
        if form.is_valid():
            form.save()
            obj.save()
            return HttpResponseRedirect('/wwdb/inventories/locationlist')
    else:
        form = LocationForm(instance = obj)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect('/wwdb/inventories/%i/locationedit' % obj.pk)

    context["form"] = form
    return render(request, "wwdb/inventories/locationedit.html", context)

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
    """Tension members: ID, type, length, and where each one is now."""
    wires = Wire.objects.select_related('wirerope')
    return render(request, 'wwdb/inventories/wirelist.html', {'wires': wires})

def wireropedatalist(request):
    wireropes = WireRopeData.objects.all()
    
    context = {
        'wireropes': wireropes,
        }

    return render(request, 'wwdb/inventories/wireropedatalist.html', context=context)

def wireropedataedit(request, id):
    context ={}
    obj = get_object_or_404(WireRopeData, id = id)

    if request.method == 'POST':
        form = WireRopeDataEditForm(request.POST, instance = obj)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect("/wwdb/inventories/wireropedatalist")
    else:
        form = WireRopeDataEditForm(instance = obj)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect("/wwdb/inventories/wireropedata/%i/edit" % obj.pk)

    context["form"] = form
    return render(request, "wwdb/inventories/wireropedataedit.html", context)

def wireropedataadd(request):
    context ={}
    form = WireRopeDataAddForm(request.POST or None)
    if request.method == "POST":
        form = WireRopeDataAddForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect('/wwdb/inventories/wireropedatalist')
    else:
        form = WireRopeDataAddForm 
        if 'submitted' in request.GET:
            submitted = True
            return render(request, 'wwdb/inventories/wireropedataadd.html', {'form':form, 'submitted':submitted, 'id':id})
 
    context['form']= form

    return render(request, "wwdb/inventories/wireropedataadd.html", context)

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
        'wirerope', 'factorofsafety', 'ownershipstatus'), pk=pk)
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
        'moves': wire.wirelocation_set.select_related('winch', 'location', 'enteredby')
                     .order_by('-date', '-id'),
        'cutbacks': wire.wire_cutback_retermination.select_related('terminationtype')
                        .order_by('-date', '-id'),
        'break_tests': wire.wire_break_test.order_by('-date', '-id'),
        'lubrications': Lubrication.objects.filter(wire=wire).order_by('-date', '-id'),
        'move_url': reverse('wirelocationadd') + f'?wire={wire.pk}',
        'min_factor_of_safety': MIN_FACTOR_OF_SAFETY,
        'cutback_url': reverse('cutbackreterminationadd') + f'?wire={wire.pk}',
    })


class WireEdit(UpdateView):
    model = Wire
    template_name="wwdb/inventories/wireedit.html"
    fields=['wirerope','manufacturerid','nsfid','dateacquired','notes','status','factorofsafety']
    
    def get_form(self):
        form = super().get_form()
        form.fields['dateacquired'].widget = DateTimePickerInput()
        return form

def wireedit(request, id):
    context ={}
    obj = Wire.objects.get(id=id)
    if request.method == 'POST':
        form = WireEditForm(request.POST, instance = obj)
        if form.is_valid():
            form.save()
            obj.save()
            return HttpResponseRedirect('/wwdb/inventories/wirelist')
    else:
        form = WireEditForm(instance = obj)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect('/wwdb/inventories/%i/wireedit' % obj.pk)

    context["form"] = form
    # The wet end tag belongs to cutbacks, not the wire: shown, not edited.
    context["cutback"] = obj.active_wire_cutback
    return render(request, "wwdb/inventories/wireedit.html", context)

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

            return HttpResponseRedirect('/wwdb/inventories/wirelist')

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
    try:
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
    """Winches, with a summary of each one's logging. Edit opens the winch's page."""
    winches = Winch.objects.prefetch_related('udp_streams')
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

def winchtableadd(request):
    return add_object(request, WinchTableForm, 'Add winch', 'winchlist')

@require_http_methods(['POST', 'DELETE'])
def winchtabledelete(request, winch_pk):
    return admin_table_delete(request, Winch, winch_pk, 'winch')

def winchtableedit(request, winch_pk):
    return edit_object(request, Winch, winch_pk, WinchTableForm, 'Edit winch',
                       'winchlist')

def wincheditstatus(request, id):
    context ={}
    obj = get_object_or_404(Winch, id = id)

    if request.method == 'POST':
        form = EditWinchStatusForm(request.POST, instance = obj)
        if form.is_valid():
            form.save()
            winchid=Winch.objects.get(id=id)
            return redirect('winchlist')
    else:
        form = EditWinchStatusForm(instance = obj)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect("/wwdb/inventories/winch/%i/editstatus" % winchid.pk)

    context["form"] = form
    return render(request, "wwdb/inventories/wincheditstatus.html", context)

def winchadd(request):
    context ={}
    form = WinchAddForm(request.POST or None)
    if request.method == "POST":
        form = WinchAddForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect('winchlist')
    else:
        form = WinchAddForm 
        if 'submitted' in request.GET:
            submitted = True
            return render(request, 'wwdb/inventories/winchadd.html', {'form':form, 'submitted':submitted, 'id':id})
 
    context['form']= form

    return render(request, "wwdb/inventories/winchadd.html", context)

"""
WINCH OPERATORS
Classes related to create, update, view WinchOperators model
"""

def terminationtypelist(request):
    return render(request, 'wwdb/configuration/terminationtypelist.html',
                  {'terminationtypes': TerminationType.objects.order_by('name')})

def terminationtypeadd(request):
    return add_object(request, TerminationTypeForm, 'Add termination type', 'terminationtypelist')

def terminationtypeedit(request, pk):
    return edit_object(request, TerminationType, pk, TerminationTypeForm, 'Edit termination type',
                       'terminationtypelist')

@require_http_methods(['POST', 'DELETE'])
def terminationtypedelete(request, pk):
    return admin_table_delete(request, TerminationType, pk, 'termination type')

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

class OperatorDetail(DetailView):
    model = WinchOperator
    template_name="wwdb/configuration/operatordetail.html"

class OperatorEdit(UpdateView):
    model = WinchOperator
    template_name="wwdb/configuration/operatoredit.html"
    fields=['name','status']


def operatoreditstatus(request, id):
    context ={}
    obj = get_object_or_404(WinchOperator, id = id)

    if request.method == 'POST':
        form = EditOperatorStatusForm(request.POST, instance = obj)
        if form.is_valid():
            form.save()
            operatorid=WinchOperator.objects.get(id=id)
            return redirect('operatorlist')
    else:
        form = EditOperatorStatusForm(instance = obj)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect("/wwdb/configuration/operator/%i/editstatus" % operatorid.pk)

    context["form"] = form
    return render(request, "wwdb/configuration/operatoreditstatus.html", context)

class OperatorAdd(CreateView):
    model = WinchOperator
    template_name="wwdb/configuration/operatoradd.html"
    fields=['name','status']

def operatoradd(request):
    context ={}
    form = AddOperatorForm(request.POST or None)
    if request.method == "POST":
        form = AddOperatorForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect('operatorlist')
    else:
        form = AddOperatorForm 
        if 'submitted' in request.GET:
            submitted = True
            return render(request, 'wwdb/configuration/operatoradd.html', {'form':form, 'submitted':submitted, 'id':id})

    context['form']= form

    return render(request, 'wwdb/configuration/deploymentadd.html', context)


"""
CALIBRATIONS
Classes related to calibrations
"""

class CalibrationDelete(AdminRequiredMixin, DeleteView):
    model = Calibration
    template_name="wwdb/maintenance/calibrationdelete.html"
    success_url= reverse_lazy('calibrationlist')

def calibrationdetail(request, pk):
    calibration = get_object_or_404(Calibration, id=pk)

    def add_error_fields(queryset):
        for obj in queryset:
            try:
                applied = float(obj.appliedload)
                tension = float(obj.loadcelltension)
                error_lbs = tension - applied
                error_pct = (error_lbs / applied * 100) if applied != 0 else None
            except (TypeError, ZeroDivisionError, ValueError):
                error_lbs = None
                error_pct = None
            obj.error_lbs = error_lbs
            obj.error_pct = error_pct
        return queryset

    tension_verifications = add_error_fields(TensionVerification.objects.filter(calibration=calibration))
    tension_calibrations = add_error_fields(TensionCalibration.objects.filter(calibration=calibration))
    calibration_verifications = add_error_fields(CalibrationVerification.objects.filter(calibration=calibration))

    return render(request, 'wwdb/maintenance/calibrationdetail.html', {
        'calibration': calibration,
        'tension_verifications': tension_verifications,
        'tension_calibrations': tension_calibrations,
        'calibration_verifications': calibration_verifications,
    })

def calibrationedit(request, pk):
    calibration = get_object_or_404(Calibration, id=pk)

    formset1 = TensionVerificationFormSet(
        request.POST or None,
        queryset=TensionVerification.objects.filter(calibration=calibration),
        prefix='tv1'
    )
    formset2 = TensionCalibrationFormSet(
        request.POST or None,
        queryset=TensionCalibration.objects.filter(calibration=calibration),
        prefix='tc1'
    )
    formset3 = CalibrationVerificationFormSet(
        request.POST or None,
        queryset=CalibrationVerification.objects.filter(calibration=calibration),
        prefix='cv1'
    )

    if request.method == 'POST':
        if formset1.is_valid() and formset2.is_valid() and formset3.is_valid():
            instances1 = formset1.save(commit=False)
            instances2 = formset2.save(commit=False)
            instances3 = formset3.save(commit=False)

            # Reassign calibration FK before saving
            for instance in instances1 + instances2 + instances3:
                instance.calibration = calibration
                instance.save()

            return redirect('calibrationdetail', pk=calibration.id)

    return render(request, 'wwdb/maintenance/calibrationedit.html', {
        'calibration': calibration,
        'formset1': formset1,
        'formset2': formset2,
        'formset3': formset3,
    })

def calibrationlist(request):
    calibrations=Calibration.objects.all()
    context={
        'calibrations': calibrations,
        }
    return render(request, 'wwdb/maintenance/calibrationlist.html', context)

def calibrationlogsheet(request, pk):
    calibration = Calibration.objects.get(id=pk)

    formset1 = TensionVerificationFormSet(request.POST or None, queryset=TensionVerification.objects.none(), prefix='tv1')
    formset2 = TensionCalibrationFormSet(request.POST or None, queryset=TensionCalibration.objects.none(), prefix='tc1')
    formset3 = CalibrationVerificationFormSet(request.POST or None, queryset=CalibrationVerification.objects.none(), prefix='cv1')

    for formset in [formset1, formset2, formset3]:
        for form in formset:
            form.fields['appliedload'].widget.attrs.update({'class': 'appliedload form-control'})
            form.fields['loadcelltension'].widget.attrs.update({'class': 'loadcelltension form-control'})
            form.fields['loadcellrawmv'].widget.attrs.update({'class': 'loadcellrawmv form-control'})

    if request.method == 'POST':
        if formset1.is_valid() and formset2.is_valid() and formset3.is_valid():
            for instances in [formset1.save(commit=False), formset2.save(commit=False), formset3.save(commit=False)]:
                for instance in instances:
                    instance.calibration = calibration
                    instance.save()
            return redirect('calibrationlist')


    return render(request, 'wwdb/maintenance/calibrationlogsheet.html', {
        'formset1': formset1,
        'formset2': formset2,
        'formset3': formset3,
        'calibration': calibration,
    })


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

class DeploymentDetail(DetailView):
    model = DeploymentType
    template_name="wwdb/configuration/deploymentdetail.html"

class DeploymentEdit(UpdateView):
    model = DeploymentType
    template_name="wwdb/configuration/deploymentedit.html"
    fields=['name','equipment','notes','status']


def deploymenteditstatus(request, id):
    context ={}
    obj = get_object_or_404(DeploymentType, id = id)

    if request.method == 'POST':
        form = EditDeploymentStatusForm(request.POST, instance = obj)
        if form.is_valid():
            form.save()
            deploymentid=DeploymentType.objects.get(id=id)
            return redirect('deploymentlist')
    else:
        form = EditDeploymentStatusForm(instance = obj)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect("/wwdb/configuration/deployment/%i/editstatus" % deploymenttypeid.pk)

    context["form"] = form
    return render(request, "wwdb/configuration/deploymenteditstatus.html", context)

def deploymentadd(request):
    context ={}
    form = AddDeploymentForm(request.POST or None)
    if request.method == "POST":
        form = AddDeploymentForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect('deploymentlist')
    else:
        form = AddDeploymentForm 
        if 'submitted' in request.GET:
            submitted = True
            return render(request, 'wwdb/configuration/deploymentadd.html', {'form':form, 'submitted':submitted, 'id':id})

    context['form']= form

    return render(request, 'wwdb/configuration/deploymentadd.html', context)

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
    context ={}
    form = BreaktestAddForm(request.POST or None)
    if request.method == "POST":
        form = BreaktestAddForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect('/wwdb/maintenance/breaktestlist')
    else:
        form = BreaktestAddForm
        if 'submitted' in request.GET:
            submitted = True
            return render(request, 'wwdb/maintenance/breaktestadd.html', {'form':form, 'submitted':submitted, 'id':id})
 
    context['form']= form

    return render(request, "wwdb/maintenance/breaktestadd.html", context)

def breaktestdetail(request, pk):
    context ={}
    context["breaktest"] = get_object_or_404(Breaktest, pk=pk)     
    return render(request, "wwdb/maintenance/breaktestdetail.html", context)

def breaktestedit(request, id):
    context ={}
    obj = get_object_or_404(Breaktest, id = id)

    if request.method == 'POST':
        form = BreaktestEditForm(request.POST, request.FILES, instance = obj)
        if form.is_valid():
            form.save()
            breaktestid=Breaktest.objects.get(id=id)
            return HttpResponseRedirect("/wwdb/maintenance/breaktestlist")
    else:
        form = BreaktestEditForm(instance = obj)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect("/wwdb/maintenance/breaktest/%i/edit" % breaktestid.pk)

    context["form"] = form
    return render(request, "wwdb/maintenance/breaktestedit.html", context)


"""
LUBRICATION
Classes related to create, update, view Lubrication model
"""

def lubricationlist(request):
    lubrication = Lubrication.objects.order_by('-date')

    context = {
        'lubrication': lubrication, 
        }

    return render(request, 'wwdb/maintenance/lubricationlist.html', context=context)

def lubricationadd(request):
    context ={}
    form = LubricationAddForm(request.POST or None)
    if request.method == "POST":
        form = LubricationAddForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect('/wwdb/maintenance/lubricationlist')
    else:
        form = LubricationAddForm
        if 'submitted' in request.GET:
            submitted = True
            return render(request, 'wwdb/maintenance/lubricationadd.html', {'form':form, 'submitted':submitted, 'id':id})
 
    context['form']= form

    return render(request, "wwdb/maintenance/lubricationadd.html", context)

def lubricationdetail(request, pk):
    context ={}
    context["lubrication"] = get_object_or_404(Lubrication, pk=pk)     
    return render(request, "wwdb/maintenance/lubricationdetail.html", context)

def lubricationedit(request, id):
    context ={}
    obj = get_object_or_404(Lubrication, id = id)

    if request.method == 'POST':
        form = LubricationEditForm(request.POST, instance = obj)
        if form.is_valid():
            form.save()
            lubricationid=Lubrication.objects.get(id=id)
            return HttpResponseRedirect("/wwdb/maintenance/lubricationlist")
    else:
        form = LubricationEditForm(instance = obj)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect("/wwdb/maintenance/lubrication/%i/edit" % lubricationid.pk)

    context["form"] = form
    return render(request, "wwdb/maintenance/lubricationedit.html", context)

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


def save_cutback(form):
    """Save a cutback or retermination from AddCutbackReterminationForm.

    Wet end: the record keeps the dry end tag the wire has (or already had,
    when editing). Dry end: the wet end tag carries over from the cutback
    before this one, and if this is the wire's latest dry-end cutback its
    dry end tag becomes the wire's. The length is worked out from the two.
    """
    with transaction.atomic():
        cutback = form.save(commit=False)
        wire = cutback.wire
        if cutback.end == CutbackRetermination.DRY:
            before = CutbackRetermination.objects.none()
            if wire:
                before = wire.wire_cutback_retermination.exclude(pk=cutback.pk)
                if cutback.date:
                    before = before.filter(
                        Q(date__lt=cutback.date)
                        | Q(date=cutback.date, id__lt=cutback.pk or 0))
            previous = before.order_by('date', 'id').last()
            cutback.wetendtag = previous.wetendtag if previous else None
        elif cutback.dryendtag is None:
            cutback.submit_dry_end_tag()
        cutback.submit_length()
        cutback.save()

        if wire and cutback.end == CutbackRetermination.DRY:
            latest_dry = (wire.wire_cutback_retermination
                          .filter(end=CutbackRetermination.DRY)
                          .order_by('date', 'id').last())
            if latest_dry and latest_dry.pk == cutback.pk:
                wire.dryendtag = cutback.dryendtag
                wire.save(update_fields=['dryendtag'])
    return cutback


def cutbackreterminationedit(request, id):
    context ={}
    obj = get_object_or_404(CutbackRetermination, id = id)

    if request.method == 'POST':
        form = AddCutbackReterminationForm(request.POST, instance = obj)
        if form.is_valid():
            save_cutback(form)
            return HttpResponseRedirect('/wwdb/maintenance/cutbackreterminationlist')
    else:
        form =AddCutbackReterminationForm(instance = obj)

    context["form"] = form
    return render(request, "wwdb/maintenance/cutbackreterminationedit.html", context)


class CutbackReterminationDetail(DetailView):
    model = CutbackRetermination
    template_name="wwdb/maintenance/cutbackreterminationdetail.html"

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
            return redirect("/wwdb/maintenance/cutbackreterminationlist")
    else:
        form = AddCutbackReterminationForm(initial={'wire': wire.pk} if wire else None)
        submitted = request.GET.get('submitted', False)

    context = {'form': form, 'submitted': submitted}
    return render(request, 'wwdb/maintenance/cutbackreterminationadd.html', context)

class CutbackreterminationDelete(AdminRequiredMixin, DeleteView):
    model = CutbackRetermination
    template_name="wwdb/maintenance/cutbackreterminationdelete.html"
    success_url= reverse_lazy('cutbackreterminationlist')

"""
Cruises
Classes related to create, update, view Cruise model
"""

def cruiseedit(request, id):
    obj = get_object_or_404(Cruise, id=id)

    if request.method == 'POST':
        form = EditCruiseForm(request.POST, instance=obj)
        if form.is_valid():
            form.save()
            return redirect('cruiseconfigurehome')
    else:
        form = EditCruiseForm(instance=obj)

    context = {
        "form": form
    }
    return render(request, "wwdb/configuration/cruiseedit.html", context)

def cruiseadd(request):
    context ={}
    form = CruiseAddForm(request.POST or None)
    if request.method == "POST":
        form = CruiseAddForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect('cruiseconfigurehome')
    else:
        form = CruiseAddForm 
        if 'submitted' in request.GET:
            submitted = True
            return render(request, 'wwdb/configuration/cruiseadd.html', {'form':form, 'submitted':submitted, 'id':id})

    context['form']= form

    return render(request, 'wwdb/configuration/cruiseadd.html', context)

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

    is_fresh = False
    try:
        status_time = datetime.fromisoformat(status.get('updated_at') or '')
        age_seconds = (datetime.now(status_time.tzinfo) - status_time).total_seconds()
        is_fresh = 0 <= age_seconds <= 30
    except (ValueError, TypeError):
        pass

    streams = status.get('streams') or []
    listening = bool(streams) and all(item.get('listening', False) for item in streams)
    return status, is_fresh and listening


def format_age(seconds):
    if seconds < 60:
        return f"{seconds} seconds ago"
    if seconds < 3600:
        return f"{seconds // 60} minutes ago"
    return f"{seconds // 3600} hours ago"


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
    return {'stream': stream, 'runtime': runtime,
            'packet_age': packet_age, 'age_seconds': age_seconds}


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
    return render(request, 'wwdb/system/logging_status.html', {
        'logger_service': 'docker logger',
        'is_active': is_active,
        'service_logs': 'Logger status is read from logging_status.json.',
        'streams': streams,
        'stream_statuses': [stream_status(stream, logger_status) for stream in streams],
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
