@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist logs mkdir logs
echo [%date% %time%] Starting order_10_police_board on http://127.0.0.1:8010/ >> logs\local_run.log
python -m uvicorn app:app --host 127.0.0.1 --port 8010
