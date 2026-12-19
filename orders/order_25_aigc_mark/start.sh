#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
mkdir -p logs
echo "[$(date '+%F %T')] Starting order_25_aigc_mark on http://0.0.0.0:8025/" | tee -a logs/local_run.log
python3 -m uvicorn app:app --host 0.0.0.0 --port 8025 2>&1 | tee -a logs/local_run.log
