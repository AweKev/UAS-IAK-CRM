# Checklist demo bersama (CRM, SCM, HRM, Keuangan)

Dibuat dari daftar langkah bersama, ditambah fitur tiap kelompok yang belum ada di daftar itu. Bagian SCM, HRM, dan
Keuangan diambil dari menu dan endpoint di repo masing-masing, jadi **tiap kelompok perlu mengoreksi bagiannya sendiri**.
Aturan: setiap anggota harus bisa menjelaskan SEMUA fitur kelompoknya, bukan hanya bagian yang ia kerjakan.

## 0. Sebelum demo (wajib, tiap kelompok)
- [ ] Semua kelompok menekan Reset data demo di sistemnya sendiri. Reset CRM tidak menghapus data mitra.
- [ ] SCM menolak rekap duplikat per periode (409) dan Keuangan menolak `ref` invoice yang sama (409).
- [ ] Cek lampu hijau semua mitra di CRM (Mitra terhubung), HRM (Status koneksi), SCM, Keuangan.
- [ ] Config tiap kelompok berisi URL ngrok dan secret mitra yang benar.

## 1. Langkah Grand Design 1 sampai 3 (HRM hanya menonton)
- [ ] CRM: Pelanggan, daftar Rina Ayu paket berbayar. Invoice terkirim ke Keuangan, status Menunggu bayar.
- [ ] Keuangan: bayar invoice. CRM: langganan Rina berubah Aktif.
- [ ] CRM: Katalog, putar lagu. SCM cek lisensi. TRK-0017 dan TRK-0019 ditolak.
- [ ] CRM: Tutup bulan, Kirim rekap ke SCM. SCM: menu Royalti, ajukan ke Keuangan. Keuangan: bayar royalti.

## 2. Cuti dari SCM
- [ ] SCM: ajukan cuti Dimas (EMP-011). HRM: Absensi dan Cuti, Setujui, status Dimas jadi cuti.
- [ ] SCM: riwayat cuti, status disetujui.

## 3. Tugas masuk ke HRM (langkah GD 4 dan 5)
- [ ] SCM: LIC-003, Tugaskan tim lisensi. HRM menunjuk Jihan (EMP-012).
- [ ] CRM: Tiket, Eskalasi ke support. HRM menunjuk Lukman (EMP-013), namanya muncul di CRM.
- [ ] HRM: Tugas, Mulai kerjakan, Selesai, untuk kedua tugas.
- [ ] CRM: Tiket, Cek status, lalu Tutup. Tiket jadi Selesai (hanya bisa kalau tugas HRM selesai).
- [ ] CRM: Segmentasi, Hitung sasaran, Kirim ke HRM. HRM menunjuk karyawan MKT (Panji, EMP-017). HRM menyelesaikan tugasnya.

## 4. Kasus gagal
- [ ] HRM: KPI, isi nilai atasan, Simpan, Hitung KPI.
- [ ] Keuangan mematikan server. HRM: Penggajian, Hitung gaji, Kirim ke Keuangan, hasil 502.
- [ ] Keuangan menyalakan server. HRM: Kirim ulang, hasil 201.
- [ ] CRM (saat Keuangan masih mati): daftar langganan berbayar. Panggilan masuk antrean di Log API. Setelah Keuangan hidup, Kirim ulang.

## 5. Gaji dibayar (langkah GD 6)
- [ ] Keuangan: Bayar gaji. HRM: status gaji menjadi dibayar.
- [ ] SCM: menu Gaji, slip gaji muncul.

## 6. Laporan (langkah GD 7)
- [ ] Keuangan: laporan laba rugi 2026-12.
- [ ] HRM: Cek beban gaji, hasil Cocok.

## 7. Fitur tiap kelompok yang harus bisa dijelaskan

### CRM (Kelompok 9)
- [ ] Segmentasi pelanggan: skor 3 sampai 9 dari sepertiga data, lima segmen (Baru, Berisiko berhenti, Berpotensi naik paket, Setia, Reguler).
- [ ] Tiket dan SLA: tenggat tinggi 1 hari, normal 3 hari, rendah 7 hari. Tanda dalam SLA, mendekati tenggat, terlambat.
- [ ] Daftar langganan: paket Free langsung aktif, paket berbayar menunggu konfirmasi Keuangan.
- [ ] Eskalasi tiket ke HRM, cek status, tutup tiket (hanya setelah tugas HRM selesai).
- [ ] Kampanye ke HRM (CMP-001): hanya jumlah sasaran yang dikirim, tanpa data pelanggan.
- [ ] Katalog dan putar lagu: SCM yang memegang lisensi, CRM hanya meminta izin putar.
- [ ] Tutup bulan: rekap putar ke SCM dan tagihan langganan ke Keuangan.
- [ ] Penerimaan dari Keuangan: PUT status langganan (aktif atau ditangguhkan) dan GET pelanggan.
- [ ] Log API, antrean Kirim ulang, Mitra terhubung, Reset data demo.

### HRM
- [ ] Karyawan: tambah, ubah, ubah status, mulai cuti.
- [ ] Rekrutmen: lowongan, pelamar, tahap seleksi, jadikan karyawan.
- [ ] Absensi dan Cuti: catat absensi, setujui atau tolak pengajuan cuti.
- [ ] Tugas masuk: menerima tugas dari CRM dan SCM, menunjuk karyawan per divisi, mulai kerjakan, selesai.
- [ ] KPI: nilai atasan, hitung KPI per periode.
- [ ] Penggajian: hitung gaji, kirim ke Keuangan, kirim ulang saat gagal, cek beban gaji.
- [ ] API: karyawan, cuti, tugas, laporan laba rugi. Log API dan Status koneksi.

### Keuangan
- [ ] Invoice: terima dari CRM, daftar, detail, bayar. Setelah bayar memanggil CRM untuk mengaktifkan langganan.
- [ ] Piutang dan utang: umur piutang, tagihan vendor, pembayaran utang, jatuh tempo.
- [ ] Royalti dari SCM: terima pengajuan, bayar, ubah status.
- [ ] Pembelian lisensi dari SCM: terima, bayar, ubah status.
- [ ] Penggajian dari HRM: terima, bayar, ubah status gaji.
- [ ] Jurnal dan buku besar, neraca saldo, laba rugi, neraca, arus kas.
- [ ] Log API, antrean Kirim ulang, mode mati (mock) untuk demo kasus gagal.

### SCM
- [ ] Katalog lagu dan ketersediaan per negara (lisensi aktif, habis, beda wilayah).
- [ ] Kontrak dan lisensi: LIC-003 dan Tugaskan tim lisensi ke HRM.
- [ ] Negosiasi dengan pemasok: mulai, setujui, tolak, hasil.
- [ ] Rekap pemutaran dari CRM menjadi royalti, lalu ajukan ke Keuangan (satu per satu atau sekaligus).
- [ ] Pembelian lisensi ke Keuangan.
- [ ] Cuti karyawan SCM ke HRM, dan Gaji Saya (slip dari HRM).
- [ ] Log, notifikasi, dan koneksi ke mitra.

## 8. Pertanyaan juri yang harus bisa dijawab semua
- Apa yang dikirim modul kita ke tiap mitra, dan apa yang kita terima?
- Apa yang terjadi kalau mitra mati? (antrean dan kirim ulang, kode 502)
- Bagaimana mencegah data ganda? (`ref` unik, kode 409)
- Bagaimana autentikasi? (`POST /oauth/token`, Bearer 15 menit, atau token statis di SCM)
