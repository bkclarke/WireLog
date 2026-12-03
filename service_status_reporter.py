
#!/usr/bin/env python3

import json
import os
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
STATUS_FILE = BASE_DIR / "persistent" / "host_service_status.json"

SERVICES = {
    "mysql": "mysql",
    "nginx": "nginx",
    "gunicorn": "gunicorn",
}

def get_recent_logs(command):
    """Return the latest 50 lines from a service log source."""
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=10,
        )

        output = (result.stdout + result.stderr).strip()

        if result.returncode != 0:
            return output or "Unable to retrieve logs."

        return output or "No recent log entries."

    except (subprocess.SubprocessError, OSError) as error:
        return f"Unable to retrieve logs: {error}"

def collect_status():
    services = {}

    # Check host-level services
    for name, unit in {
        "mysql": "mysql",
        "nginx": "nginx",
    }.items():
        result = subprocess.run(
            ["systemctl", "is-active", unit],
            capture_output=True,
            text=True,
            timeout=5,
        )
        services[name] = result.stdout.strip() == "active"

    # Check Gunicorn running inside the Docker web container
    result = subprocess.run(
        [
            "docker", "inspect",
            "--format={{.State.Running}}",
            "wirelog-web-1",
        ],
        capture_output=True,
        text=True,
        timeout=5,
    )
    services["gunicorn"] = result.stdout.strip().lower() == "true"

    logs = {
        "mysql": get_recent_logs([
            "journalctl", "-u", "mysql.service", "-n", "50", "--no-pager"
        ]),
        "nginx": get_recent_logs([
            "journalctl", "-u", "nginx.service", "-n", "50", "--no-pager"
        ]),
        "gunicorn": get_recent_logs([
            "docker", "logs", "--tail", "50",
            "wirelog-web-1"
        ]),
        "docker_logger": get_recent_logs([
            "docker", "logs", "--tail", "50",
            "wirelog-logger-1"
        ]),
    }

    return {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "services": services,
        "logs": logs,
    }


def write_status():
    data = collect_status()

    fd, temp_name = tempfile.mkstemp(
        prefix="host_service_status_",
        suffix=".tmp",
        dir=BASE_DIR / "persistent",
        text=True,
    )

    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)
        os.replace(temp_name, STATUS_FILE)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


while True:
    try:
        write_status()
    except Exception as error:
        print(f"Could not update host service status: {error}", flush=True)

    time.sleep(5)
