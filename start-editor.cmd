@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing. See docs\browser-editor.md for setup.
  pause
  exit /b 1
)
if not exist "web\dist\index.html" (
  echo Frontend build missing. Run pnpm install and pnpm build in web first.
  pause
  exit /b 1
)
echo Open http://127.0.0.1:8765 in your browser. Press Ctrl+C to stop.
".venv\Scripts\python.exe" -m satval_web %*
pause
