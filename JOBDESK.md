# Pembagian kerja CRM (2 orang)

Dibagi per file supaya tidak bentrok saat push/pull. Sumber rancangan: laporan akhir di Google Docs (Bab II) dan `docs/KONTRAK_MITRA.md`.

## Kevin: backend dan integrasi (`crm/db.py`, `crm/auth.py`, `crm/api.py`, `crm/klien_keluar.py`, `crm/layanan/*`)
1. `crm/db.py`: skema 10 tabel (paket, pelanggan, langganan, tiket, riwayat_tiket, kampanye, mitra, token, log_api, panggilan_keluar) + loader `seed/crm.json` + reset demo.
2. `crm/auth.py`: `POST /oauth/token` (token 15 menit, secret disimpan hash) + dekorator cek Bearer.
3. `crm/api.py`: `GET /v1/health`, `PUT /v1/langganan/{id}/status` (idempoten, 400 bila berhenti), `GET /v1/pelanggan/{id}`, `POST /v1/demo/reset`.
4. `crm/klien_keluar.py`: satu fungsi panggil mitra (token cache, timeout 10 s, header ngrok, catat log_api, gagal -> antrean panggilan_keluar, 409 = sukses). SCM pakai token statis.
5. Layanan: daftar langganan + kirim invoice, kirim tagihan bulanan (total 2026-12 = Rp1.099.800), eskalasi tiket ke HRM (divisi SUP), kirim kampanye (divisi MKT), kirim ulang antrean.
6. Tes pytest dengan mock `requests` untuk semua alur di atas.

## Teman: tampilan dan fitur (`crm/web.py`, `crm/templates/*`, `crm/static/*`, `crm/fitur_*.py`)
1. Layout dasar + Dashboard utama (ringkasan pelanggan, langganan, tiket, status koneksi mitra).
2. Halaman Pelanggan: form daftar langganan, status invoice, tombol Kirim tagihan bulanan.
3. Halaman Katalog: daftar lagu dari SCM, tanda tidak tersedia, tombol Putar (TRK-0017..0020 harus ditolak).
4. Halaman Tiket: buat tiket, tombol Eskalasi (nonaktif setelah sekali), nama karyawan HRM, status tugas.
5. Panel Log API + daftar antrean dengan tombol Kirim ulang.
6. Fitur A `crm/fitur_segmentasi.py`: skor segmentasi, daftar sasaran, kampanye CMP-001.
7. Fitur B `crm/fitur_sla.py`: prioritas, tenggat SLA, riwayat status tiket.
8. Ambil 7 screenshot untuk laporan (Gambar 2.0, 2.3.1-2.3.3, 2.4.1-2.4.3) setelah demo jalan.

Halaman memanggil fungsi layanan milik Kevin, tidak memanggil mitra langsung. Kalau butuh fungsi baru, tulis di issue/chat dulu.

## Bersama
- Sebelum integrasi: sepakati dengan SCM soal rekap pemutaran dan format auth/respons (lihat `docs/KONTRAK_MITRA.md`).
- Uji end-to-end 7 langkah skenario demo dengan ngrok.
