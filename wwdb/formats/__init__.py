"""Tension monitor message formats: how WireLog reads what a winch's monitor sends.

Formats are built into WireLog, one module per controller model. Users only choose, for each
UDP stream, which format it sends (and the device ID, when the format has one). Nothing about a
format depends on UDP, so other transports can use them later.

Adding a controller
-------------------
1. Collect real sample messages and the manufacturer's description of the fields and units.
2. Add a module here, e.g. `mtnw.py`, with a `MessageFormat` subclass:
   - `key` (stored on streams: never change it once used), `name` (shown to users), and
     `device_id_help` if messages carry a device ID (`has_device_id = True`);
   - `parse(text)`: the readings in one message, in the units the monitor sends, converted
     to WireLog's (m, m/min, lbs) with the constants below. Raise `ParseError` with a short
     reason for anything that isn't a valid message. Leave `time` None if messages carry no
     time (the receive time is used), and `speed` None if they carry no speed (it's worked
     out from the change in payout);
   - `encode(reading, device_id)`: the message the monitor would send, for the simulator
     (`simulate_winch --format`) and tests.
3. Register it in `FORMATS` below.
4. Add tests built from the real samples (wwdb/tests.py, MessageFormatTests): each field,
   each unit, and each kind of message it must reject.
"""

import math
from dataclasses import dataclass
from datetime import datetime

# Conversions into WireLog's units
FEET_TO_METERS = 0.3048
KILONEWTONS_TO_POUNDS = 224.80894
KILOGRAMS_TO_POUNDS = 2.2046226
TONNES_TO_POUNDS = 2204.6226


class ParseError(ValueError):
    """A message that isn't valid in its stream's format."""


@dataclass
class Reading:
    """One reading, in WireLog's units: payout [m], speed [m/min, + paying out], tension [lbs].
    time is the monitor's own clock, or None if its messages carry none; speed None means
    the message carries none."""
    payout: float
    tension: float
    speed: float | None = None
    time: datetime | None = None
    device_id: str | None = None


class MessageFormat:
    key = ''
    name = ''
    has_device_id = False
    device_id_help = ''

    def parse(self, text):
        """The readings in one message (a list: some monitors send several)."""
        raise NotImplementedError

    def encode(self, reading, device_id=None):
        """The message a monitor would send for `reading`."""
        raise NotImplementedError

    def same_device(self, received, expected):
        """Whether the device ID in a message is the stream's."""
        return str(received).strip() == str(expected).strip()

    @staticmethod
    def number(text, what):
        """A finite number from a field, or ParseError naming the field."""
        try:
            value = float(text)
        except (TypeError, ValueError):
            raise ParseError(f'{what} is not a number: {text!r}') from None
        if not math.isfinite(value):
            raise ParseError(f'{what} is not finite: {text!r}')
        return value


from wwdb.formats.lci90 import LCI90  # noqa: E402  (after the base classes it uses)

# Every format, by key. A stream's format is stored by key.
FORMATS = {f.key: f for f in (LCI90(),)}
DEFAULT = LCI90.key


def get(key):
    """The format with this key. KeyError for an unknown one."""
    return FORMATS[key]


def choices():
    """For a stream's format field: (key, name), by name."""
    return sorted(((f.key, f.name) for f in FORMATS.values()), key=lambda choice: choice[1])


class StreamDecoder:
    """Reads one stream's messages: its format, its device ID, and what a format leaves out
    (the time, from when the logger received it; the speed, from the change in payout)."""

    def __init__(self, message_format, device_id=''):
        self.format = message_format
        self.device_id = (device_id or '').strip()
        self.last = None  # (time, payout) of the last reading, for a speed

    def decode(self, data, received_at):
        """The readings in a datagram, as (time, payout, speed, tension). Raises ParseError,
        its message naming the format, for an invalid message or another device's."""
        try:
            text = data.decode('utf-8').strip() if isinstance(data, bytes) else data.strip()
        except UnicodeDecodeError:
            raise ParseError(f'{self.format.name}: not text') from None
        try:
            readings = self.format.parse(text)
        except ParseError as error:
            raise ParseError(f'{self.format.name}: {error}') from None
        out = []
        for reading in readings:
            if self.format.has_device_id and self.device_id and \
                    not self.format.same_device(reading.device_id, self.device_id):
                raise ParseError(f'{self.format.name}: device ID {reading.device_id}, '
                                 f'expected {self.device_id}')
            time = reading.time or received_at
            speed = reading.speed
            if speed is None:
                speed = 0.0
                if self.last is not None:
                    seconds = (received_at - self.last[0]).total_seconds()
                    if seconds > 0:
                        speed = (reading.payout - self.last[1]) / seconds * 60
            self.last = (received_at, reading.payout)
            out.append((time, reading.payout, speed, reading.tension))
        return out
