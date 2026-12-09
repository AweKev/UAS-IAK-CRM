"""Uji layanan B ke server mitra ASLI yang dijalankan lokal (bukan pytest, dijalankan manual).

Persiapan (repo kelompok lain di-clone dan dijalankan di laptop yang sama):
  HRM       python app.py   (port 5003, config.json client_secrets.crm = SECRET_HRM di bawah)
  Keuangan  python run.py   (port 5100, config.contoh.json: klien_masuk.crm = dev-secret-crm)
  SCM       python app.py   (port 5000, .env SCM_API_TOKEN = TOKEN_SCM di bawah)
             atau mock:  python mock/mock_scm.py  lalu TOKEN_SCM = mock-scm-token
Jalankan dari akar repo CRM:  python tests/uji_mitra_lokal.py
Hasilnya dicetak per langkah; cocok dipakai sebagai bukti Bab 4 laporan.
Catatan: database mitra ikut berubah. Reset mereka sebelum demo.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent)]
sys.stdout.reconfigure(encoding="utf-8")

from b_bantu import db_seed  # noqa: E402
from crm.layanan import antrean, kampanye, katalog, pelanggan, tiket  # noqa: E402

CFG = {
    "client_id_sendiri": "crm", "periode_demo": "2026-12", "timeout_detik": 10,
    "mitra": {
        "keuangan": {"base_url": "http://127.0.0.1:5100", "client_secret": os.environ.get("SECRET_KEU", "dev-secret-crm")},
        "hrm": {"base_url": "http://127.0.0.1:5003", "client_secret": os.environ.get("SECRET_HRM", "lokal-crm-hrm")},
        "scm": {"base_url": "http://127.0.0.1:5000", "api_token": os.environ.get("TOKEN_SCM", "lokal-scm-token")},
    },
}
gagal = 0


def langkah(judul, r, harap_ok=True):
    global gagal
    tanda = "OK " if r["ok"] == harap_ok else "XX "
    gagal += r["ok"] != harap_ok
    print(f"{tanda}{judul}\n    -> {r['pesan']}")
    return r


def main():
    conn = db_seed(os.path.join(tempfile.mkdtemp(), "crm_uji.db"))
    print("Koneksi:", [(d["nama"], d["online"], d["ms"]) for d in antrean.status_koneksi(CFG)["data"]])

    print("\n== Langkah 1: berlangganan (CRM -> Keuangan)")
    r = langkah("Daftar Rina Ayu PLAN-FAM", pelanggan.daftar_langganan(
        conn, CFG, "Rina Ayu", "rina.ayu@contoh.id", "Surabaya", "PLAN-FAM"))
    langkah("Kirim invoice yang sama lagi (harus 409, tidak dobel)", pelanggan.kirim_invoice(conn, CFG, "SUB-0031"))
    conn.execute("UPDATE langganan SET status='aktif' WHERE langganan_id='SUB-0031'")  # pengganti PUT dari Keuangan
    t = langkah("Tagihan bulanan semua langganan aktif berbayar", pelanggan.kirim_tagihan_bulanan(conn, CFG))
    print(f"    total = Rp{t['data']['total_jumlah']:,} (harus Rp1,099,800)")

    print("\n== Langkah 2: putar lagu (CRM -> SCM)")
    k = langkah("Ambil katalog", katalog.ambil_katalog(conn, CFG))
    print("    tidak tersedia:", [(x["konten_id"], x["alasan"]) for x in k["data"] if not x["tersedia"]])
    langkah("Putar TRK-0001 oleh CUST-0031", katalog.putar(conn, CFG, "TRK-0001", "CUST-0031"))
    langkah("Putar TRK-0017 (lisensi habis, harus ditolak)", katalog.putar(conn, CFG, "TRK-0017"), False)
    langkah("Putar TRK-0019 (bukan wilayah ID, harus ditolak)", katalog.putar(conn, CFG, "TRK-0019"), False)
    langkah("Generate pemutaran dummy", katalog.generate_pemutaran_dummy(conn, CFG))

    print("\n== Langkah 3: tutup bulan (CRM -> SCM)")
    print("    rekap:", katalog.rekap_putar(conn, CFG)["pesan"])
    rk = langkah("Kirim rekap ke SCM", katalog.kirim_rekap(conn, CFG))
    if isinstance(rk["data"], dict):
        print("    total royalti SCM:", rk["data"].get("total_royalti"), "| ditolak:", len(rk["data"].get("ditolak") or []))

    print("\n== Langkah 5: tiket support (CRM -> HRM)")
    b = tiket.buat_tiket(conn, "CUST-0031", "Lagu TRK-0017 tidak bisa diputar", "tinggi")
    tid = b["data"]["tiket_id"]
    e = langkah(f"Eskalasi {tid} ke SUP", tiket.eskalasi(conn, CFG, tid))
    langkah("Eskalasi kedua (harus ditolak, hanya sekali)", tiket.eskalasi(conn, CFG, tid), False)
    if e["ok"]:
        langkah("Nama karyawan dari HRM", tiket.nama_karyawan(conn, CFG, e["data"]["karyawan_id"]))
        langkah("Status tugas dari HRM", tiket.refresh_status_tugas(conn, CFG, tid))

    print("\n== Fitur A: kampanye (CRM -> HRM MKT)")
    conn.execute("UPDATE kampanye SET jumlah_sasaran=6 WHERE kampanye_id='CMP-001'")
    langkah("Kirim CMP-001", kampanye.kirim_kampanye(conn, CFG, "CMP-001"))

    print("\n== Kasus gagal: Keuangan mati lalu Kirim ulang")
    asli = CFG["mitra"]["keuangan"]["base_url"]
    CFG["mitra"]["keuangan"]["base_url"] = "http://127.0.0.1:5999"  # port mati
    langkah("Daftar Budi PLAN-IND saat Keuangan mati", pelanggan.daftar_langganan(
        conn, CFG, "Budi Uji", "budi@contoh.id", "Malang", "PLAN-IND"), False)
    CFG["mitra"]["keuangan"]["base_url"] = asli
    q = antrean.daftar_antrean(conn)["data"]
    print(f"    antrean gagal: {[(x['id'], x['ref']) for x in q]}")
    langkah("Kirim ulang semua", antrean.kirim_ulang_semua(conn, CFG))

    print("\n== Log API (5 terakhir)")
    for x in antrean.daftar_log(conn, 5)["data"]:
        print(f"    {x['waktu']} {x['arah']} {x['mitra']:8s} {x['endpoint']:45s} {x['status_code']} {x['hasil']}")
    print("\nSELESAI:", "semua sesuai harapan" if gagal == 0 else f"{gagal} langkah tidak sesuai")
    return gagal


if __name__ == "__main__":
    sys.exit(main())
