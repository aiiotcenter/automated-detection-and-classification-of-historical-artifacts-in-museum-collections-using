@echo off
rem Starts the artifact-detection app: builds the page if needed, starts the engine, opens the browser.
cd /d "%~dp0"
if not exist "frontend\dist\index.html" (
  echo Building the page...
  pushd frontend
  call npm run build
  popd
)
echo Starting the detection engine on http://127.0.0.1:8000 ...
start "" http://127.0.0.1:8000
cd server
"..\.venv\Scripts\python.exe" -m uvicorn app:app --host 127.0.0.1 --port 8000
pause
