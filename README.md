# UAS IAK - Modul CRM (Kelompok 9)

Ini modul CRM untuk simulasi platform streaming musik (ala Spotify), tugas UAS Integrasi Aplikasi Korporasi di UNAIR. CRM ngurus pelanggan, paket, langganan, tiket support, dan kampanye. Datanya cuma ditukar ke tiga sistem lain lewat REST/JSON: Keuangan (invoice), HRM (tugas dan karyawan), SCM (katalog dan cek lagu). Pakai Flask + SQLite.

![Posisi CRM](docs/gambar/gambar1_posisi_crm.png)

## Sudah sampai mana
Sudah ada:
- Server Flask: token 15 menit, `PUT /v1/langganan/{id}/status` (dari Keuangan), `GET /v1/pelanggan/{id}`, `POST /v1/demo/reset`, `GET /v1/health`, dan log panggilan masuk
- Database SQLite yang terisi otomatis dari `seed/crm.json` (27 pelanggan aktif, periode 2026-12)
- Klien keluar ke Keuangan, HRM, SCM, antrean Kirim ulang, dan mock SCM (bagian Darryl)
- Fitur A segmentasi pelanggan dan sasaran kampanye, fitur B tanda SLA tiket
- Tampilan web `/ui/` (Ringkasan, Pelanggan, Katalog, Tutup bulan, Tiket, Segmentasi, Log API), bergaya desain Romy
- Kontrak API kelompok lain (`docs/KONTRAK_MITRA.md`) dan ERD (`docs/gambar/`)

Belum ada:
- Uji sambungan sungguhan dengan server Keuangan, HRM, dan SCM (baru lewat mock)
- Gagal-lalu-kirim-ulang belum dicoba lewat ngrok

## Peran CRM di antara empat sistem
Spotify tiruan ini dipecah jadi empat sistem yang dibuat empat kelompok, dan semuanya cuma ngobrol lewat REST API.

| Sistem | CRM kirim / minta | Mereka kirim balik ke CRM |
|---|---|---|
| Keuangan | `POST /v1/invoice` (tagihan langganan) | `PUT /v1/langganan/{id}/status` kalau sudah lunas atau telat bayar |
| HRM | `POST /v1/tugas` (eskalasi tiket, kampanye), `GET /v1/karyawan/{id}` | status tugas (CRM yang nanya) |
| SCM | `GET /v1/konten`, cek ketersediaan lagu | belum ada (cara catat pemutaran masih dibahas) |

## Alur singkat
1. **Berlangganan**: pelanggan daftar, CRM kirim invoice ke Keuangan. Setelah dibayar, Keuangan panggil CRM dan status jadi `aktif`.
2. **Tiket**: tiket dibuat di CRM, tombol Eskalasi kirim tugas ke HRM, nama karyawan yang ditunjuk muncul di tiket.
3. **Sistem lain mati**: data CRM tetap tersimpan, panggilannya masuk antrean, lalu dikirim ulang lewat tombol Kirim ulang.

## Tim
| Bagian | Orang | GitHub |
|---|---|---|
| A. Inti server dan fitur | Kevin | @AweKev |
| B. Integrasi keluar | Darryl Sitia | @darryll08 |
| C. Tampilan web | Romy | (belum diisi) |
| D. Laporan | Arif | @ariff378 |

## Cara jalanin
Paling gampang di Windows: klik dua kali `Nyalakan.bat`. Pertama kali ia menanyakan domain ngrok serta URL dan secret kelompok lain (disimpan di `config.json`, tidak ikut di-push), lalu menyalakan server dan ngrok sekaligus.

Manual:
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy config.contoh.json config.json   # isi secret asli
python run.py                          # server http://127.0.0.1:5101/ui/ + ngrok
```
`$env:NGROK="0"; python run.py` untuk tanpa ngrok. ngrok perlu versi baru (`ngrok update`) dan authtoken sekali: `ngrok config add-authtoken <token>`. Tes: `pytest -q`. Desain asli Romy (HTML statis): `python docs/ui-romy/serve.py`, buka http://localhost:5000.

## Isi folder
```
app.py                   server
crm/                     kode CRM
crm/web.py, templates/   tampilan web /ui (Jinja + Tailwind CDN)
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
