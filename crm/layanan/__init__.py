"""Lapisan layanan CRM (bagian B). Halaman web memanggil fungsi di sini, tidak memanggil mitra langsung.

Semua fungsi publik menerima `conn` (sqlite3.Connection dengan row_factory = sqlite3.Row) dan,
bila memanggil mitra, `cfg` (isi config.json). Semua mengembalikan dict:
    {"ok": bool, "pesan": str, "data": ...}
Daftar lengkap fungsi dan bentuk data: docs/LAYANAN_B.md.
"""
from datetime import date


def hasil(ok, pesan, data=None):
    return {"ok": ok, "pesan": pesan, "data": data}


def hari_ini():
    return date.today().isoformat()


def periode_demo(cfg):
    return (cfg or {}).get("periode_demo") or date.today().strftime("%Y-%m")


def nomor_berikut(conn, tabel, kolom, awalan, digit=4):
    """Nomor urut dari isi tabel, jadi setelah reset demo kembali ke nomor sesudah seed (CUST-0031)."""
    n = conn.execute(f"SELECT MAX(CAST(SUBSTR({kolom}, ?) AS INTEGER)) FROM {tabel} WHERE {kolom} LIKE ?",
                     (len(awalan) + 1, awalan + "%")).fetchone()[0] or 0
    return f"{awalan}{n + 1:0{digit}d}"


def baris(row):
    return dict(row) if row is not None else None
