# Pembagian kerja CRM: 3 coder + 1 laporan

Disusun 8 Desember 2026. Asumsi: UAS Senin 14 Desember (pastikan ke dosen).
Alasan di balik rencana ini: [docs/ANALISIS-PROGRES.md](docs/ANALISIS-PROGRES.md). Kontrak API kelompok lain: [docs/KONTRAK_MITRA.md](docs/KONTRAK_MITRA.md).

| Peran | Orang | File milik sendiri |
|---|---|---|
| A. Inti server dan logika fitur | Kevin | `crm/db.py`, `crm/auth.py`, `crm/api.py`, `crm/fitur_segmentasi.py`, `crm/fitur_sla.py`, `tests/` (bagian A) |
| B. Integrasi keluar | Darryl | `crm/klien_keluar.py`, `crm/layanan/*`, `mock/`, `tests/` (bagian B) |
| C. Tampilan web | Romy | `crm/web.py`, `crm/templates/*`, `crm/static/*` |
| D. Laporan dan PIC integrasi | Arif | Google Docs laporan, screenshot, naskah demo |

Aturan main: tiap orang hanya mengubah file miliknya. Halaman (C) tidak memanggil mitra langsung, tapi selalu lewat fungsi `crm/layanan/*` (B). Butuh fungsi baru dari orang lain? Tulis di grup dulu.

## Keputusan yang masih terbuka
1. **Pencatatan putar (SCM).** Usulan: SCM menambah `POST /v1/pemutaran` `{ref, pelanggan_id, konten_id, negara}` (boleh berisi list) yang mengecek lisensi dan mencatat putar.
   Cadangan kalau SCM tidak sanggup sampai Rabu malam: CRM mengirim satu rekap ke `POST /v1/pemutaran/rekap` yang sudah ada. Hitungan putar diambil dari baris `log_api` panggilan putar yang sukses, **jangan bikin tabel baru** (CRM wajib tetap 10 tabel). Catatan: SCM menolak rekap kedua untuk lagu, periode, dan negara yang sama.
2. **Insentif kampanye (HRM).** Minta HRM setuju bahwa tugas MKT dihitung lewat bonus KPI, atau buat rumus sendiri.

## A: inti server dan logika fitur (Kevin)
- `crm/db.py`: 10 tabel + CHECK status, loader `seed/crm.json`. Isi nilai default untuk kolom yang tidak ada di seed (`tiket.prioritas`, `tiket.dibuat_pada`, `kampanye.jumlah_sasaran`). Reset demo mengembalikan nomor urut ke CUST-0031/SUB-0031 dan tidak menyentuh tabel `mitra`/`token`.
- `crm/auth.py`: `POST /oauth/token` (secret disimpan hash, token 15 menit) + dekorator Bearer. Dekorator juga mencatat panggilan masuk ke `log_api`.
- `crm/api.py`: `GET /v1/health` + alias `GET /health` (SCM memanggil path itu), `PUT /v1/langganan/{id}/status` (terima `aktif` dan `ditangguhkan`, idempoten, 400 kalau `berhenti`), `GET /v1/pelanggan/{id}`, `POST /v1/demo/reset`.
- Setelah inti selesai: `crm/fitur_segmentasi.py` (skor, segmen, sasaran) dan `crm/fitur_sla.py` (tenggat, tanda SLA, riwayat status). Keduanya fungsi murni tanpa UI.
- Tes pytest untuk semua bagian di atas.

## B: integrasi keluar (Darryl)
- **Hari pertama, lebih dulu dari yang lain:** tulis stub semua fungsi `crm/layanan/*` (nama dan bentuk return sudah final, isinya data palsu), lalu push supaya Romy bisa langsung mulai.
- `crm/klien_keluar.py`: cache token per mitra, retry sekali saat 401, timeout 10 detik, header `ngrok-skip-browser-warning`, catat ke `log_api`. Kalau gagal atau 5xx, masuk antrean `panggilan_keluar`. 409 dianggap sukses (ambil `invoice_id`/`tugas_id` dari body). Kirim ulang memakai ref dan isi yang sama persis.
- Adapter SCM: token statis (`Authorization: Bearer` atau `X-API-Key`), isi diambil dari `data`, `id_lagu` dipetakan ke `konten_id`, 422 diperlakukan seperti 400.
- `crm/layanan/*`: daftar langganan + invoice, tagihan bulanan (tes: total 2026-12 = Rp1.099.800, Rina harus 409), katalog dan putar (TRK-0017..0020 ditolak), eskalasi tiket (SUP, ref = nomor tiket, tenggat = tenggat SLA), kampanye (MKT, ref = kampanye_id), refresh status tugas, nama karyawan dari `GET /v1/karyawan/{id}`, kirim ulang antrean.
- Uji ke server **HRM (port 5003) dan Keuangan (port 5100) asli** yang dijalankan lokal. Mock hanya untuk SCM.

## C: tampilan web (Romy)
- Layout: bilah atas berisi lampu koneksi SCM/HRM/Keuangan, tombol Reset, dan link Log.
- Halaman Dashboard, Pelanggan (form daftar, status invoice, tagihan bulanan), Katalog (Putar, TRK-0017..0020 ditolak beserta alasannya), Tiket (buat, prioritas, tanda SLA, eskalasi sekali, nama karyawan, riwayat), Segmentasi (Fitur A), Log API + antrean Kirim ulang.
- Pesan error yang jelas untuk 502, timeout, dan 401. Jangan sampai halaman kosong.

## D: laporan dan PIC integrasi (Arif, tidak ngoding)
- **PIC integrasi di grup besar:** mengurus keputusan SCM dan HRM di atas, tukar secret dan domain ngrok, dan jadwal uji bersama.
- Update laporan Bab 1–2 bila ada perubahan desain.
- Bab 3 (langkah pembuatan): tulis sambil jalan dari commit dan catatan tiap coder. Setiap coder mengirim 3–5 kalimat dan potongan kode setiap selesai satu bagian.
- Bab 4 (pengujian): tabel uji tiap endpoint (sukses dan gagal, status code, respons) dan skenario demo. Uji dijalankan dari Postman atau PowerShell, lalu di-screenshot.
- 7 screenshot, Bab 5, dan naskah demo (siapa klik apa).

## Jadwal
| Hari | A (Kevin) | B (Darryl) | C (Romy) | D (Arif) |
|---|---|---|---|---|
| Sel 8 | Push kerangka repo | – | – | Kirim usulan ke SCM dan HRM di grup |
| Rab 9 | db + auth + api | stub layanan, klien_keluar | layout + halaman di atas stub | **Keputusan SCM final**, tukar secret |
| Kam 10 | tes inti, mulai fitur A/B | invoice + eskalasi ke HRM/Keuangan lokal | Pelanggan, Tiket, Log | **Uji bareng HRM lewat ngrok** (PIC HRM hanya bisa Kamis) |
| Jum 11 | fitur A/B + tes | SCM (endpoint baru atau cadangan), kirim ulang | Katalog, Segmentasi, polish | Bab 3–4 jalan, uji pasangan dengan Keuangan |
| Sab 12 | bugfix | bugfix | bugfix | Gladi 1 end-to-end (Patrick tidak bisa Sabtu, atur waktunya) |
| Min 13 | Gladi 2, freeze kode | | | Screenshot, laporan final |

Kasus gagal untuk demo: matikan Keuangan, daftar langganan sampai masuk antrean, hidupkan lagi Keuangan, lalu klik **Kirim ulang**. Hasilnya invoice terkirim, dan kalau dikirim ulang lagi dijawab 409 tanpa data dobel.
