@echo off
rem Klik dua kali untuk menyalakan server CRM dan ngrok. Alamat publik: https://twisting-contort-deniable.ngrok-free.dev
cd /d "%~dp0"

if not exist .venv (
  echo Menyiapkan Python sekali saja...
  python -m venv .venv || goto gagal
)
.venv\Scripts\python -m pip install -q -r requirements.txt || goto gagal

if not exist config.json (
  copy config.contoh.json config.json >nul
  echo config.json dibuat dari contoh. Isi secret asli dulu, simpan, lalu jalankan lagi.
  notepad config.json
  exit /b
)

start "CRM server" .venv\Scripts\python app.py
where ngrok >nul 2>nul && (start "ngrok" ngrok http --domain=twisting-contort-deniable.ngrok-free.dev 5101) || echo ngrok belum terpasang, server jalan di http://127.0.0.1:5101/ui/ saja.
exit /b

:gagal
echo Gagal. Pastikan Python terpasang.
pause
