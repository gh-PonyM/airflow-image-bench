#!/usr/bin/env bash

# script to run in in container and capture its output
set -uo pipefail

lsd() {
  ls -la $1 | awk '{print $1, $3, $4, $9}'
}

echo "# container environment"
env  | sed "/^HOSTNAME=/d"
echo "# Listing file in airflow venv"
lsd /home/airflow/.local
echo "# uv installation path"
which uv
echo "# ------------------------------------- START pyvenv.cfg"
cat /home/airflow/.local/pyvenv.cfg
echo "# ------------------------------------- END pyvenv.cfg"
echo "# show owner of uv cache dir"
lsd $UV_CACHE_DIR
echo "# List files in /app"
lsd /app
echo "# uv --active pip freeze"
uv pip freeze
