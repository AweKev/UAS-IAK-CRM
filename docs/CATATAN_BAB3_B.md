# Catatan untuk laporan (Arif): bagian B, integrasi keluar

Bahan Bab 3 (langkah pembuatan) dan Bab 4 (pengujian). Silakan diolah ulang jadi kalimat laporan.

## Bab 3: langkah pembuatan

**3.x.1 Modul pemanggil keluar (`crm/klien_keluar.py`).** Semua panggilan dari CRM ke Keuangan, HRM, dan SCM lewat satu fungsi `panggil()`.
- Untuk Keuangan dan HRM, fungsi ini meminta token ke `POST /oauth/token` dengan `client_id` crm. Token disimpan di memori dan diminta ulang 30 detik sebelum masa 15 menitnya habis.
- Kalau mitra menjawab 401, token diminta ulang lalu panggilan diulang satu kali.
- Setiap panggilan membawa header `ngrok-skip-browser-warning` dan dibatasi timeout 10 detik.

```python
for percobaan in (1, 2):
    resp = requests.request(metode, url, json=body, timeout=_timeout(cfg),
                            headers=_header(cfg, mitra, paksa_token_baru=(percobaan == 2)))
    if resp.status_code != 401 or mitra not in MITRA_OAUTH or percobaan == 2:
        break
```

**3.x.2 Log dan antrean.**
- Setiap panggilan dicatat ke tabel `log_api`: waktu, arah, mitra, endpoint, status code, hasil, alasan error, dan durasi.
- Kalau mitra mati, timeout, atau menjawab 5xx, isi panggilan disimpan ke tabel `panggilan_keluar` berstatus `gagal`. Data di CRM tidak dibatalkan.
- Tombol Kirim ulang mengirim isi dan `ref` yang sama persis. Kalau ternyata kiriman pertama sudah sampai, mitra menjawab 409 dan CRM menganggapnya berhasil, jadi tidak ada data dobel.

**3.x.3 Adapter SCM.** SCM memakai format respons berbeda (`{"status","pesan","data"}`) dan token statis. Klien meratakan format itu, sehingga layanan cukup membaca `data` dan `error` dengan cara yang sama untuk ketiga mitra.

**3.x.4 Lapisan layanan (`crm/layanan/`).** Halaman web tidak memanggil mitra langsung, tapi memanggil fungsi layanan:
- `daftar_langganan`: menyimpan pelanggan, lalu mengirim invoice dengan ref `SUB-xxxx-periode`.
- `kirim_tagihan_bulanan`: mengirim invoice untuk semua langganan aktif berbayar.
- `putar`: mengecek ketersediaan lagu ke SCM.
- `kirim_rekap`: mengirim rekap putar sekali per periode.
- `eskalasi`: membuat tugas di HRM divisi SUP dengan ref nomor tiket, sekali saja per tiket.
- `kirim_kampanye`: membuat tugas di HRM divisi MKT dengan ref kode kampanye.

**3.x.5 Server tiruan dan pengujian.**
- `mock/mock_scm.py` meniru SCM selama server SCM belum siap.
- 18 tes pytest bagian B (`tests/test_b_integrasi.py`) memakai mitra palsu untuk menguji 201, 409, 401 lalu ulang, timeout lalu antrean lalu kirim ulang, dan total tagihan.
- Skrip `tests/uji_mitra_lokal.py` menjalankan skenario demo ke server HRM, Keuangan, dan SCM asli.

## Bab 4: hasil uji ke server asli (9 Desember 2026, lokal)

| Uji | Panggilan | Hasil |
|---|---|---|
| Daftar Rina Ayu PLAN-FAM | POST /v1/invoice | 201, INV-2026-0001, langganan `menunggu_bayar` |
| Kirim invoice sama lagi | POST /v1/invoice | 409, dianggap sudah tercatat, tidak dobel |
| Tagihan bulanan | POST /v1/invoice ×20 | 19 terkirim + 1 sudah tercatat, total Rp1.099.800 |
| Katalog | GET /v1/konten?negara=ID | 200, 20 lagu, 16 tersedia |
| Putar TRK-0001 | GET /v1/konten/TRK-0001/ketersediaan | 200, tersedia, dihitung ke rekap |
| Putar TRK-0017 / TRK-0019 | GET .../ketersediaan | 200 `tersedia: false`, alasan ditampilkan |
| Kirim rekap | POST /v1/pemutaran/rekap | 201, 16 lagu diterima, royalti dihitung SCM |
| Eskalasi tiket TIK-0004 | POST /v1/tugas (SUP) | 201, TSK-0001, Lukman Hakim |
| Eskalasi kedua | - | ditolak di CRM (sekali per tiket) |
| Nama karyawan | GET /v1/karyawan/EMP-013 | 200, Lukman Hakim |
| Kampanye CMP-001 | POST /v1/tugas (MKT) | 201, TSK-0002 |
| Keuangan mati | POST /v1/invoice | 502 koneksi ditolak, langganan tetap tersimpan, masuk antrean |
| Kirim ulang | POST /v1/invoice | 201, antrean kosong |
| Secret salah (pytest) | POST /oauth/token | 401, pesan "cek client_secret" |

Screenshot untuk laporan bisa diambil dari output `python tests/uji_mitra_lokal.py` dan panel Log API setelah halaman web jadi.
