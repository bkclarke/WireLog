#!/bin/bash

set -e

cd "$(dirname "$0")"

if [ -f .env ]; then
    echo ".env already exists. Leaving it unchanged."
    exit 0
fi

python3 - <<'PY'
from pathlib import Path
import secrets

settings = {
    "DJANGO_SECRET_KEY": secrets.token_urlsafe(50),
    "DJANGO_DEBUG": "False",
    "DJANGO_ALLOWED_HOSTS": "localhost,127.0.0.1",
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

print("Created .env with secure generated credentials.")
PY
