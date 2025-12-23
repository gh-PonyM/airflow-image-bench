#!/usr/bin/env bash

set -uo pipefail

image=airflow-testing
docker compose build dev
export AIRFLOW_UID=$(id -u)
docker run -u "${AIRFLOW_UID}:0" --rm -v ./logs:/logs $image bash -c '
f=/logs/container_info
echo "# container environment" > $f
env >> $f
echo "# Listing file in airflow venv" >> $f
ls -lisah /home/airflow/.local >> $f
echo "# uv installation path" >> $f
which uv >> $f
cp /home/airflow/.local/pyvenv.cfg /logs/
'