# UAS IAK - Modul CRM (Kelompok 9)

Ini modul CRM untuk simulasi platform streaming musik (ala Spotify), tugas UAS Integrasi Aplikasi Korporasi di UNAIR. CRM ngurus pelanggan, paket, langganan, tiket support, dan kampanye. Datanya cuma ditukar ke tiga sistem lain lewat REST/JSON: Keuangan (invoice), HRM (tugas dan karyawan), SCM (katalog dan cek lagu). Pakai Flask + SQLite.

![Posisi CRM](docs/gambar/gambar1_posisi_crm.png)

## Sudah sampai mana
Sudah ada:
- Kerangka server Flask dengan `GET /v1/health`
- Data demo (30 pelanggan, periode 2026-12) di `seed/crm.json`
- Kontrak API dengan kelompok lain (`docs/KONTRAK_MITRA.md`)
- Klien keluar dan layanan integrasi (`crm/klien_keluar.py`, `crm/layanan/`), plus mock SCM di `mock/` (bagian Darryl)
- Desain ERD (`docs/gambar/gambar2_erd_crm.png`)
- Desain tampilan web dari Romy (`docs/ui-romy/`), masih mockup statis

Belum ada:
- Endpoint API CRM sendiri (`/oauth/token`, langganan, pelanggan, demo reset)
- Tampilan web yang nyambung ke server (nanti jadi template Flask)
- Fitur A (segmentasi) dan fitur B (SLA tiket)

## Cara jalanin
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy config.contoh.json config.json   # isi secret asli, file ini tidak ikut di-push
python app.py                          # http://127.0.0.1:5101/v1/health
pytest -q
```
Mau lihat desain web aja: `python docs/ui-romy/serve.py`, buka http://localhost:5000.

## Isi folder
```
app.py                   server
crm/                     kode CRM
crm/templates/           halaman Jinja (nanti dari docs/ui-romy)
mock/                    mock SCM buat tes
seed/crm.json            data demo
tests/                   pytest
docs/KONTRAK_MITRA.md    API kelompok lain
docs/ANALISIS-PROGRES.md catatan analisis tugas (8 Des, ada yang sudah berubah, misal riwayat putar sekarang di SCM)
docs/gambar/             gambar posisi CRM dan ERD
docs/ui-romy/            desain web Romy
JOBDESK.md               pembagian kerja
```

## Keputusan yang sudah diambil
- CRM tidak simpan riwayat putar, itu dicatat SCM.
- Invoice ke Keuangan pakai `ref` unik (`SUB-xxxx-periode`) biar tidak dobel.
- Tiket dibuat di CRM, yang menangani karyawan HRM lewat `POST /v1/tugas`. Eskalasi cuma sekali per tiket.
- Kalau sistem lain mati, data CRM tetap tersimpan dan panggilannya masuk antrean Kirim ulang.

## Kerja bareng
Pembagian tugas ada di `JOBDESK.md`, tiap orang cuma ubah file bagiannya.
1. `git pull` dulu sebelum mulai.
2. `git add`, `git commit`, `git pull --rebase`, `git push`.
3. Jangan commit `config.json` atau file `.db`. Secret kirim lewat chat pribadi.
