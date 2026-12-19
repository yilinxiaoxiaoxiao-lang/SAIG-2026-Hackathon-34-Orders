@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist logs mkdir logs
echo [%date% %time%] Starting order_03_fall_detect on http://127.0.0.1:8003/ >> logs\local_run.log
python app.py
