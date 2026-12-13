#!/bin/bash

set -e

cd "$(dirname "$0")"

if [ -f .env ]; then
    echo ".env already exists. Leaving it unchanged."
    exit 0
fi

# Check Docker is installed
if ! command -v docker >/dev/null 2>&1; then
    echo "ERROR: Docker is not installed."
    echo "Please install Docker Engine before continuing."
    exit 1
fi

# Check Docker Compose is available
if ! docker compose version >/dev/null 2>&1; then
    echo "ERROR: Docker Compose is not available."
    echo "Please install the Docker Compose plugin."
    exit 1
fi

# Check access to the Docker daemon
if ! docker info >/dev/null 2>&1; then
    echo "ERROR: Cannot access the Docker daemon."
    echo "Make sure Docker is running and your user has permission to use it."
    exit 1
fi

echo "Wirelog initial configuration"
echo

read -r -p "Enter the Ubuntu server's LAN IPv4 address: " SERVER_IP

umask 077
TEMP_ENV=$(mktemp .env.tmp.XXXXXX)
trap 'rm -f "$TEMP_ENV"' EXIT

# .env is .env.dist with the secrets and this server's address filled in, so it lists
# every setting, with its explanation.
docker run --rm -i -v "$PWD/.env.dist:/wirelog/.env.dist:ro" python:3.14-slim \
    python - "$SERVER_IP" > "$TEMP_ENV" <<'PY'

import ipaddress
import secrets
import sys

server_ip = str(ipaddress.IPv4Address(sys.argv[1]))
lines = open("/wirelog/.env.dist").read().splitlines()
values = dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))
port = values.get("WIRELOG_WEB_PORT") or "8001"

settings = {
    "DJANGO_SECRET_KEY": secrets.token_urlsafe(50),
    "DJANGO_ALLOWED_HOSTS": f"localhost,127.0.0.1,{server_ip}",
    "DJANGO_CSRF_TRUSTED_ORIGINS": (
        f"http://localhost:{port},http://127.0.0.1:{port},http://{server_ip}:{port}"
    ),
    "MYSQL_PASSWORD": secrets.token_urlsafe(32),
    "MYSQL_ROOT_PASSWORD": secrets.token_urlsafe(32),
}

for line in lines:
    key = line.split("=", 1)[0]
    if not line.startswith("#") and "=" in line and key in settings:
        line = f"{key}='{settings.pop(key)}'"
    print(line)
if settings:
    sys.exit(f"Missing from .env.dist: {', '.join(settings)}")

PY

mv "$TEMP_ENV" .env
chmod 600 .env
trap - EXIT

echo
echo "Wirelog configuration created successfully."
echo "Website address: http://$SERVER_IP:$(grep -E '^WIRELOG_WEB_PORT=' .env | cut -d= -f2 | tr -d "'" | sed 's/^$/8001/')"
echo "Every other setting is in .env, explained there: see .env.dist for the defaults."
