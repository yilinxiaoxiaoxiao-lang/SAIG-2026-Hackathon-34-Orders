@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist logs mkdir logs
echo [%date% %time%] Starting order_04_fight_detect on http://127.0.0.1:8004/ >> logs\local_run.log
python -m uvicorn app:app --host 127.0.0.1 --port 8004
