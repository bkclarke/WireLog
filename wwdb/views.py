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
from django.shortcuts import render, get_object_or_404, redirect
import pandas as pd
from django.db.models import Count, Q
import pyodbc 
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
import traceback
from django.db import transaction
from django.utils import timezone
from django.contrib.auth.decorators import login_not_required, user_passes_test
from django.conf import settings
from django.contrib import messages
from django.db import IntegrityError
from django.http import HttpResponseForbidden
from django.views.decorators.http import require_http_methods, require_POST
import traceback

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied


class AdminRequiredMixin(UserPassesTestMixin):
    """Allow a class-based view only for administrators (superusers).

    Logged-in users who are not admins get 403 Forbidden.
    """

    def test_func(self):
        return self.request.user.is_superuser


def winch_logging_edit(request, winch_id):
    winch = get_object_or_404(Winch, pk=winch_id)

    if request.method == 'POST':
        form = WinchLoggingForm(request.POST, instance=winch)

        if form.is_valid():
            form.save()
            return redirect('logging_configuration')

        # Preserve the submitted form and its validation errors.
        streams = UDPStream.objects.select_related('winch').all()
        winches = Winch.objects.all()

        winch_forms = [
            {
                'winch': item,
                'form': form if item.pk == winch.pk
                        else WinchLoggingForm(instance=item),
            }
            for item in winches
        ]

        return render(
            request,
            'wwdb/configuration/logging_configuration.html',
            {
                'streams': streams,
                'form': UDPStreamForm(),
                'winch_forms': winch_forms,
            }
        )

    return redirect('logging_configuration')

def logging_configuration(request):
    streams = UDPStream.objects.select_related('winch').all()
    winches = Winch.objects.all()

    winch_forms = [
        {
            'winch': winch,
            'form': WinchLoggingForm(instance=winch),
        }
        for winch in winches
    ]

    form = UDPStreamForm()

    return render(
        request,
        'wwdb/configuration/logging_configuration.html',
        {
            'streams': streams,
            'form': form,
            'winch_forms': winch_forms,
        }
    )

def udpstream_add(request):
    if request.method == 'POST':
        form = UDPStreamForm(request.POST)

        if form.is_valid():
            form.save()
            return redirect('logging_configuration')
    else:
        form = UDPStreamForm()

    streams = UDPStream.objects.select_related('winch').all()

    winches = Winch.objects.all()
    winch_forms = [
        {
            'winch': winch,
            'form': WinchLoggingForm(instance=winch),
        }
        for winch in winches
    ]

    return render(
        request,
        'wwdb/configuration/logging_configuration.html',
        {
            'streams': streams,
            'form': form,
            'winch_forms':winch_forms,
        }
    )


def udpstream_edit(request, stream_id):
    stream = get_object_or_404(UDPStream, pk=stream_id)

    if request.method == 'POST':
        form = UDPStreamForm(request.POST, instance=stream)

        if form.is_valid():
            form.save()
            return redirect('logging_configuration')
    else:
        form = UDPStreamForm(instance=stream)

    streams = UDPStream.objects.select_related('winch').all()

    winches = Winch.objects.all()
    winch_forms = [
        {
            'winch': winch,
            'form': WinchLoggingForm(instance=winch),
        }
        for winch in winches
    ]

    return render(
        request,
        'wwdb/configuration/logging_configuration.html',
        {
            'streams': streams,
            'form': form,
            'editing_stream': stream,
            'winch_forms':winch_forms,
        }
    )


def udpstream_delete(request, stream_id):
    # Only administrators can delete UDP streams.
    if not request.user.is_superuser:
        raise PermissionDenied

    stream = get_object_or_404(UDPStream, pk=stream_id)

    if request.method == 'POST':
        stream.delete()
        return redirect('logging_configuration')

    return render(
        request,
        'wwdb/configuration/udpstream_confirm_delete.html',
        {'stream': stream}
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
    print("Generating fake data...")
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
        traceback.print_exc()
        print("chart_data_zoom ERROR:", e)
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
        print(f"Error fetching data: {e}")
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
            print(form.errors)

    # No need to redefine form if it's already defined
    submitted = 'submitted' in request.GET

    context = {
        'form': form,
        'submitted': submitted,
    }

    return render(request, "wwdb/casts/caststartend.html", context)

def castlist(request):
    cast_complete = Cast.objects.filter(maxpayout__isnull=False, maxtension__isnull=False) 
    cast_flag = Cast.objects.filter((Q(flagforreview=True) | Q(maxpayout__isnull=True) | Q(maxtension__isnull=True)))
    
    castfilter = CastFilter(request.GET, queryset=cast_complete)
    cast_complete= castfilter.qs

    context = {
        'cast_complete': cast_complete,
        'cast_flag': cast_flag,
       }

    return render(request, 'wwdb/reports/castlist.html', context=context)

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

def castmanualedit(request, id):
    context ={}
    obj = Cast.objects.get(id=id)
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


def castdetail(request, id):
    context ={}
    context["cast"] = Cast.objects.get(id = id)     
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
    operators = WinchOperator.objects.all()
    deployments = DeploymentType.objects.all()
    active_wire = Wire.objects.filter(status=True)
    winches = Winch.objects.all()
    cruises = Cruise.objects.all()

    context = {
        'operators': operators,
        'deployments': deployments,
        'active_wire': active_wire,
        'winches': winches,
        'cruises' : cruises,
       }

    return render(request, 'wwdb/configuration/cruiseconfiguration.html', context=context)

def wireeditfactorofsafety(request, id):
    context ={}
    obj = get_object_or_404(Wire, id = id)

    if request.method == 'POST':
        form = EditFactorofSafetyForm(request.POST, instance = obj)
        if form.is_valid():
            form.save()
            wireid=Wire.objects.get(id=id)
            return HttpResponseRedirect("/wwdb/configuration/cruiseconfiguration")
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
    wire=Wire.objects.filter(id=pk)
    wire_object=wire.last()
    cutback_retermination=CutbackRetermination.objects.filter(wire=pk)
    break_test=Breaktest.objects.filter(wire=pk)
    lubrication=Lubrication.objects.filter(wire=pk)

    context ={
        'wire':wire,
        'wire_object':wire_object,
        'cutback_retermination':cutback_retermination,
        'break_test':break_test,
        'lubrication':lubrication,
        }

    return render(request, "wwdb/reports/wirereport.html", context)

def cruiselist(request):
    cruises = Cruise.objects.order_by('-startdate')

    context = {
        'cruises': cruises,
       }

    return render(request, 'wwdb/reports/cruiselist.html', context=context)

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

def castplot(request, pk):

    obj = get_object_or_404(Cast, id=pk)

    conn = pyodbc.connect('Driver={SQL Server};'
                            'Server=192.168.1.90, 1433;'
                            'Database=WinchDb;'
                            'Trusted_Connection=no;'
			        'UID=remoteadmin;'
			        'PWD=eris.2003;')

    winch=(obj.winch.name)
    startcal=str(obj.startdate)
    endcal=str(obj.enddate)

    df=pd.read_sql_query("SELECT * FROM " + winch + " WHERE DateTime BETWEEN '" + startcal + "' AND '" + endcal + "'", conn)

    df_tension_datetime=df.loc[:,['DateTime','Tension','Payout']]
    df_json=df_tension_datetime.to_json(orient='records')

    return render(request, 'wwdb/reports/castplot.html', {'df_json': df_json})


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
    wirelocations = WireLocation.objects.all()
    
    context = {
        'wirelocations': wirelocations,
        }

    return render(request, 'wwdb/inventories/wirelocationlist.html', context=context)

def wirelocationadd(request):
    context ={}
    form = WireLocationForm(request.POST or None)
    if request.method == "POST":
        form = WireLocationForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect('/wwdb/inventories/wirelocationlist')
    else:
        form = WireLocationForm 
        if 'submitted' in request.GET:
            submitted = True
            return render(request, 'wwdb/inventories/wirelocationadd.html', {'form':form, 'submitted':submitted, 'id':id})
 
    context['form']= form

    return render(request, "wwdb/inventories/wirelocationadd.html", context)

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
    wires_in_use = Wire.objects.filter(status=True)
    wires_in_storage = Wire.objects.filter(status=False)
    wires = Wire.objects.all()
    
    today_start = datetime.combine(datetime.today(), dt_time.min)
    today_end = datetime.combine(datetime.today(), dt_time.max)

    wire_data = []
    for wire in wires:
        last_cutback = wire.active_wire_cutback
        if last_cutback:
            last_cutback_dt = datetime.combine(last_cutback.date, dt_time.min)
            
            casts_count = Cast.objects.filter(
                wire=wire,
                startdate__gte=last_cutback_dt,
                startdate__lte=today_end
            ).count()
        else:
            casts_count = 0

        wire_data.append({
            'wire': wire,
            'casts_count': casts_count
        })

    context = {
        'wires_in_use': wires_in_use,
        'wires_in_storage': wires_in_storage,
        'wire_data': wire_data,
    }

    return render(request, 'wwdb/inventories/wirelist.html', context)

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

class WireDetail(DetailView):
    model = Wire
    template_name="wwdb/inventories/wiredetail.html"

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
                print("ERROR WHILE ADDING WIRE:")
                traceback.print_exc()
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
def swttablelistget(request):
    context = {}
    wires = Wire.objects.all()
    # Filter in Python based on the active_winch property
    wires_with_active_winch = [wire for wire in wires if wire.active_winch is not None]
    
    context = {
        'wires': wires_with_active_winch
    }
    
    return render(request, 'wwdb/configuration/swttablelist.html', context)

def swttableadd(request):
    context = {'form': SWTTableForm()}
    return render(request, 'wwdb/configuration/swttableadd.html', context)

@require_POST
def swttableaddsubmit(request):
    context = {}
    form = SWTTableForm(request.POST)
    context['form'] = form
    if form.is_valid():
        context['wire'] = form.save()
    else:
        return render(request, 'wwdb/configuration/swttableadd.html', context)
    return render(request, 'wwdb/configuration/swttablerow.html', context)

def swttableaddcancel(request):
    return HttpResponse()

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


@require_http_methods(['POST', 'DELETE'])
def swttabledelete(request, wire_pk):
    return admin_table_delete(request, Wire, wire_pk, 'wire')

def swttableedit(request, wire_pk):
    wire = Wire.objects.get(pk=wire_pk)
    context = {}
    context['wire'] = wire
    context['form'] = SWTTableForm(initial={
        'factorofsafety': wire.factorofsafety,
    })

    return render(request, 'wwdb/configuration/swttableedit.html', context)

def swttableeditsubmit(request, wire_pk):
    wire = Wire.objects.get(pk=wire_pk)
    context = {}
    context['wire'] = wire
    if request.method == 'POST':
        form = SWTTableForm(request.POST, instance=wire)
        if form.is_valid():
            form.save()
        else:
            return render(request, 'wwdb/configuration/swttableedit.html', context)
    return render(request, 'wwdb/configuration/swttablerow.html', context)

def winchtablelistget(request):
    context = {}
    context['winch'] = Winch.objects.all()
    return render(request, 'wwdb/configuration/winchtablelist.html', context)

def winchtableadd(request):
    context = {'form': WinchTableForm()}
    return render(request, 'wwdb/configuration/winchtableadd.html', context)

@require_POST
def winchtableaddsubmit(request):
    context = {}
    form = WinchTableForm(request.POST)
    context['form'] = form
    if form.is_valid():
        context['winch'] = form.save()
    else:
        return render(request, 'wwdb/configuration/winchtableadd.html', context)
    return render(request, 'wwdb/configuration/winchtablerow.html', context)

def winchtableaddcancel(request):
    return HttpResponse()

@require_http_methods(['POST', 'DELETE'])
def winchtabledelete(request, winch_pk):
    return admin_table_delete(request, Winch, winch_pk, 'winch')

def winchtableedit(request, winch_pk):
    winch = Winch.objects.get(pk=winch_pk)
    context = {}
    context['winch'] = winch
    context['form'] = WinchTableForm(initial={
        'name':winch.name,
        'status': winch.status,
        'ship':winch.ship,
        'institution':winch.institution,
    })
    return render(request, 'wwdb/configuration/winchtableedit.html', context)

def winchtableeditsubmit(request, winch_pk):
    context = {}
    winch= Winch.objects.get(pk=winch_pk)
    context['winch'] = winch
    if request.method == 'POST':
        form = WinchTableForm(request.POST, instance=winch)
        if form.is_valid():
            form.save()
        else:
            return render(request, 'wwdb/configuration/winchtablerow.html', context)
    return render(request, 'wwdb/configuration/winchtablerow.html', context)

class WinchList(ListView):
    model = Winch
    template_name="wwdb/inventories/winchlist.html"

class WinchDetail(DetailView):
    model = Winch
    template_name="wwdb/inventories/winchdetail.html"

class WinchEdit(UpdateView):
    model = Winch
    template_name="wwdb/inventories/winchedit.html"
    fields=['locationid','ship','institution','manufacturer']

def wincheditstatus(request, id):
    context ={}
    obj = get_object_or_404(Winch, id = id)

    if request.method == 'POST':
        form = EditWinchStatusForm(request.POST, instance = obj)
        if form.is_valid():
            form.save()
            winchid=Winch.objects.get(id=id)
            return HttpResponseRedirect("/wwdb/configuration/cruiseconfiguration")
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
            return HttpResponseRedirect('/wwdb/configuration/cruiseconfiguration')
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

def operatortablelistget(request):
    context = {}
    context['winchoperator'] = WinchOperator.objects.all()
    return render(request, 'wwdb/configuration/operatortablelist.html', context)

def operatortableadd(request):
    context = {'form': WinchOperatorTableForm()}
    return render(request, 'wwdb/configuration/operatortableadd.html', context)

@require_POST
def operatortableaddsubmit(request):
    context = {}
    form = WinchOperatorTableForm(request.POST)
    context['form'] = form
    if form.is_valid():
        context['winchoperator'] = form.save()
    else:
        return render(request, 'wwdb/configuration/operatortableadd.html', context)
    return render(request, 'wwdb/configuration/operatortablerow.html', context)

def operatortableaddcancel(request):
    return HttpResponse()

@require_http_methods(['POST', 'DELETE'])
def operatortabledelete(request, winchoperator_pk):
    return admin_table_delete(request, WinchOperator, winchoperator_pk, 'operator')

def operatortableedit(request, winchoperator_pk):
    winchoperator = WinchOperator.objects.get(pk=winchoperator_pk)
    context = {}
    context['winchoperator'] = winchoperator
    context['form'] = WinchOperatorTableForm(initial={
        'firstname':winchoperator.firstname,
        'lastname': winchoperator.lastname,
        'status': winchoperator.status,
        'username': winchoperator.username,
    })
    return render(request, 'wwdb/configuration/operatortableedit.html', context)

def operatortableeditsubmit(request, winchoperator_pk):
    context = {}
    winchoperator = WinchOperator.objects.get(pk=winchoperator_pk)
    context['winchoperator'] = winchoperator
    if request.method == 'POST':
        form = WinchOperatorTableForm(request.POST, instance=winchoperator)
        if form.is_valid():
            form.save()
        else:
            return render(request, 'wwdb/configuration/operatortableedit.html', context)
    return render(request, 'wwdb/configuration/operatortablerow.html', context)


class OperatorList(ListView):
    model = WinchOperator
    template_name="wwdb/configuration/operatorlist.html"

class OperatorDetail(DetailView):
    model = WinchOperator
    template_name="wwdb/configuration/operatordetail.html"

class OperatorEdit(UpdateView):
    model = WinchOperator
    template_name="wwdb/configuration/operatoredit.html"
    fields=['username','firstname','lastname','status']


def operatoreditstatus(request, id):
    context ={}
    obj = get_object_or_404(WinchOperator, id = id)

    if request.method == 'POST':
        form = EditOperatorStatusForm(request.POST, instance = obj)
        if form.is_valid():
            form.save()
            operatorid=WinchOperator.objects.get(id=id)
            return HttpResponseRedirect("/wwdb/configuration/cruiseconfiguration")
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
    fields=['username','firstname','lastname','status']

def operatoradd(request):
    context ={}
    form = AddOperatorForm(request.POST or None)
    if request.method == "POST":
        form = AddOperatorForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect("/wwdb/configuration/cruiseconfiguration")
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
def deploymenttablelistget(request):
    context = {}
    context['deployment'] = DeploymentType.objects.all()
    return render(request, 'wwdb/configuration/deploymenttablelist.html', context)

def deploymenttableadd(request):
    context = {'form': DeploymentTableForm()}
    return render(request, 'wwdb/configuration/deploymenttableadd.html', context)

@require_POST
def deploymenttableaddsubmit(request):
    context = {}
    form = DeploymentTableForm(request.POST)
    context['form'] = form
    if form.is_valid():
        context['deployment'] = form.save()
    else:
        return render(request, 'wwdb/configuration/deploymenttableadd.html', context)
    return render(request, 'wwdb/configuration/deploymenttablerow.html', context)

def deploymenttableaddcancel(request):
    return HttpResponse()

@require_http_methods(['POST', 'DELETE'])
def deploymenttabledelete(request, deployment_pk):
    return admin_table_delete(request, DeploymentType, deployment_pk, 'deployment type')

def deploymenttableedit(request, deployment_pk):
    deployment = DeploymentType.objects.get(pk=deployment_pk)
    context = {}
    context['deployment'] = deployment
    context['form'] = DeploymentTableForm(initial={
        'status':deployment.status,
        'name': deployment.name,
        'equipment': deployment.equipment,
        'notes': deployment.notes,
    })
    return render(request, 'wwdb/configuration/deploymenttableedit.html', context)

def deploymenttableeditsubmit(request, deployment_pk):
    context = {}
    deployment = DeploymentType.objects.get(pk=deployment_pk)
    context['deployment'] = deployment
    if request.method == 'POST':
        form = DeploymentTableForm(request.POST, instance=deployment)
        if form.is_valid():
            form.save()
        else:
            return render(request, 'wwdb/configuration/deploymenttableedit.html', context)
    return render(request, 'wwdb/configuration/deploymenttablerow.html', context)

class DeploymentList(ListView):
    model = DeploymentType
    template_name="wwdb/configuration/deploymentlist.html"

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
            return HttpResponseRedirect("/wwdb/configuration/cruiseconfiguration")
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
            return HttpResponseRedirect("/wwdb/configuration/cruiseconfiguration")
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

def breaktestdetail(request, id):
    context ={}
    context["breaktest"] = Breaktest.objects.get(id = id)     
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

def lubricationdetail(request, id):
    context ={}
    context["lubrication"] = Lubrication.objects.get(id = id)     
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


def cutbackreterminationedit(request, id):
    context ={}
    obj = get_object_or_404(CutbackRetermination, id = id)

    if request.method == 'POST':
        form = AddCutbackReterminationForm(request.POST, instance = obj)
        if form.is_valid():
            form.save()
            obj.edit_length()
            obj.save()
            return HttpResponseRedirect('/wwdb/maintenance/cutbackreterminationlist')
    else:
        form =AddCutbackReterminationForm(instance = obj)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect("/wwdb/maintenance/cutbackretermination/%i/edit" % cutbackreterminationid.pk)

    context["form"] = form
    return render(request, "wwdb/maintenance/cutbackreterminationedit.html", context)


class CutbackReterminationDetail(DetailView):
    model = CutbackRetermination
    template_name="wwdb/maintenance/cutbackreterminationdetail.html"

def cutbackreterminationadd(request):
    submitted = False

    if request.method == "POST":
        form = AddCutbackReterminationForm(request.POST, request.FILES)
        if form.is_valid():
            obj = form.save()
            obj.submit_dry_end_tag()
            obj.submit_length()
            obj.save()
            return redirect("/wwdb/maintenance/cutbackreterminationlist")
    else:
        form = AddCutbackReterminationForm() 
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

def cruisetablelistget(request):
    context = {}
    context['cruise'] = Cruise.objects.all()
    return render(request, 'wwdb/configuration/cruisetablelist.html', context)

def cruisetableadd(request):
    context = {'form': CruiseTableForm()}
    return render(request, 'wwdb/configuration/cruisetableadd.html', context)

@require_POST
def cruisetableaddsubmit(request):
    context = {}
    form = CruiseTableForm(request.POST)
    context['form'] = form
    if form.is_valid():
        context['cruise'] = form.save()
    else:
        return render(request, 'wwdb/configuration/cruisetableadd.html', context)
    return render(request, 'wwdb/configuration/cruisetablerow.html', context)

def cruisetableaddcancel(request):
    return HttpResponse()

@require_http_methods(['POST', 'DELETE'])
def cruisetabledelete(request, cruise_pk):
    return admin_table_delete(request, Cruise, cruise_pk, 'cruise')

def cruisetableedit(request, cruise_pk):
    cruise = Cruise.objects.get(pk=cruise_pk)
    context = {}
    context['cruise'] = cruise
    context['form'] = CruiseTableForm(initial={
        'number':cruise.number,
        'startdate': cruise.startdate,
        'enddate': cruise.enddate,
    })
    return render(request, 'wwdb/configuration/cruisetableedit.html', context)

def cruisetableeditsubmit(request, cruise_pk):
    context = {}
    cruise = Cruise.objects.get(pk=cruise_pk)
    context['cruise'] = cruise
    if request.method == 'POST':
        form = CruiseTableForm(request.POST, instance=cruise)
        if form.is_valid():
            form.save()
        else:
            return render(request, 'wwdb/configuration/cruisetablerow.html', context)
    return render(request, 'wwdb/configuration/cruisetablerow.html', context)

def cruiseedit(request, id):
    obj = get_object_or_404(Cruise, id=id)

    if request.method == 'POST':
        form = EditCruiseForm(request.POST, instance=obj)
        if form.is_valid():
            form.save()
            return redirect('/wwdb/configuration/cruiseconfiguration')  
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
            return HttpResponseRedirect("/wwdb/configuration/cruiseconfiguration")
    else:
        form = CruiseAddForm 
        if 'submitted' in request.GET:
            submitted = True
            return render(request, 'wwdb/configuration/cruiseadd.html', {'form':form, 'submitted':submitted, 'id':id})

    context['form']= form

    return render(request, 'wwdb/configuration/cruiseadd.html', context)

class CruiseDelete(AdminRequiredMixin, DeleteView):
    model = Cruise
    template_name="wwdb/cruiseconfiguration/cruisedelete.html"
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

@user_passes_test(lambda user: user.is_superuser)
def logging_status(request):
    logger_service = 'docker logger'

    status_file = settings.BASE_DIR / 'persistent' / 'logging_status.json'
    service_logs = 'Logger status is read from logging_status.json.'

    is_active=False

    streams = UDPStream.objects.select_related('winch').order_by(
        'winch__name', 'port'
    )

    # Read live status reported by the UDP logger.
    logger_status = {
        'updated_at': None,
        'streams': [],
        'error': None,
    }

    try:
        with open(status_file, 'r', encoding='utf-8') as file:
            logger_status = json.load(file)
            logger_status['error'] = None

        updated_at = logger_status.get('updated_at')
        status_is_fresh = False

        if updated_at:
            try:
                status_time = datetime.fromisoformat(updated_at)
                current_time = datetime.now(status_time.tzinfo)
                age_seconds = (current_time - status_time).total_seconds()
                status_is_fresh = 0 <= age_seconds <= 30
            except (ValueError, TypeError):
                status_is_fresh = False

        streams_are_listening = bool(logger_status.get('streams')) and all(
            stream.get('listening', False)
            for stream in logger_status.get('streams', [])
        )

        is_active = status_is_fresh and streams_are_listening

    except (OSError, json.JSONDecodeError) as error:
        logger_status['error'] = str(error)
        is_active = False

    # Match runtime status to each configured UDP stream.
    runtime_by_port = {
        (item.get('winch_id'), item.get('port')): item
        for item in logger_status.get('streams', [])
    }
    
    stream_statuses = []
    for stream in streams:
        runtime = runtime_by_port.get((stream.winch_id, stream.port), {})
        
        last_received = runtime.get('last_received')

        if last_received:
            try:
                received_at = datetime.fromisoformat(last_received)
                current_time = timezone.now()

                if timezone.is_naive(received_at):
                    received_at = received_at.replace(
                        tzinfo=current_time.tzinfo
                    )

                age_seconds = max(
                    0,
                    int((current_time - received_at).total_seconds())
                )

                if age_seconds < 60:
                    packet_age = f"{age_seconds} seconds ago"
                elif age_seconds < 3600:
                    packet_age = f"{age_seconds // 60} minutes ago"
                else:
                    packet_age = f"{age_seconds // 3600} hours ago"

            except (ValueError, TypeError):
                packet_age = "Timestamp unavailable"
        else:
            packet_age = "Never received"


        stream_statuses.append({
            'stream': stream,
            'runtime': runtime,
            'packet_age': packet_age,
        })


    context = {
        'logger_service': logger_service,
        'is_active': is_active,
        'service_logs': service_logs,
        'streams': streams,
        'stream_statuses': stream_statuses,
        'logger_status': logger_status,
    }

    return render(
        request,
        'wwdb/system/logging_status.html',
        context
    )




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
