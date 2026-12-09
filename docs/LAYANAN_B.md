# Layanan B: fungsi untuk halaman web dan kebutuhan dari bagian A

Bagian B (Darryl): `crm/klien_keluar.py`, `crm/layanan/*`, `mock/mock_scm.py`, `tests/b_bantu.py`, `tests/test_b_integrasi.py`, `tests/uji_mitra_lokal.py`.

## Cara memanggil (untuk Romy, bagian C)
Semua fungsi menerima `conn` (koneksi SQLite dengan `row_factory = sqlite3.Row`). Fungsi yang memanggil mitra juga menerima `cfg`, yaitu isi `config.json` (`current_app.config["CRM"]`). Semua fungsi mengembalikan:

```python
{"ok": True/False, "pesan": "kalimat siap tampil", "data": ...}
```

Tampilkan `pesan` apa adanya, baik saat berhasil maupun gagal. Kalau `data` berisi `antre_id`, berarti panggilan masuk antrean, jadi tampilkan tombol **Kirim ulang**.

| Halaman | Fungsi | `data` |
|---|---|---|
| Pelanggan | `pelanggan.daftar_pelanggan(conn)` | list: `pelanggan_id, nama, email, kota, negara, tanggal_daftar, status_pelanggan, langganan_id, paket_id, nama_paket, harga, mulai, status, invoice_id` |
| Pelanggan | `pelanggan.daftar_paket(conn)` | list: `paket_id, nama, harga, maks_akun` (untuk dropdown form; harga dari DB, jangan ditulis di template) |
| Pelanggan | `pelanggan.daftar_langganan(conn, cfg, nama, email, kota, paket_id)` | `pelanggan_id, langganan_id, status, invoice_id, ref, antre_id, status_kirim` |
| Pelanggan | `pelanggan.kirim_invoice(conn, cfg, langganan_id)` | sama; dipakai juga untuk tombol kirim invoice per baris |
| Pelanggan | `pelanggan.kirim_tagihan_bulanan(conn, cfg)` | `terkirim, sudah_tercatat, gagal, total_jumlah, rincian[]` |
| Katalog | `katalog.ambil_katalog(conn, cfg)` | list: `konten_id, judul, artis, nama_pemasok, tersedia, alasan` |
| Katalog | `katalog.putar(conn, cfg, konten_id, pelanggan_id=None)` | `konten_id, judul, tersedia, alasan` (ok False + alasan bila ditolak) |
| Katalog | `katalog.generate_pemutaran_dummy(conn, cfg)` | `jumlah_pelanggan, total_putar, jumlah_lagu` |
| Tutup bulan | `katalog.rekap_putar(conn, cfg)` | `periode, ref, status (kosong/draf/gagal/terkirim), items[{konten_id, jumlah_putar}], total_putar, antre_id` |
| Tutup bulan | `katalog.kirim_rekap(conn, cfg)` | respons SCM: `diterima[], ditolak[], total_royalti` |
| Tiket | `tiket.daftar_tiket(conn)` | list kolom tiket + `nama_pelanggan, tenggat_sla` |
| Tiket | `tiket.buat_tiket(conn, pelanggan_id, judul, prioritas)` | `tiket_id`; prioritas `tinggi/normal/rendah` |
| Tiket | `tiket.eskalasi(conn, cfg, tiket_id)` | `tugas_id, karyawan_id, nama_karyawan` |
| Tiket | `tiket.refresh_status_tugas(conn, cfg, tiket_id)` | `tugas_id, status, karyawan_id, nama_karyawan, tenggat` |
| Tiket | `tiket.nama_karyawan(conn, cfg, karyawan_id)` | data karyawan dari HRM (`pesan` = nama) |
| Tiket | `tiket.tutup_tiket(conn, cfg, tiket_id)` / `tiket.riwayat(conn, tiket_id)` | - / list `status_lama, status_baru, waktu` |
| Segmentasi | `kampanye.daftar_kampanye(conn)`, `kampanye.kirim_kampanye(conn, cfg, kampanye_id)` | `tugas_id, karyawan_id, nama_karyawan` |
| Log API | `antrean.daftar_log(conn, batas=100, arah=None, mitra=None)` | baris `log_api` |
| Log API | `antrean.daftar_antrean(conn)`, `antrean.kirim_ulang(conn, cfg, id)`, `antrean.kirim_ulang_semua(conn, cfg)` | baris `panggilan_keluar` |
| Bilah atas | `antrean.status_koneksi(cfg)` | list `{mitra, nama, online, ms, pesan}` |

Contoh di route Flask:

```python
from crm.layanan import pelanggan
r = pelanggan.daftar_langganan(get_db(), current_app.config["CRM"], f["nama"], f["email"], f["kota"], f["paket_id"])
flash(r["pesan"], "sukses" if r["ok"] else "error")
```

### Catatan untuk mockup Stitch
Data di mockup itu data contoh buatan AI. Saat disambungkan, beberapa hal ini harus diikuti:
- **Harga paket:** Student Rp27.990, Duo Rp71.990 (di mockup tertulis 29.990 dan 69.990). Ambil dari `daftar_paket`.
- **Format ID tiket:** `TIK-0001`, bukan `TKT-0104`.
- **Arah log:** panggilan CRM ke SCM itu arah **keluar**. Endpoint `/v1/staff/sync` tidak ada.
- **Segmentasi:** pakai lama langganan, jumlah keluhan, dan harga paket (proposal 2.4.2). Jangan pakai "Frequency = putar", karena CRM tidak menyimpan riwayat putar per pelanggan.
- **Halaman Pelanggan 360:** "Riwayat putar per pelanggan" tidak bisa ditampilkan, alasannya sama.
- **Halaman Tiket** belum ada di mockup.

## Kebutuhan dari bagian A (Kevin, untuk `crm/db.py`)
Kode B dan tes memakai nama kolom persis ERD proposal (lihat `tests/b_bantu.py` → `SKEMA`). Supaya langsung tersambung:
1. Fungsi koneksi mengembalikan `sqlite3.Connection` dengan `row_factory = sqlite3.Row`.
2. `panggilan_keluar.status` menerima **`draf`, `gagal`, `terkirim`**. Nilai `draf` dipakai untuk rekap putar yang belum dikirim.
3. `log_api.endpoint` berisi metode + path, misalnya `POST /v1/invoice`. Mohon log masuk pakai format yang sama, dengan `arah` = `masuk`/`keluar` dan `hasil` = `berhasil`/`gagal`.
4. `riwayat_tiket.status_lama` boleh NULL (baris pertama saat tiket dibuat).
5. `tiket.prioritas`: `tinggi`/`normal`/`rendah`. Seed tiket tidak punya `prioritas`/`dibuat_pada`, jadi isi default `normal` + tanggal reset. `crm/layanan/tiket.py` sudah punya `SLA_HARI` dan `tenggat_sla()` yang bisa dipakai `fitur_sla.py`.
6. `kampanye.jumlah_sasaran` diisi segmentasi (Fitur A). Selama masih NULL, `kirim_kampanye` menolak dengan pesan yang jelas.
7. Reset demo menghapus `panggilan_keluar` dan `log_api`. Draf rekap ikut terhapus, dan itu memang benar.

**Pengganti cadangan rekap di JOBDESK:** hitungan putar tidak diambil dari `log_api`. Hitungan disimpan sebagai **draf rekap** (satu baris `panggilan_keluar` berstatus `draf`, ref `REKAP-2026-12-ID`). Alasannya:
- Putar dummy tidak menghasilkan panggilan API, jadi tidak boleh ditulis sebagai log palsu.
- Saat dikirim, draf itu langsung menjadi antrean Kirim ulang kalau SCM mati.

Cara ini tetap 10 tabel.

## Config
`config.json` (lihat `config.contoh.json`). Opsional: `"timeout_detik": 10`. SCM memakai `"api_token"` karena belum punya `/oauth/token`.
