import os
import sys
import socket
import mysql.connector
from datetime import datetime
from dotenv import load_dotenv
import time
import json
import tempfile

# ============================================================
# DJANGO SETUP
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

STATUS_FILE = os.path.join(BASE_DIR, "persistent", "logging_status.json")

load_dotenv(os.path.join(BASE_DIR, ".env"))

sys.path.insert(0, BASE_DIR)

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "wwdb_proj.settings"
)

import django
django.setup()

from wwdb.models import UDPStream, Winch
from wwdb import formats
from wwdb.grafana_live import GrafanaLiveWriter
from wwdb.auto_casts import AutoCasts


# ============================================================
# MYSQL CONFIGURATION
# ============================================================

# The same settings as the web app's (wwdb_proj/settings.py, from .env)
from django.conf import settings

MYSQL_CONFIG = dict(settings.WINCH_DATA_DB)
if not MYSQL_CONFIG["password"]:
    sys.exit("MYSQL_PASSWORD is not set: see .env.dist.")

# ============================================================
# UDP STREAM CONFIGURATION
# ============================================================

import time

CONFIG_RELOAD_INTERVAL = settings.WIRELOG_LOGGER_RELOAD_SECONDS

def load_udp_streams():
    """Load the currently enabled UDP streams from Django."""
    return list(
        UDPStream.objects.filter(
            enabled=True
        ).select_related("winch")
    )

def load_winch_logging_settings():
    """Load logging configuration for all winches."""
    settings = {}

    for winch in Winch.objects.all():
        settings[winch.id] = {
            "name": winch.name or f"winch_{winch.id}",
            "tension_threshold": winch.logging_tension_threshold,
            "speed_threshold": winch.logging_speed_threshold,
            "inactive_mode": winch.logging_inactive_mode,
            "interval_minutes": winch.logging_interval_minutes,
            "binning_enabled": winch.logging_binning_enabled,
            "bin_seconds": winch.logging_bin_seconds,
        }

    return settings

def get_winch_logging_state(winch_id):
    """Return the shared processing state for a winch."""
    if winch_id not in winch_logging_state:
        winch_logging_state[winch_id] = {
            "last_activity_tension": None,
            "last_activity_speed": None,
            "last_activity_time": None,
            "last_periodic_log": None,
            "bin_start": None,
            "bin_best_record": None,
            "bin_periodic": False,
            "bin_pending_records": [],
        }

    return winch_logging_state[winch_id]

def check_winch_activity(winch_id, tension, speed, now):
    """
    Determine whether a winch has become active.

    Compare against the last activity reference, not the
    immediately preceding UDP message.
    """
    settings = winch_logging_settings.get(winch_id, {})
    state = get_winch_logging_state(winch_id)

    tension_threshold = settings.get("tension_threshold", 0)
    speed_threshold = settings.get("speed_threshold", 0)

    last_tension = state["last_activity_tension"]
    last_speed = state["last_activity_speed"]

    # No reference exists yet: establish the initial baseline.
    if last_tension is None or last_speed is None:
        active = True

    # Both thresholds are zero: activity detection is disabled.
    elif tension_threshold == 0 and speed_threshold == 0:
        active = True

    else:
        tension_changed = (
            tension_threshold > 0
            and abs(tension - last_tension) >= tension_threshold
        )

        speed_changed = (
            speed_threshold > 0
            and abs(speed - last_speed) >= speed_threshold
        )

        active = tension_changed or speed_changed

    if active:
        state["last_activity_tension"] = tension
        state["last_activity_speed"] = speed
        state["last_activity_time"] = now

    return active

def should_log_inactive(winch_id, now):
    """Determine whether an inactive measurement should be logged."""
    settings = winch_logging_settings.get(winch_id, {})
    state = get_winch_logging_state(winch_id)

    if settings.get("inactive_mode", "ignore") == "ignore":
        return False

    interval_seconds = settings.get("interval_minutes", 5) * 60
    last_log = state["last_periodic_log"]

    # Do not log immediately if no previous successful write exists.
    if last_log is None:
        return False

    return now - last_log >= interval_seconds

def add_record_to_bin(winch_id, record, now, periodic=False):
    """
    Add a measurement to the winch's current bin.
    Completed bins are retained until successfully written.
    """
    settings = winch_logging_settings.get(winch_id, {})
    state = get_winch_logging_state(winch_id)

    bin_seconds = max(1, settings.get("bin_seconds", 1))

    if state["bin_start"] is None:
        state["bin_start"] = now
        state["bin_best_record"] = record
        state["bin_periodic"] = periodic
        return

    if now - state["bin_start"] >= bin_seconds:
        state["bin_pending_records"].append(
            (
                state["bin_best_record"],
                state["bin_periodic"],
            )
        )

        state["bin_start"] = now
        state["bin_best_record"] = record
        state["bin_periodic"] = periodic
        return

    if record[4] > state["bin_best_record"][4]:
        state["bin_best_record"] = record
        state["bin_periodic"] = periodic

def stream_key(stream):
    """Identify a stream by its configured address and port."""
    return (stream.listen_address, stream.port)


def create_udp_socket(stream):
    """Create and bind a nonblocking UDP socket."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((stream.listen_address, stream.port))
        sock.setblocking(False)
        return sock
    except OSError:
        sock.close()
        raise


def sync_udp_sockets():
    """
    Reconcile running sockets with the enabled Django configuration.
    Keep unchanged sockets open and retain old sockets if replacements fail.
    """
    global sockets
    global winch_logging_settings

    # Refresh per-winch logging settings.
    winch_logging_settings = load_winch_logging_settings()
    auto_casts.load()

    configured_streams = load_udp_streams()
    desired = {
        stream_key(stream): stream
        for stream in configured_streams
    }

    existing = {
        (item["listen_address"], item["port"]): item
        for item in sockets
    }

    # Open sockets for new configurations before closing old ones.
    # This avoids losing an existing listener if a new bind fails.
    for key, stream in desired.items():
        current = existing.get(key)

        if current and current["winch_id"] == stream.winch_id:
            # Its format or device ID may have been edited; no new socket needed.
            if (current["message_format"], current["device_id"]) != (stream.message_format, stream.device_id):
                current.update(stream_decoding(stream))
            continue

        try:
            sock = create_udp_socket(stream)
        except OSError as error:
            print(
                f"Could not listen on {stream.listen_address}:"
                f"{stream.port}: {error}"
            )
            continue

        sockets.append({
            "socket": sock,
            "winch_id": stream.winch_id,
            # What the monitor sends, and which device it is (wwdb/formats)
            **stream_decoding(stream),
            "listen_address": stream.listen_address,
            "port": stream.port,
 	    "last_received": None,
       	    "last_written": None,
            "last_error": None,
            # The latest reading parsed, before the idle filter: the live dashboard's feed.
            "latest": None,
        })

        print(
            f"Now listening for winch {stream.winch_id} "
            f"on {stream.listen_address}:{stream.port}"
        )

    # Remove obsolete sockets, but retain them if a replacement
    # for the same address and port could not be opened.
    desired_keys = set(desired)

    for item in list(sockets):
        key = (item["listen_address"], item["port"])
        configured = desired.get(key)

        if configured is None:
            item["socket"].close()
            sockets.remove(item)
            print(f"Stopped listening on {key[0]}:{key[1]}")

        elif configured.winch_id != item["winch_id"]:
            # A replacement for this key was successfully opened
            # if another socket for this key now has the new winch ID.
            replacement_exists = any(
                other is not item
                and (other["listen_address"], other["port"]) == key
                and other["winch_id"] == configured.winch_id
                for other in sockets
            )

            if replacement_exists:
                item["socket"].close()
                sockets.remove(item)
                print(f"Stopped old listener on {key[0]}:{key[1]}")

    if not configured_streams:
        print("No enabled UDP streams configured.")

def stream_decoding(stream):
    """A stream's format, device ID and decoder, for its socket's entry."""
    return {
        "message_format": stream.message_format,
        "device_id": stream.device_id,
        "decoder": formats.StreamDecoder(stream.format, stream.device_id),
        "parse_error": None,
    }


def write_status_file():
    """Write current logger and per-stream status as JSON."""
    status = {
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "streams": [
            {
                "winch_id": stream["winch_id"],
                "listen_address": stream["listen_address"],
                "port": stream["port"],
                "listening": not stream["socket"]._closed,
                "last_received": stream["last_received"],
                "last_written": stream["last_written"],
                "last_error": stream["last_error"],
                "latest": stream.get("latest"),
            }
            for stream in sockets
        ],
        "grafana_live": grafana_live.get_stats() if grafana_live else None,
    }

    temp_file = STATUS_FILE + ".tmp"

    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(status, file, indent=2)

    os.replace(temp_file, STATUS_FILE)

# ============================================================
# DATABASE
# ============================================================

db = None
cursor = None
# Whether winch_data has received_at (ensure_received_at_column).
has_received_at = False


def connect_to_mysql():
    global db
    global cursor

    while True:

        try:

            db = mysql.connector.connect(
                **MYSQL_CONFIG
            )

            cursor = db.cursor()

            print("Connected to MySQL")

            ensure_received_at_column()

            return

        except mysql.connector.Error as error:

            print(
                f"MySQL connection failed: {error}"
            )

            print(
                "Retrying in 5 seconds..."
            )

            import time
            time.sleep(5)


def ensure_received_at_column():
    """Add winch_data.received_at (when the logger received each reading,
    on the server's clock) to a database made before it existed. Adding the
    column is instant; the index is built online. Without it (no ALTER
    rights, say) readings are stored without their receive time."""
    global has_received_at
    try:
        cursor.execute(
            "SELECT COUNT(*) FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'winch_data' "
            "AND COLUMN_NAME = 'received_at'"
        )
        if cursor.fetchone()[0]:
            has_received_at = True
            return
        print("Adding winch_data.received_at...")
        cursor.execute(
            "ALTER TABLE winch_data "
            "ADD COLUMN received_at DATETIME(3) NULL AFTER date_time, "
            "ADD KEY idx_winch_received (winch_id, received_at)"
        )
        db.commit()
        has_received_at = True
        print("Added winch_data.received_at")
    except mysql.connector.Error as error:
        print(f"Could not add winch_data.received_at: {error}")


connect_to_mysql()

def write_record_to_mysql(record):
    """Write one measurement to MySQL and report success or failure."""
    global db, cursor

    if has_received_at:
        sql = """
            INSERT INTO winch_data
            (winch_id, date_time, payout, speed, tension, received_at)
            VALUES (%s, %s, %s, %s, %s, %s)
        """
    else:
        sql = """
            INSERT INTO winch_data
            (winch_id, date_time, payout, speed, tension)
            VALUES (%s, %s, %s, %s, %s)
        """
        record = record[:5]

    for attempt in range(2):
        try:
            cursor.execute(sql, record)
            db.commit()
            return True

        except mysql.connector.Error as error:
            print(f"MySQL write error: {error}")

            try:
                db.close()
            except Exception:
                pass

            db = None
            cursor = None

            print("Attempting to reconnect...")
            connect_to_mysql()

    print("Could not write measurement to MySQL.")
    return False

def flush_expired_bins(now):
    """Write completed bins and flush expired current bins."""

    for winch_id, state in list(winch_logging_state.items()):
        settings = winch_logging_settings.get(winch_id, {})
        bin_seconds = max(1, settings.get("bin_seconds", 1))

        expired = (
            state["bin_start"] is not None
            and now - state["bin_start"] >= bin_seconds
        )

        binning_disabled = not settings.get("binning_enabled", False)

        # Move the current bin into the pending queue when it expires
        # or when binning has been disabled.
        if (expired or binning_disabled) and state["bin_best_record"] is not None:
            state["bin_pending_records"].append(
                (
                    state["bin_best_record"],
                    state["bin_periodic"],
                )
            )

            state["bin_start"] = None
            state["bin_best_record"] = None
            state["bin_periodic"] = False

        # Process pending records in the order they were completed.
        while state["bin_pending_records"]:
            record, periodic = state["bin_pending_records"][0]

            if not write_record_to_mysql(record):
                for stream in sockets:
                    if stream["winch_id"] == winch_id:
                        stream["last_error"] = "MySQL write failed"

                # Keep this record and the remaining queue for retry.
                break

            # Remove only after a successful database write.
            state["bin_pending_records"].pop(0)

            timestamp = datetime.now().isoformat(timespec="seconds")

            for stream in sockets:
                if stream["winch_id"] == winch_id:
                    stream["last_written"] = timestamp
                    stream["last_error"] = None
      
            # Reset the inactive logging interval after every successful write.
            state["last_periodic_log"] = now

# ============================================================
# GRAFANA LIVE
# ============================================================

# Sends every parsed reading to Grafana Live when GRAFANA_LIVE_URL is set.
grafana_live = GrafanaLiveWriter.from_environment()

if grafana_live:
    print(f"Sending readings to Grafana Live at {grafana_live.push_url}")

# ============================================================
# UDP SOCKETS
# ============================================================

sockets = []

# Shared processing state for each winch.
winch_logging_state = {}

# Current logging settings for each winch.
winch_logging_settings = {}

# Casts started and ended from the payout, as Winch Wench (wwdb/auto_casts.py).
auto_casts = AutoCasts()

# Load the initial configuration and open its sockets.
sync_udp_sockets()

# ============================================================
# LISTEN LOOP
# ============================================================

print("UDP logger running...")

last_config_reload = time.monotonic()
last_status_write = 0

while True:
    now = time.monotonic()

    if now - last_config_reload >= CONFIG_RELOAD_INTERVAL:
        try:
            sync_udp_sockets()
        except Exception as error:
            print(f"Configuration reload failed: {error}")

        last_config_reload = now

    for stream in sockets:

        sock = stream["socket"]

        try:
            data, address = sock.recvfrom(4096)
            stream["last_received"] = datetime.now().isoformat(timespec="seconds")

        except BlockingIOError:

            continue



        try:
            # When the logger got it, on the server's clock: stored beside
            # the display's time, whose clock may be off (see clock_offset).
            received_at = datetime.now()
            try:
                readings = stream["decoder"].decode(data, received_at)
            except formats.ParseError as error:
                # Kept until a good message arrives, for Logging status and the winch page
                stream["last_error"] = stream["parse_error"] = str(error)
                print(f"Invalid message on port {stream['port']} from {address}: {error}")
                continue
            if stream["parse_error"] and stream["last_error"] == stream["parse_error"]:
                stream["last_error"] = None
            stream["parse_error"] = None

            # From here on, the winch is identified by its database id,
            # which is what readings are stored and looked up under.
            winch_id = stream["winch_id"]

            # Most formats send one reading per message; some several.
            for date_time, payout, speed, tension in readings:
                # The live dashboard shows every reading, idle or not.
                stream["latest"] = {
                    "time": date_time.isoformat(timespec="seconds"),
                    "received_at": received_at.isoformat(timespec="milliseconds"),
                    "payout": payout,
                    "speed": speed,
                    "tension": tension,
                }

                # Grafana Live gets every reading, idle or not, before the
                # idle filter and binning decide what is stored in MySQL.
                if grafana_live:
                    grafana_live.write_reading(
                        winch_id,
                        winch_logging_settings.get(winch_id, {}).get(
                            "name", f"winch_{winch_id}"),
                        payout,
                        speed,
                        tension,
                    )

                # Automatic casts see every reading too, on the server's clock
                # like the cast's start and end.
                auto_casts.reading(winch_id, received_at, payout)

                # Determine whether this measurement represents activity.
                active = check_winch_activity(
                    winch_id, tension, speed, now
                )

                periodic = False

                if not active:
                    if not should_log_inactive(winch_id, now):
                        continue

                    periodic = True

                # Tension stays at index 4: binning keeps each bin's highest.
                record = (
                    winch_id,
                    date_time,
                    payout,
                    speed,
                    tension,
                    received_at,
                )

                settings = winch_logging_settings.get(winch_id, {})

                # Send eligible measurements to the binning system.
                if settings.get("binning_enabled", False):
                    add_record_to_bin(
                        winch_id,
                        record,
                        now,
                        periodic=periodic
                    )

                    print(
                        f"Queued winch {winch_id}: "
                        f"payout={payout}, speed={speed}, tension={tension}"
                    )

                else:
                    # Write immediately when binning is disabled.
                    if write_record_to_mysql(record):
                        stream["last_written"] = datetime.now().isoformat(
                            timespec="seconds"
                        )
                        stream["last_error"] = None

                        # Reset the inactive logging interval after every successful write.
                        get_winch_logging_state(winch_id)["last_periodic_log"] = now

                        print(
                            f"Logged winch {winch_id}: "
                            f"payout={payout}, speed={speed}, tension={tension}"
                        )
                    else:
                        stream["last_error"] = "MySQL write failed"

        except (ValueError, UnicodeDecodeError) as error:
            print(
                f"Invalid UDP data from {address}: {error}"
            )

    # Flush completed data bins, even when no UDP packets arrive.
    try:
        flush_expired_bins(now)
    except Exception as error:
        print(f"Error flushing data bins: {error}")

    if now - last_status_write >= 1:
        try:
            write_status_file()
        except OSError as error:
            print(f"Could not write logger status file: {error}")

        last_status_write = now

    time.sleep(0.01)
