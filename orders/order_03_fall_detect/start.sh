#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
mkdir -p logs
echo "[$(date '+%F %T')] Starting order_03_fall_detect on http://0.0.0.0:8003/" | tee -a logs/local_run.log
python3 app.py 2>&1 | tee -a logs/local_run.log
