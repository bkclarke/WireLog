#!/usr/bin/env python3
"""
Report the health of the WireLog Docker containers for the web interface.

Run this on the Docker host (not inside a container), from the repository
directory, with a user that can run `docker`:

    python3 service_status_reporter.py

Every few seconds it checks the MySQL, web and logger containers of the
Compose project and writes persistent/host_service_status.json, which the
Service Status page and the site-wide warning banner read. Only the Python
standard library and the docker CLI are required.

Settings (environment variables):
    WIRELOG_COMPOSE_PROJECT   Compose project name (default: wirelog)
    WIRELOG_STATUS_INTERVAL   Seconds between checks (default: 5)
"""

import json
import os
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
STATUS_FILE = BASE_DIR / "persistent" / "host_service_status.json"

# From .env through the systemd unit (see .env.dist); blank means the default
COMPOSE_PROJECT = os.getenv("WIRELOG_COMPOSE_PROJECT", "").strip() or "wirelog"
INTERVAL_SECONDS = float(os.getenv("WIRELOG_STATUS_INTERVAL", "").strip() or "5")
LOG_LINES = 50

# Status keys (read by the web app) mapped to Compose service names.
SERVICES = {
    "mysql": "mysql",
    "web": "web",
    "logger": "logger",
}


def run_docker(args, timeout=10):
    """Run a docker CLI command and return (returncode, combined output)."""
    try:
        result = subprocess.run(
            ["docker", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        return 127, "The docker command was not found on this host."
    except (subprocess.SubprocessError, OSError) as error:
        return 1, f"docker {args[0]} failed: {error}"

    return result.returncode, (result.stdout + result.stderr).strip()


def find_container(service):
    """Return the container name for a Compose service, or None."""
    code, output = run_docker([
        "ps", "--all",
        "--filter", f"label=com.docker.compose.project={COMPOSE_PROJECT}",
        "--filter", f"label=com.docker.compose.service={service}",
        "--format", "{{.Names}}",
    ])

    if code != 0 or not output:
        return None

    return output.splitlines()[0]


def container_status(service):
    """Return (is_running, recent_logs) for a Compose service."""
    container = find_container(service)

    if container is None:
        return False, (
            f"No container found for service '{service}' in Compose "
            f"project '{COMPOSE_PROJECT}'."
        )

    code, state = run_docker([
        "inspect", "--format", "{{.State.Status}}", container,
    ])
    running = code == 0 and state == "running"

    code, logs = run_docker([
        "logs", "--tail", str(LOG_LINES), container,
    ])

    header = f"Container {container}: {state or 'unknown'}"
    return running, f"{header}\n\n{logs or 'No recent log entries.'}"


def collect_status():
    services = {}
    logs = {}

    for key, service in SERVICES.items():
        services[key], logs[key] = container_status(service)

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
        dir=STATUS_FILE.parent,
        text=True,
    )

    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)
        # Readable by the web container, which may run as a different user.
        os.chmod(temp_name, 0o644)
        os.replace(temp_name, STATUS_FILE)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def main():
    print(
        f"Reporting status of Compose project '{COMPOSE_PROJECT}' "
        f"to {STATUS_FILE} every {INTERVAL_SECONDS:g}s",
        flush=True,
    )

    while True:
        try:
            write_status()
        except Exception as error:
            print(f"Could not update service status: {error}", flush=True)

        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
