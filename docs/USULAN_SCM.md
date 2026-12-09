# Untuk kelompok SCM: hasil uji CRM ke server SCM dan usulan

Diuji 9 Desember 2026: server SCM (repo nettaaass/scm_spotify-2, commit 34a5161) dijalankan lokal, lalu dipanggil dari kode CRM.

## Yang sudah jalan
- `GET /v1/konten?negara=ID` dan `GET /v1/konten/{id}/ketersediaan?negara=ID`. TRK-0017..0020 ditolak.
- `POST /v1/pemutaran/rekap`. Rekap 16 lagu diterima dan royalti dihitung. Kiriman ulang dijawab 409.
- CRM sudah menyesuaikan diri dengan format SCM sekarang: token statis, respons `{"status","pesan","data"}`, field `id_lagu`, dan rekap `{"id_rekap","periode","items":[{"id_lagu","negara","jumlah_pemutaran"}]}`.

**Usulan alur putar dari CRM (perlu disetujui SCM):** CRM tidak menyimpan riwayat putar. CRM hanya menghitung jumlah putar per lagu dalam satu periode, lalu mengirim **satu rekap per periode** ke endpoint SCM yang sudah ada. Dengan cara ini SCM tidak perlu menambah endpoint baru.

## Yang perlu dicek SCM (supaya demo bersama cocok)
1. **Seed berbeda dari `Data Demo/seed/scm.json`.** Contoh: TRK-0001 di SCM berjudul "Langit Jingga", di seed bersama "Senja di Kota". Ada 7 kontrak, bukan 6. Alasan penolakan TRK-0019 juga keliru: yang muncul "kedaluwarsa", padahal seharusnya karena wilayah (LIC-006 hanya MY/SG).
2. **Royalti per lagu (`ROY-0001`).** Grand Design mengharuskan per pemasok (`ROY-2026-12-LBL-001`, satu per pemasok ke Keuangan).
3. **`total_royalti` dikirim sebagai float (`69160.0`).** Kontrak bersama: uang selalu integer.
4. **Tidak ada `POST /oauth/token`.** Kontrak bersama: token 15 menit. CRM tetap bisa jalan dengan token statis, tapi Keuangan dan skrip demo memakai OAuth.
5. **Health ke sistem lain.** SCM memanggil `/health`, padahal endpoint yang disepakati `/v1/health`. Akibatnya lampu koneksi SCM ke sistem lain akan merah.
6. **SCM belum mengirim `POST /v1/tugas` ke HRM** untuk kontrak hampir habis (demo langkah 4). SCM malah memanggil `/v1/pegawai` dan `/v1/cuti`, dan dua endpoint itu tidak ada di HRM.

Mohon kirim ke CRM: token API SCM untuk client CRM (lewat chat pribadi) dan alamat ngrok SCM.
