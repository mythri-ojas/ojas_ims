#!/usr/bin/env bash

set -o errexit

# Install production dependencies
pip install -r requirements.txt

# Ensure production settings during build steps
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.production}"

# Schema changes are applied only by the controlled migration procedure.
# Do not migrate the attached database on every build or restart.

# Collect static files for WhiteNoise
python manage.py collectstatic --noinput
