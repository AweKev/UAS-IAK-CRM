# Kontrak mitra (hasil baca repo kelompok lain, Desember 2026)

Sumber: repo HRM (RyanZufar/Project-UAS-IAK), Keuangan (patrick12354/IAK-Kelompok-6-Keuangan), SCM (nettaaass/scm_spotify-2) dan Panduan Integrasi HRM.pdf.

## Keuangan -> memanggil CRM, dan dipanggil CRM
- Token: `POST /oauth/token` {client_id, client_secret} -> {access_token, token_type, expires_in: 900}.
- CRM panggil `POST /v1/invoice` (hanya client `crm`). Field wajib: `ref, langganan_id, pelanggan_id, nama_pelanggan, paket_id, periode (YYYY-MM), jumlah (int), jatuh_tempo (YYYY-MM-DD)`.
  - 201 -> `{"invoice_id": "INV-2026-xxxx", "status": "belum_bayar"}`
  - 409 (ref sama) -> body error + `invoice_id` lama. Anggap berhasil.
- Keuangan panggil CRM `PUT /v1/langganan/{langganan_id}/status`:
  - setelah lunas: `{"status": "aktif", "invoice_id": "...", "dibayar_pada": "YYYY-MM-DD"}`
  - lewat jatuh tempo: `{"status": "ditangguhkan", "invoice_id": "...", "alasan": "invoice lewat jatuh tempo"}`
- Keuangan default mencari CRM di `http://127.0.0.1:5101` (bisa diganti di config mereka). Timeout mereka 5 detik.
- Header yang mereka kirim: `ngrok-skip-browser-warning: true`, `Authorization: Bearer <token>`.

## HRM -> dipanggil CRM
- Token: `POST /oauth/token` (client `crm`). Port lokal 5003. 401 untuk client tak berhak.
- `POST /v1/tugas` field wajib: `ref, dari ("crm", harus sama dgn token), divisi, tenggat (YYYY-MM-DD), judul`.
  - 201 -> `{tugas_id, karyawan_id, nama_karyawan, status}`; 409 bila (dari, ref) sudah ada; 400 bila divisi tak dikenal/tak ada karyawan aktif.
  - Kode HRM menerima divisi apa pun yang terdaftar (SUP untuk eskalasi, MKT untuk kampanye sudah ada karyawannya di seed).
- `GET /v1/tugas/{id}` -> status `baru | dikerjakan | selesai`.
- `GET /v1/karyawan/{id}` -> `{karyawan_id, nama, divisi, jabatan, status, email}` (SUDAH ADA).

## SCM -> dipanggil CRM  (BEDA dari kontrak bersama, perlu disepakati)
- Auth SCM BUKAN OAuth: token statis `SCM_API_TOKEN` lewat `Authorization: Bearer <token>` atau `X-API-Key`. Kirim juga `X-Client-System: CRM` supaya tercatat di log mereka.
- Format respons dibungkus: `{"status": "sukses", "pesan": "...", "data": ...}`; error `{"status": "error", "kode": 4xx, "pesan": "..."}` (bukan `{"error": "..."}`). Validasi gagal = 422.
- `GET /v1/konten?negara=ID&q=&hanya_tersedia=1` -> data: list `{id_lagu, judul, artis, album, genre, durasi_detik, tahun_rilis, isrc, id_pemasok, nama_pemasok, tersedia, keterangan}`.
- `GET /v1/konten/{id_lagu}/ketersediaan?negara=ID` -> cek saja, TIDAK mencatat pemutaran.
- SCM mencatat pemutaran HANYA lewat `POST /v1/pemutaran/rekap` `{"periode": "2026-12", "id_rekap": "...", "items": [{"id_lagu", "negara", "jumlah_pemutaran"}]}`. Ini bertentangan dengan laporan kita (CRM tidak kirim rekap). **Belum diputuskan.**
- SCM (opsional) memanggil CRM `GET /v1/permintaan-lisensi` dan `GET /health`; kalau gagal mereka tampilkan "data CRM belum tersedia". Tidak wajib kita sediakan.
