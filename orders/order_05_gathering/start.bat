@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist logs mkdir logs
echo [%date% %time%] Starting order_05_gathering on http://127.0.0.1:8005/ >> logs\local_run.log
python -m uvicorn app:app --host 127.0.0.1 --port 8005
