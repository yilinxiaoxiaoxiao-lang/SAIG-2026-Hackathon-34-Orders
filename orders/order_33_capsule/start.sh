#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
mkdir -p logs
echo "[$(date '+%F %T')] Starting order_33_capsule on http://0.0.0.0:8033/" | tee -a logs/local_run.log
python3 -m uvicorn app:app --host 0.0.0.0 --port 8033 2>&1 | tee -a logs/local_run.log
