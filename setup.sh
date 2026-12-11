#!/bin/bash

set -e

cd "$(dirname "$0")"

CREATE_ENV=true

if [ -f .env ]; then
    echo ".env already exists. Leaving it unchanged."
    CREATE_ENV=false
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

if [ "$CREATE_ENV" = true ]; then

    echo "Wirelog initial configuration"
    echo

    read -r -p "Enter the Ubuntu server's LAN IPv4 address: " SERVER_IP

    umask 077
    TEMP_ENV=$(mktemp .env.tmp.XXXXXX)
    trap 'rm -f "$TEMP_ENV"' EXIT

    docker run --rm -i python:3.14-slim python - "$SERVER_IP" > "$TEMP_ENV" <<'PY'

from pathlib import Path
import secrets
import ipaddress
import sys

server_ip = str(ipaddress.IPv4Address(sys.argv[1]))

settings = {
    "DJANGO_SECRET_KEY": secrets.token_urlsafe(50),
    "DJANGO_DEBUG": "False",
    "DJANGO_ALLOWED_HOSTS": f"localhost,127.0.0.1,{server_ip}",
    "DJANGO_CSRF_TRUSTED_ORIGINS": (
        f"http://localhost:8001,"
        f"http://127.0.0.1:8001,"
        f"http://{server_ip}:8001"
    ),

    "MYSQL_HOST": "127.0.0.1",
    "MYSQL_PORT": "3307",
    "MYSQL_USER": "winch_logger",
    "MYSQL_DATABASE": "winch_data",
    "MYSQL_PASSWORD": secrets.token_urlsafe(32),
    "MYSQL_ROOT_PASSWORD": secrets.token_urlsafe(32),
}

for key, value in settings.items():
    print(f"{key}='{value}'")

PY

    mv "$TEMP_ENV" .env
    chmod 600 .env
    trap - EXIT

    echo
    echo "Wirelog configuration created successfully."
    echo "Website address: http://$SERVER_IP:8001"

fi

echo
echo "Installing Wirelog service status reporter..."

INSTALL_DIR="$(pwd)"
INSTALL_USER="$(id -un)"

sudo tee /etc/systemd/system/wirelog-status-reporter.service > /dev/null <<EOF
[Unit]
Description=Wirelog Service Status Reporter
After=docker.service
Requires=docker.service

[Service]
Type=simple
User=$INSTALL_USER
WorkingDirectory=$INSTALL_DIR
ExecStart=/usr/bin/python3 $INSTALL_DIR/service_status_reporter.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now wirelog-status-reporter.service

echo "Wirelog service status reporter installed and enabled."
