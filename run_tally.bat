@echo off
REM Tally Auto Fetch Application
REM This batch file starts the Tally application

cd /d "%~dp0"
.venv\Scripts\python.exe tally_fetch_all.py
pause
