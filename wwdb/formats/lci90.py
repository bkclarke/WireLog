"""The LCI-90 (and LCI-90i) winch monitor's UDP message, one reading per datagram:

    <controller ID>,<YYYY-MM-DD HH:MM:SS>,<payout>,<speed>,<tension>

e.g. `1,2026-12-11 14:00:00,150.0,20.0,1800`. Payout in metres, speed in metres per minute,
tension in pounds: WireLog's own units, so nothing is converted. The controller ID is set
on the LCI-90 and tells which controller sent the message.
"""

from datetime import datetime

from wwdb.formats import MessageFormat, ParseError, Reading

TIME_FORMAT = '%Y-%m-%d %H:%M:%S'


class LCI90(MessageFormat):
    key = 'lci90'
    name = 'LCI-90'
    has_device_id = True
    device_id_help = 'the controller ID, the first field of each message.'

    def parse(self, text):
        fields = text.split(',')
        if len(fields) != 5:
            raise ParseError(f'expected 5 comma-separated fields, got {len(fields)}: {text!r}')
        try:
            controller = int(fields[0])
        except ValueError:
            raise ParseError(f'controller ID is not a whole number: {fields[0]!r}') from None
        try:
            time = datetime.strptime(fields[1].strip(), TIME_FORMAT)
        except ValueError:
            raise ParseError(f'time is not YYYY-MM-DD HH:MM:SS: {fields[1]!r}') from None
        return [Reading(payout=self.number(fields[2], 'payout'), speed=self.number(fields[3], 'speed'),
                        tension=self.number(fields[4], 'tension'), time=time, device_id=str(controller))]

    def encode(self, reading, device_id=None):
        return (f'{device_id},{reading.time:{TIME_FORMAT}},{reading.payout:.1f},'
                f'{reading.speed or 0:.1f},{max(reading.tension, 0):.0f}')

    def same_device(self, received, expected):
        # Numbers: "01" is controller 1
        try:
            return int(received) == int(expected)
        except (TypeError, ValueError):
            return False
