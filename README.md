# UAS IAK - Modul CRM (Kelompok 9)

Server CRM platform streaming musik: pelanggan, paket, langganan, tiket support, kampanye. Terhubung ke Keuangan (invoice), HRM (tugas/karyawan), dan SCM (katalog/ketersediaan). Flask + SQLite.

## Menjalankan
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy config.contoh.json config.json   # lalu isi secret asli
python app.py                          # http://127.0.0.1:5101/v1/health
pytest -q
```

## Struktur
```
app.py              titik masuk
crm/                kode (api, auth, db, klien_keluar, web, fitur_*)
crm/templates/      halaman Jinja
seed/crm.json       data awal demo (30 pelanggan, periode 2026-12)
tests/              pytest
docs/KONTRAK_MITRA.md  ringkasan API kelompok lain
JOBDESK.md          pembagian kerja + jadwal (Kevin, Darryl, Romy, Arif)
```

## Alur kerja Git
1. `git pull` sebelum mulai kerja.
2. Kerjakan hanya file bagianmu (lihat JOBDESK.md).
3. `git add <file>` lalu `git commit -m "pesan singkat"`, lalu `git pull --rebase` dan `git push`.
4. Jangan pernah commit `config.json` atau file `.db`. Secret dibagikan lewat chat pribadi.
