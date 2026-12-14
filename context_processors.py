import json
from datetime import datetime
from pathlib import Path


def cast_context(request):
    from wwdb.models import Cast
    return {'last': Cast.objects.last()}


def service_health_context(request):
    """Check required system services using the host status reporter."""

    base_dir = Path(__file__).resolve().parent
    persistent_dir = base_dir / "persistent"

    inactive_services = []

    host_status_file = persistent_dir / "host_service_status.json"

    try:
        with open(host_status_file, "r", encoding="utf-8") as file:
            host_status = json.load(file)

        # Only these system services should trigger the banner.
        required_services = ["mysql", "gunicorn", "docker_logger"]

        for service in required_services:
            if host_status.get("services", {}).get(service) is not True:
                inactive_services.append(service)

        # Check that the service reporter is updating its status.
        updated_at = host_status.get("updated_at")

        if not updated_at:
            inactive_services.append("host service status reporter")
        else:
            status_time = datetime.fromisoformat(updated_at)

            if status_time.tzinfo is None:
                status_time = status_time.astimezone()

            age = (
                datetime.now().astimezone() - status_time
            ).total_seconds()

            if age < 0 or age > 30:
                inactive_services.append("host service status reporter")

    except (OSError, json.JSONDecodeError, ValueError, TypeError):
        inactive_services.append("host service status file")

    return {
        "service_health_error": bool(inactive_services),
        "inactive_services": inactive_services,
    }
