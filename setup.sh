#!/bin/bash

set -e

cd "$(dirname "$0")"

if [ -f .env ]; then
    echo ".env already exists. Leaving it unchanged."
    exit 0
fi

echo "Wirelog initial configuration"
echo

read -r -p "Enter the Ubuntu server's LAN IPv4 address: " SERVER_IP

python3 - "$SERVER_IP" <<'PY'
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

Path(".env").write_text(
    "\n".join(f"{key}='{value}'" for key, value in settings.items()) + "\n"
)

Path(".env").chmod(0o600)

print()
print("Wirelog configuration created successfully.")
print(f"Website address: http://{server_ip}:8001")
PY
