#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
mkdir -p logs
echo "[$(date '+%F %T')] Starting order_26_event_3d on http://0.0.0.0:8026/" | tee -a logs/local_run.log
python3 -m uvicorn app:app --host 0.0.0.0 --port 8026 2>&1 | tee -a logs/local_run.log
