#!/usr/bin/env bash
set -o errexit

pip install -r requirements.txt
PLAYWRIGHT_BROWSERS_PATH="$PWD/.playwright-browsers" playwright install chromium --only-shell
python manage.py collectstatic --noinput
python manage.py migrate --noinput
