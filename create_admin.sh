#!/bin/bash

set -e

cd "$(dirname "$0")"

echo "Checking for an existing administrator..."

if docker compose exec -T web python manage.py shell -c \
"from django.contrib.auth import get_user_model; print('SUPERUSER_EXISTS' if get_user_model().objects.filter(is_superuser=True).exists() else 'NO_SUPERUSER')" \
| grep -q "SUPERUSER_EXISTS"; then

    echo "An administrator account already exists."
    exit 0
fi

echo "Creating the first Wirelog administrator..."
docker compose exec web python manage.py createsuperuser
