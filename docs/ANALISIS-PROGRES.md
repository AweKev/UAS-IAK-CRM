# Analisis Progres UAS IAK: Spotify (Tema Software), Modul CRM Kelompok 9

Dicek 8 Desember 2026 dari: Grand Design, Proposal CRM (versi revisi), Panduan Integrasi HRM, `Data Demo.zip`, dan 4 repo GitHub.

## 1. Sebenarnya tugasnya apa

Kelas dibagi ke kelompok besar. Kelompok besar kita (tema Software) mensimulasikan **Spotify versi tiruan**: streaming musik untuk pasar Indonesia, dengan data palsu. Perusahaan itu dipecah jadi 4 sistem. Tiap sistem dibuat satu kelompok kecil:

| Sistem | Kelompok | Pegang data apa |
|---|---|---|
| **CRM** | **9 (kita)** | pelanggan, paket, langganan, tiket support, kampanye |
| HRM | 10 | karyawan, tugas, KPI, gaji |
| Keuangan | 6 | invoice, utang royalti/gaji, jurnal, laba rugi |
| SCM | (Netta dkk.) | pemasok/label, katalog lagu, kontrak lisensi, royalti |

Tiap kelompok membangun **aplikasi web sungguhan**: server REST (Flask) + database (SQLite) + tampilan web. Keempat aplikasi jalan di laptop masing-masing, dibuka ke internet lewat **ngrok**, lalu **saling memanggil API**. Inti mata kuliahnya ada di sini: *integrasi aplikasi*. Tidak boleh baca database kelompok lain. Semua lewat API dengan token.

Saat UAS, satu laptop membuka 4 tab (CRM, SCM, HRM, Keuangan), lalu menjalankan **skenario demo 7 langkah** (Grand Design bagian 8). Bagian CRM ada di langkah 1, 2, 5, dan sebagian 3:

1. **Berlangganan**: Rina Ayu daftar Premium Family di CRM. CRM kirim invoice ke Keuangan. Keuangan bayar lalu panggil balik CRM. Status langganan jadi `aktif`.
2. **Putar lagu**: CRM tanya SCM apakah lagu boleh diputar. TRK-0017 dan TRK-0019 harus ditolak.
3. **Royalti**: rekap jumlah putar ke SCM, SCM hitung royalti, lalu kirim ke Keuangan.
5. **Tiket**: CRM eskalasi tiket ke HRM. HRM pilih karyawan SUP. Nama karyawan tampil di tiket CRM.

Tiap kelompok juga wajib bisa menunjukkan **satu kasus gagal**: token kedaluwarsa (401), kirim dobel (409), lagu ditolak, atau server lain mati lalu **Kirim ulang**.

Yang dinilai: program jalan dan nyambung, plus **laporan** dengan kerangka sama (Pendahuluan, Desain + ERD + endpoint, **langkah pembuatan**, **pengujian tiap endpoint sukses/gagal**, Penutup).

## 2. Progres kelompok lain

| Kelompok | Repo | Status kode | Sesuai Grand Design? |
|---|---|---|---|
| HRM (10) | RyanZufar/Project-UAS-IAK, commit 6 Des | **Lengkap**: API, web, mock, test, panduan 27 halaman | **Ya, paling rapi.** Semua endpoint kontrak ada. |
| Keuangan (6) | patrick12354/IAK-Kelompok-6-Keuangan, 6 Des | **Lengkap**: API, jurnal, laporan, mock mitra, test | **Ya.** `POST /v1/invoice` dan callback `PUT /v1/langganan/{id}/status` ke CRM sudah jadi. |
| SCM | nettaaass/scm_spotify-2, 8 Des | Banyak fitur (negosiasi, pembelian lisensi, cuti, gaji) | **Banyak yang menyimpang**, lihat di bawah. |
| **CRM (kita)** | AweKev/UAS-IAK-CRM | **Repo kosong, belum ada commit** | Baru proposal |

### HRM: siap dipakai CRM
- `POST /v1/tugas` dengan `"dari": "crm"`, `"divisi": "SUP"`, `ref` = nomor tiket. Jawaban 201 berisi `tugas_id`, `karyawan_id`, `nama_karyawan`. Kirim ulang dijawab 409 + `tugas_id` lama.
- `GET /v1/karyawan/{id}` **sudah ada**. Di proposal kita endpoint ini masih ditulis "usulan". Label itu bisa dihapus.
- `GET /v1/tugas/{id}` untuk refresh status tiket (Fitur B).
- Secret CRM untuk HRM sudah dibagikan di PDF panduan HRM (bagian C2).
- HRM menerima divisi apa saja yang dikenal, termasuk `MKT`. Tugas kampanye (Fitur A) secara teknis bisa masuk. Tapi HRM **belum punya hitungan insentif kampanye**. Yang ada hanya bonus KPI dari tugas selesai tepat waktu.

### Keuangan: siap dipakai CRM
- `POST /v1/invoice` hanya boleh dari client `crm`. Field wajib sama persis dengan Grand Design. Ref dobel dijawab 409 + `invoice_id`.
- Setelah bayar, Keuangan panggil `PUT /v1/langganan/{id}/status` ke CRM dengan `{"status":"aktif","invoice_id","dibayar_pada"}`.
- Fitur tambahan Keuangan: tombol **Cek jatuh tempo** mengirim `{"status":"ditangguhkan", ...}` ke CRM. CRM wajib menerima status ini juga.
- Keuangan butuh dari kita: alamat ngrok CRM dan secret untuk client `keuangan` di server CRM. Kita butuh dari mereka: secret client `crm` di server Keuangan.

### SCM: belum cocok dengan kontrak bersama
Masalah yang langsung kena CRM:

| Kontrak Grand Design | Kode SCM sekarang |
|---|---|
| `POST /oauth/token`, token 15 menit | **Tidak ada.** Pakai satu token statis (`SCM_API_TOKEN` / `X-API-Key`) |
| Error `{"error": "pesan"}` | `{"status":"error","kode":..,"pesan":..}`, plus status 422 (tidak ada di kontrak) |
| Respons langsung, field `konten_id` | Dibungkus `{"status","pesan","data":[...]}`, field `id_lagu` |
| Rekap: `{"ref","periode","negara","data":[{"konten_id","jumlah_putar"}]}` | `{"id_rekap","periode","items":[{"id_lagu","negara","jumlah_pemutaran"}]}` |
| Health di `/v1/health` | SCM memanggil `/health` ke sistem lain, jadi lampu koneksinya akan merah |
| SCM panggil HRM `POST /v1/tugas` (demo langkah 4) | **Tidak ada.** SCM memanggil `/v1/pegawai` dan `/v1/cuti`, dan dua endpoint itu tidak ada di HRM |
| SCM panggil Keuangan `/v1/royalti` | Ada. Tapi juga memanggil `/v1/gaji` dan `/v1/pembelian-lisensi`, dan dua endpoint itu tidak ada di Keuangan |
| Tidak ada | SCM berharap CRM menyediakan **`GET /v1/permintaan-lisensi`** (lagu yang banyak diminta pelanggan) |
| Seed dari `Data Demo/seed/scm.json` | Seed sendiri (7 kontrak, bukan 6) |

Temuan tambahan dari kode SCM:
- `POST /v1/pemutaran/rekap` menolak rekap kedua untuk kombinasi periode, lagu, dan negara yang sama (kode `DUPLIKAT`). Jadi CRM tidak bisa mengirim 1 putar setiap kali tombol Putar diklik.
- SCM membuat royalti **per lagu** (`ROY-0001`), padahal kontrak bersama mengharuskan per pemasok (`ROY-2026-12-LBL-001`).

SCM juga **masih menunggu CRM mengirim rekap putar**. Proposal revisi kita justru bilang CRM *tidak* menyimpan riwayat putar dan *tidak* mengirim rekap. Dua dokumen ini bertabrakan. Kalau tidak disepakati, demo langkah 2 dan 3 pasti gagal.

## 3. Progres CRM (kita)

**Yang sudah ada:** proposal versi revisi (23 halaman). Isinya ERD 10 tabel, daftar endpoint, alur, dan Fitur A/B. Screenshot masih placeholder.

**Yang belum ada:** kode fitur. Repo GitHub masih kosong. Kevin sudah menyiapkan kerangka repo di laptopnya (`app.py` baru berisi `/v1/health`, folder `crm/`, `seed/`, `tests/`, `docs/KONTRAK_MITRA.md`, `JOBDESK.md`, `config.contoh.json`), tapi belum di-push, jadi belum aku periksa langsung.

**Pembagian kerja:** Versi final (3 coder + 1 laporan) ada di [JOBDESK.md](../JOBDESK.md).

### Revisi dosen dan posisinya di proposal revisi

| Revisi dosen | Sudah masuk proposal? | Catatan |
|---|---|---|
| Invoice kirim ke Keuangan | Ya (KF-04) | Keuangan sudah siap |
| Riwayat putar bukan di CRM | Ya (bab 2.3.2) | **Belum disepakati dengan SCM** (lihat atas) |
| Kampanye: CRM cuma jumlah kampanye + jumlah sasaran, gaji di HRM | Ya (KF-14) | **Belum disepakati dengan HRM.** HRM belum punya rumus insentif kampanye |
| CRM buat tiket, yang menangani orang HRM | Ya (bab 2.3.3) | HRM siap |
| Client/pelanggan/customer jadi satu | Ya (bab 1.1) | Selesai |
| Log komunikasi: kapan, ke siapa, berhasil/gagal, alasan error | Ya (tabel `log_api`, `panggilan_keluar`, KF-09) | Tinggal dibuat |
| Nama pegawai minta ke HRM via id karyawan | Ya (KF-08) | Endpoint HRM sudah ada |
| Skema penggajian kampanye bersama HRM | Usulan | Perlu disepakati |

### "Penjelasan Tambahan" yang kamu tempel sudah basi
Teks itu masih memakai daftar KF **lama**, sebelum revisi:
- KF-08 di teks itu = "generate pemutaran dummy". Di proposal revisi, KF-08 = **nama karyawan dari HRM**.
- KF-09 di teks itu = "rekap putar ke SCM". Di proposal revisi, KF-09 = **log panggilan**.
- Alur "akhir bulan rekap dikirim ke SCM" sudah **dihapus** dari proposal revisi.

Pakai **Tabel 2.3 di PDF proposal revisi**, bukan teks itu.

## 4. Sudah di jalur yang benar?

**Desain CRM: ya.** Proposal kita patuh kontrak (token, ref + 409, PUT idempoten, antrean Kirim ulang, log). Semua revisi dosen sudah masuk. HRM dan Keuangan juga sudah sesuai.

**Eksekusi: belum.** Ada tiga risiko besar:

1. **Kode CRM masih nol.** Kalau UAS hari Senin 14 Desember, sisa waktunya sekitar 6 hari. Padahal HRM dan Keuangan sudah selesai sejak 6 Desember.
2. **Alur putar dan royalti belum disepakati dengan SCM.** Pilihan yang cocok dengan revisi dosen: SCM menyediakan endpoint pencatatan putar, misalnya `POST /v1/pemutaran` berisi `ref`, `pelanggan_id`, `konten_id`, `negara`. SCM yang cek lisensi, mencatat, lalu merekap sendiri untuk royalti. Pilihan lain: kembali ke Grand Design (CRM simpan riwayat dan kirim rekap), tapi itu melawan revisi dosen. **Harus diputuskan di grup besar minggu ini.**
3. **SCM melenceng dari kontrak** (token, format JSON, health, tugas ke HRM). Ini masalah SCM. Tapi kalau tidak dibetulkan, langkah 2, 3, dan 4 demo rusak untuk semua kelompok. Perlu diangkat di grup besar.

## 5. Langkah berikutnya untuk CRM (urutan disarankan)

> Pembagian orang dan jadwal harian ada di [JOBDESK.md](../JOBDESK.md). Ketentuan dosen (docx) sudah dibaca dan tidak menambah syarat baru, selain bahwa laporan wajib berisi langkah pembuatan.

1. **Hari ini/besok, di grup besar:**
   - Sepakati alur putar dengan SCM (poin 4.2).
   - Minta SCM ikut kontrak: `/oauth/token`, `/v1/health`, format respons, `POST /v1/tugas` ke HRM.
   - Putuskan soal `GET /v1/permintaan-lisensi` yang diminta SCM. Kalau disetujui, CRM perlu sumber datanya.
   - Sepakati rumus insentif kampanye dengan HRM, atau sederhanakan: kampanye = tugas MKT yang masuk KPI.
   - Tukar secret: CRM bikin secret untuk `keuangan` dan `demo`, dan terima secret `crm` dari Keuangan dan SCM.
2. **Bangun server CRM** sesuai proposal: Flask + SQLite, 10 tabel, seed dari `Data Demo/seed/crm.json`, `/oauth/token`, `/v1/health`, `/v1/demo/reset`, `PUT /v1/langganan/{id}/status` (terima `aktif` dan `ditangguhkan`), `GET /v1/pelanggan/{id}`.
3. **Klien keluar:** satu modul untuk token per mitra, timeout, retry 401, header ngrok, log ke `log_api`, dan antrean `panggilan_keluar`.
4. **Halaman UI:** Pelanggan (daftar + invoice + tagihan bulanan), Katalog (putar), Tiket (eskalasi + SLA), Segmentasi, Log API. Bilah atas berisi lampu koneksi dan tombol Reset.
5. **Mock** untuk SCM, HRM, dan Keuangan. Atau langsung pakai server HRM dan Keuangan asli (repo mereka bisa dijalankan lokal, sudah di-clone ke `_referensi/`).
6. **Uji berpasangan** CRM–Keuangan dan CRM–HRM dulu (dua-duanya sudah siap). CRM–SCM menyusul setelah kesepakatan.
7. **Laporan:** isi screenshot, bab langkah pembuatan, bab pengujian (status code + respons).

### Angka cek silang
- Langganan aktif berbayar di seed: 19 (IND 8, STU 6, FAM 3, DUO 2) = Rp1.012.810. Ditambah Rina (FAM Rp86.990) = **Rp1.099.800**. Angka ini cocok dengan contoh laba rugi di Grand Design.
- Pelanggan baru pertama setelah reset harus jadi **CUST-0031 / SUB-0031**.

## 6. Isi folder ini
- `UAS-IAK-CRM/`: clone repo CRM kita (masih kosong).
- `_referensi/data-demo/`: isi `Data Demo.zip` (seed 4 sistem, `reset_semua.py`, `gen_seed.py`).
- `_referensi/Project-UAS-IAK/`: HRM. `_referensi/IAK-Kelompok-6-Keuangan/`: Keuangan. `_referensi/scm_spotify-2/`: SCM.

Catatan keamanan: secret HRM tertulis di PDF panduan. Jangan commit secret ke repo CRM. Taruh di `config.json` yang di-`.gitignore`, seperti cara HRM dan Keuangan.
