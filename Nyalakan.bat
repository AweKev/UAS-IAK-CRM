@echo off
rem Klik dua kali untuk menyalakan server CRM + ngrok (python run.py).
cd /d "%~dp0"

if not exist .venv (
  echo Menyiapkan Python sekali saja...
  python -m venv .venv || goto gagal
)
.venv\Scripts\python -m pip install -q -r requirements.txt || goto gagal

if not exist config.json (
  copy config.contoh.json config.json >nul
  .venv\Scripts\python skrip\setup.py atur
)

.venv\Scripts\python skrip\setup.py ringkas
.venv\Scripts\python run.py
pause
exit /b

:gagal
echo Gagal. Pastikan Python terpasang.
pause
