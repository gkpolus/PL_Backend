#!/usr/bin/env /bin/sh

# Применяем миграции
python manage.py migrate
uvicorn settings.asgi:application --host 0.0.0.0 --port 8080