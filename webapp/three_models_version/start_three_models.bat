@echo off
rem Earlier version of the site: three models, History and Scores. Opens on port 8010.
cd /d "%~dp0server"
set "PROJECT_ROOT=%~dp0..\.."
start "" http://127.0.0.1:8010
"..\..\.venv\Scripts\python.exe" -m uvicorn app:app --host 127.0.0.1 --port 8010
pause
