@echo off
title EyeNova AI
cd /d "%~dp0"
set "URL=http://localhost:8501"
set "HEALTH=http://127.0.0.1:8501/_stcore/health"
set "PY=.venv\Scripts\python.exe"

rem Already running? Just open it.
powershell -NoProfile -Command "try { if ((Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 '%HEALTH%').Content -eq 'ok') { exit 0 } } catch {}; exit 1"
if not errorlevel 1 (
  start "" "%URL%"
  exit /b 0
)

rem First run on a new computer: build the environment.
if not exist "%PY%" (
  echo First-time setup. This can take several minutes and needs internet...
  py -3.12 -m venv .venv || python -m venv .venv
  if not exist "%PY%" goto failed
)
"%PY%" -c "import streamlit, cv2, sklearn, reportlab, cryptography" 2>nul
if errorlevel 1 (
  echo Installing the libraries EyeNova needs...
  "%PY%" -m pip install --disable-pip-version-check -r requirements.txt || goto failed
)

echo.
echo   EyeNova AI is starting. Your browser will open by itself.
echo   Keep this window open while you use the app. Close it to stop.
echo.
start "" /min powershell -NoProfile -WindowStyle Hidden -Command "for ($i=0; $i -lt 90; $i++) { try { if ((Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 '%HEALTH%').Content -eq 'ok') { Start-Process '%URL%'; break } } catch {}; Start-Sleep 1 }"
"%PY%" -m streamlit run app.py --server.address localhost --server.port 8501
if not errorlevel 1 exit /b 0

:failed
echo.
echo   EyeNova AI could not start, or it stopped with an error. See the message above.
pause
exit /b 1
