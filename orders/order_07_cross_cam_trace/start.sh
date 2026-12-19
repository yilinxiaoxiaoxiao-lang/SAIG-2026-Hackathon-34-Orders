#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
mkdir -p logs
echo "[$(date '+%F %T')] Starting order_07_cross_cam_trace on http://0.0.0.0:8007/" | tee -a logs/local_run.log
python3 -m uvicorn app:app --host 0.0.0.0 --port 8007 2>&1 | tee -a logs/local_run.log
