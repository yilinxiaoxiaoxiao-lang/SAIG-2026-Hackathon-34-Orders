#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
mkdir -p logs
echo "[$(date '+%F %T')] Starting order_31_ai_diag on http://0.0.0.0:8031/" | tee -a logs/local_run.log
python3 -m uvicorn app:app --host 0.0.0.0 --port 8031 2>&1 | tee -a logs/local_run.log
