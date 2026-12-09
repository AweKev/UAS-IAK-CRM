# Desain web CRM (Romy)

Mockup tampilan buatan Romy (dibuat di Stitch), sudah disesuaikan dengan laporan: tidak ada riwayat putar, Tutup bulan jadi kirim tagihan ke Keuangan, segmentasi pakai skor, dan ada halaman Tiket. Isinya HTML statis dengan data contoh, bukan aplikasi jadi.

```powershell
python docs/ui-romy/serve.py
```
Lalu buka http://localhost:5000. Butuh internet karena Tailwind, font, dan ikon diambil dari CDN. Menu bisa pindah halaman, tombol Kirim dan Eskalasi cuma simulasi.

Halaman: `/` Ringkasan, `/pelanggan`, `/pelanggan-360`, `/katalog`, `/tutup-bulan`, `/tiket`, `/segmentasi`, `/log-api`, `/ringkasan-peta`.
Panduan gaya ada di `crm_musik_design_system.md`. Versi final nanti dibuat jadi template Flask di `crm/templates/` (bagian C di JOBDESK.md).
