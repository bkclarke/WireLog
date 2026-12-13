"""Cruises from the ship's OpenVDM (https://github.com/OceanDataTools/openvdm).

OpenVDM's read API needs no login. Used here:

- `GET <url>/api/warehouse/getCruiseConfig`: the current cruise (cruiseID, cruiseName, cruisePI,
  cruiseLocation, cruiseStartDate, cruiseEndDate, cruiseStartPort, cruiseEndPort), its dates
  written 'YYYY/MM/DD HH:MM'. Transfer credentials are taken out by OpenVDM.
- `GET <url>/api/warehouse/getCruises`: every cruise ID in the warehouse, newest first.
- `GET <url>/api/warehouse/getCruiseConfigFn`: the cruise config file's name
  (cruise_config.json by default), which OpenVDM writes into each cruise's directory, served at
  `<url>/CruiseData/<cruiseID>/<file>`, with the same keys: so a past cruise reads like the
  current one.

The address is Setup › Vessel's OpenVDM address, as WireLog's server reaches it.
"""

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime

from django.conf import settings

from .models import Cruise, SiteSettings

TIMEOUT = settings.OPENVDM_TIMEOUT  # [s] each request (.env OPENVDM_TIMEOUT)
MAX_BYTES = 5_000_000
DATE_FORMATS = ('%Y/%m/%d %H:%M', '%Y/%m/%d %H:%M:%S', '%Y/%m/%d', '%Y-%m-%d %H:%M',
                '%Y-%m-%d %H:%M:%S', '%Y-%m-%d', '%Y-%m-%dT%H:%M:%S', '%Y/%m/%dT%H:%M:%SZ')


class OpenVDMError(Exception):
    """OpenVDM can't be reached or its answer can't be read; the message says which."""


@dataclass
class OpenVDMCruise:
    """A cruise as OpenVDM describes it, in WireLog's terms."""
    number: str
    name: str = ''
    chief_scientist: str = ''
    location: str = ''
    startdate: date | None = None
    enddate: date | None = None
    start_port: str = ''
    end_port: str = ''

    FIELDS = ('number', 'name', 'chief_scientist', 'location', 'startdate', 'enddate', 'start_port', 'end_port')

    def initial(self):
        """CruiseForm's initial values."""
        return {f: getattr(self, f) for f in self.FIELDS if getattr(self, f) not in (None, '')}

    def existing(self):
        """The WireLog cruise with this cruise ID, if any."""
        return Cruise.objects.filter(number=self.number).first()


def base_url():
    """The OpenVDM address, without a trailing slash. Raises OpenVDMError without one."""
    url = SiteSettings.load().openvdm_url.strip().rstrip('/')
    if not url:
        raise OpenVDMError('No OpenVDM address: set it in Setup › Vessel.')
    if urllib.parse.urlsplit(url).scheme not in ('http', 'https'):
        raise OpenVDMError(f'The OpenVDM address {url} must start with http:// or https://.')
    return url


def get_json(path, url=None):
    """GET <url><path> as JSON. Raises OpenVDMError."""
    address = (url or base_url()) + path
    request = urllib.request.Request(address, headers={'Accept': 'application/json', 'User-Agent': 'WireLog'})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            body = response.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as error:
        raise OpenVDMError(f'{address} answered {error.code} {error.reason}.') from None
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        reason = getattr(error, 'reason', error)
        raise OpenVDMError(f"Can't reach {address}: {reason}. Check the address in Setup › Vessel, and "
                           "that WireLog's server is on a network that reaches OpenVDM.") from None
    if len(body) > MAX_BYTES:
        raise OpenVDMError(f'{address} sent more than {MAX_BYTES // 1_000_000} MB.')
    try:
        return json.loads(body)
    except ValueError:
        raise OpenVDMError(f"{address} didn't send JSON: is this OpenVDM's address?") from None


def parse_date(value):
    """An OpenVDM date ('2026/07/09 15:12') as a date, or None."""
    text = str(value or '').strip()
    if not text:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(text.replace('Z', '+00:00')).date()
    except ValueError:
        return None


def from_config(config):
    """An OpenVDMCruise from a cruise config (the API's or a cruise_config.json)."""
    if not isinstance(config, dict) or not str(config.get('cruiseID') or '').strip():
        raise OpenVDMError('The cruise config has no cruiseID.')

    def text(key):
        return str(config.get(key) or '').strip()

    return OpenVDMCruise(
        number=text('cruiseID'), name=text('cruiseName'), chief_scientist=text('cruisePI'),
        location=text('cruiseLocation'), startdate=parse_date(config.get('cruiseStartDate')),
        enddate=parse_date(config.get('cruiseEndDate')), start_port=text('cruiseStartPort'),
        end_port=text('cruiseEndPort'))


def current_cruise(url=None):
    return from_config(get_json('/api/warehouse/getCruiseConfig', url))


def cruise_ids(url=None):
    ids = get_json('/api/warehouse/getCruises', url)
    if not isinstance(ids, list):
        raise OpenVDMError('getCruises didn\'t send a list of cruise IDs.')
    return [str(i) for i in ids]


def past_cruise(cruise_id, url=None):
    """A cruise from its cruise_config.json in the warehouse."""
    url = url or base_url()
    if cruise_id not in cruise_ids(url):
        raise OpenVDMError(f'OpenVDM has no cruise {cruise_id}.')
    name = get_json('/api/warehouse/getCruiseConfigFn', url).get('cruiseConfigFn') or 'cruise_config.json'
    path = f'/CruiseData/{urllib.parse.quote(cruise_id)}/{urllib.parse.quote(name)}'
    return from_config(get_json(path, url))


def cruise(cruise_id, url=None):
    """The current cruise if it has this ID, else the past one."""
    current = current_cruise(url)
    return current if current.number == cruise_id else past_cruise(cruise_id, url)


def update_open_cruise(today=None, url=None):
    """Keep the WireLog cruise matching OpenVDM's current cruise up to date while OpenVDM gives
    it no end date: an end date before today (or none) becomes today, for the cruise report and
    the RVSS checks. A planned end date still to come is kept. Returns the cruise it changed, or
    None."""
    today = today or date.today()
    current = current_cruise(url)
    cruise = current.existing()
    if cruise is None or current.enddate is not None:
        return None
    if cruise.startdate and today < cruise.startdate:
        return None
    if cruise.enddate is None or cruise.enddate < today:
        cruise.enddate = today
        cruise.save(update_fields=['enddate'])
        return cruise
    return None
