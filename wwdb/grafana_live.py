"""
Send winch readings to Grafana Live.

The logger (listen_write.py) hands every reading it parses to a
GrafanaLiveWriter, which posts them to Grafana's push endpoint,
POST /api/live/push/<stream id>, in InfluxDB line protocol. Each winch
becomes its own measurement, so in Grafana it shows up as the channel
stream/<stream id>/<winch>.

Modelled on OpenRVDAS's GrafanaLiveWriter
(logger/writers/grafana_live_writer.py): readings go into a bounded queue
and a background thread posts them about once a second, so a slow or
unreachable Grafana server never holds up the logger. When the queue is
full, new readings are dropped and counted.

Settings come from the environment (see .env.example):

    GRAFANA_LIVE_URL     Grafana's address, e.g. http://grafana.ship:3000.
                         Leave unset to turn Grafana Live off.
    GRAFANA_LIVE_STREAM  Stream id, default "wirelog".
    GRAFANA_TOKEN_FILE   File holding a Grafana service account token (best).
    GRAFANA_API_TOKEN    The token itself, if no token file is used.

This module does not use Django, so it can be tested on its own.
"""

import logging
import os
import queue
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime

log = logging.getLogger(__name__)

# Grafana channel names allow only these characters in each part.
UNSAFE_CHANNEL_CHARS = re.compile(r'[^A-Za-z0-9_-]+')


def channel_part(text):
    """Make text safe to use as part of a Grafana Live channel name."""
    cleaned = UNSAFE_CHANNEL_CHARS.sub('_', str(text or '').strip()).strip('_')
    return cleaned or 'unknown'


def read_token(token_file=None, token=None):
    """Return the API token: from the token file if it has one, else the value given."""
    if token_file:
        try:
            with open(os.path.expanduser(token_file), encoding='utf-8') as file:
                from_file = file.read().strip()
            if from_file:
                return from_file
            log.warning('Grafana token file %s is empty', token_file)
        except OSError as error:
            log.warning('Could not read Grafana token file %s: %s', token_file, error)
    return (token or '').strip() or None


def format_line(measurement, fields, timestamp, tags=None):
    """
    Format one reading as an InfluxDB line protocol line.

    measurement[,tag=value...] field=value[,field=value...] timestamp_ns

    The timestamp is in nanoseconds, rounded to the microsecond so float
    error does not show up in the last digits.

    Numbers are always sent as floats, so a reading of exactly 150 can't
    turn a field into an integer one. None values are left out.
    """
    def escape(text):
        return str(text).replace('\\', '\\\\').replace(',', r'\,').replace(
            '=', r'\=').replace(' ', r'\ ')

    parts = []
    for key, value in fields.items():
        if value is None:
            continue
        if isinstance(value, bool):
            parts.append(f'{escape(key)}={"true" if value else "false"}')
        elif isinstance(value, (int, float)):
            parts.append(f'{escape(key)}={float(value)!r}')
        else:
            text = str(value).replace('\\', '\\\\').replace('"', '\\"')
            parts.append(f'{escape(key)}="{text}"')
    if not parts:
        return None

    tag_text = ''.join(
        f',{escape(key)}={escape(value)}'
        for key, value in sorted((tags or {}).items())
        if value not in (None, '')
    )
    return f'{escape(measurement)}{tag_text} {",".join(parts)} {round(timestamp * 1e6) * 1000}'


class GrafanaLiveWriter:
    """Post readings to one Grafana Live stream from a background thread."""

    def __init__(self, url, token, stream='wirelog', queue_size=5000,
                 send_interval=1.0, timeout=5):
        url = (url or '').strip().rstrip('/')
        if not url:
            raise ValueError('Grafana Live needs a URL')
        if not token:
            raise ValueError('Grafana Live needs an API token')
        if '://' not in url:
            url = 'http://' + url

        self.stream = channel_part(stream)
        self.push_url = f'{url}/api/live/push/{self.stream}'
        self.token = token
        self.send_interval = send_interval
        self.timeout = timeout
        self.queue = queue.Queue(maxsize=queue_size)

        self.lock = threading.Lock()
        self.stats = {
            'sent': 0,
            'dropped': 0,
            'errors': 0,
            'last_sent': None,
            'last_error': None,
        }

        self.stop_event = threading.Event()
        self.thread = threading.Thread(
            target=self._run, name='grafana-live', daemon=True)
        self.thread.start()

    @classmethod
    def from_environment(cls, environ=None):
        """Build a writer from the environment, or return None when it's turned off."""
        environ = os.environ if environ is None else environ
        url = environ.get('GRAFANA_LIVE_URL', '').strip()
        if not url:
            return None
        token = read_token(environ.get('GRAFANA_TOKEN_FILE'),
                           environ.get('GRAFANA_API_TOKEN'))
        if not token:
            log.error('GRAFANA_LIVE_URL is set but there is no token: set '
                      'GRAFANA_TOKEN_FILE or GRAFANA_API_TOKEN. '
                      'Not sending to Grafana Live.')
            return None
        return cls(url, token, environ.get('GRAFANA_LIVE_STREAM') or 'wirelog')

    def channel(self, winch_name):
        """The Grafana Live channel a winch's readings appear on."""
        return f'stream/{self.stream}/{channel_part(winch_name)}'

    def write_reading(self, winch_id, winch_name, payout, speed, tension,
                      timestamp=None):
        """Queue one reading. Never blocks; drops the reading if the queue is full."""
        line = format_line(
            channel_part(winch_name),
            {'payout': payout, 'speed': speed, 'tension': tension},
            time.time() if timestamp is None else timestamp,
            tags={'winch_id': winch_id},
        )
        if line is None:
            return
        try:
            self.queue.put_nowait(line)
        except queue.Full:
            with self.lock:
                self.stats['dropped'] += 1

    def get_stats(self):
        """A copy of the counters, plus the push URL and queue length, for the status file."""
        with self.lock:
            stats = dict(self.stats)
        stats['url'] = self.push_url
        stats['queued'] = self.queue.qsize()
        return stats

    def stop(self, timeout=5):
        """Send what's queued, then stop the thread."""
        self.stop_event.set()
        self.thread.join(timeout=timeout)

    def _take_batch(self):
        lines = []
        while True:
            try:
                lines.append(self.queue.get_nowait())
            except queue.Empty:
                return lines

    def _run(self):
        while not self.stop_event.wait(self.send_interval):
            self._send(self._take_batch())
        self._send(self._take_batch())

    def _send(self, lines):
        if not lines:
            return
        request = urllib.request.Request(
            self.push_url,
            data='\n'.join(lines).encode('utf-8'),
            method='POST',
            headers={
                'Authorization': f'Bearer {self.token}',
                'Content-Type': 'text/plain',
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout):
                pass
        except urllib.error.HTTPError as error:
            hint = {401: ' (check the API token)',
                    403: ' (the token\'s role may not allow pushing)',
                    404: ' (is Grafana Live turned on?)'}.get(error.code, '')
            self._failed(len(lines), f'HTTP {error.code} {error.reason}{hint}')
        except (urllib.error.URLError, OSError) as error:
            reason = getattr(error, 'reason', error)
            self._failed(len(lines), f'Could not reach Grafana: {reason}')
        else:
            with self.lock:
                self.stats['sent'] += len(lines)
                self.stats['last_sent'] = datetime.now().isoformat(timespec='seconds')
                self.stats['last_error'] = None

    def _failed(self, count, message):
        # Live data is only worth showing now, so failed readings are not retried.
        with self.lock:
            self.stats['errors'] += 1
            self.stats['dropped'] += count
            changed = message != self.stats['last_error']
            self.stats['last_error'] = message
        if changed:
            log.error('Grafana Live: %s', message)
