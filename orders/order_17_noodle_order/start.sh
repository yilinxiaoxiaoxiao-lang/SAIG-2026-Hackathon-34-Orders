#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
mkdir -p logs
echo "[$(date '+%F %T')] Starting order_17_noodle_order on http://0.0.0.0:8017/" | tee -a logs/local_run.log
python3 -m uvicorn app:app --host 0.0.0.0 --port 8017 2>&1 | tee -a logs/local_run.log
