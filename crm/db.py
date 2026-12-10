"""Database SQLite CRM: skema (sesuai ERD), data awal dari seed/crm.json, dan reset demo.

Nama tabel dan kolom sama dengan yang dipakai crm/klien_keluar.py dan crm/layanan/*.
"""
import hashlib
import json
import sqlite3
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
SEED = AKAR / "seed" / "crm.json"

SKEMA = """
CREATE TABLE IF NOT EXISTS paket (paket_id TEXT PRIMARY KEY, nama TEXT, harga INTEGER, maks_akun INTEGER);
CREATE TABLE IF NOT EXISTS pelanggan (pelanggan_id TEXT PRIMARY KEY, nama TEXT, email TEXT, kota TEXT, negara TEXT,
    tanggal_daftar TEXT, status TEXT CHECK (status IN ('aktif','nonaktif')));
CREATE TABLE IF NOT EXISTS langganan (langganan_id TEXT PRIMARY KEY, pelanggan_id TEXT REFERENCES pelanggan,
    paket_id TEXT REFERENCES paket, mulai TEXT,
    status TEXT CHECK (status IN ('menunggu_bayar','aktif','ditangguhkan','berhenti')), invoice_id TEXT,
    dibayar_pada TEXT, alasan_status TEXT);
CREATE TABLE IF NOT EXISTS tiket (tiket_id TEXT PRIMARY KEY, pelanggan_id TEXT REFERENCES pelanggan, judul TEXT,
    status TEXT CHECK (status IN ('terbuka','ditangani','selesai')), prioritas TEXT, dibuat_pada TEXT,
    tugas_id TEXT, karyawan_id TEXT);
CREATE TABLE IF NOT EXISTS riwayat_tiket (id INTEGER PRIMARY KEY AUTOINCREMENT, tiket_id TEXT REFERENCES tiket,
    status_lama TEXT, status_baru TEXT, waktu TEXT);
CREATE TABLE IF NOT EXISTS kampanye (kampanye_id TEXT PRIMARY KEY, nama TEXT, paket_id TEXT REFERENCES paket,
    mulai TEXT, berakhir TEXT, jumlah_sasaran INTEGER, karyawan_id TEXT, tugas_id TEXT);
CREATE TABLE IF NOT EXISTS mitra (mitra_id TEXT PRIMARY KEY, secret_hash TEXT);
CREATE TABLE IF NOT EXISTS token (token TEXT PRIMARY KEY, mitra_id TEXT REFERENCES mitra, kedaluwarsa TEXT);
CREATE TABLE IF NOT EXISTS log_api (id INTEGER PRIMARY KEY AUTOINCREMENT, waktu TEXT, arah TEXT, mitra TEXT,
    endpoint TEXT, status_code INTEGER, hasil TEXT, alasan_error TEXT, durasi_ms INTEGER);
CREATE TABLE IF NOT EXISTS panggilan_keluar (id INTEGER PRIMARY KEY AUTOINCREMENT, mitra TEXT, endpoint TEXT,
    metode TEXT, isi_json TEXT, ref TEXT, status TEXT CHECK (status IN ('draf','gagal','terkirim')),
    percobaan INTEGER, waktu_percobaan TEXT, alasan_error TEXT);
"""

# Prioritas dan tanggal buat tiket awal (Tabel 2.11: TIK-0002 tinggi, TIK-0003 normal).
TIKET_AWAL = {
    "TIK-0001": ("normal", "2026-12-01T09:00:00"),
    "TIK-0002": ("tinggi", "2026-12-07T10:30:00"),
    "TIK-0003": ("normal", "2026-12-08T14:00:00"),
}

TABEL_BERSIH = ("riwayat_tiket", "tiket", "langganan", "pelanggan", "kampanye", "paket",
                "token", "mitra", "log_api", "panggilan_keluar")


def hash_secret(secret):
    return hashlib.sha256(str(secret).encode("utf-8")).hexdigest()


def koneksi(path):
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _isi(conn, tabel, r):
    conn.execute(f"INSERT INTO {tabel} ({','.join(r)}) VALUES ({','.join('?' * len(r))})", tuple(r.values()))


def muat_seed(conn, cfg=None):
    """Isi semua tabel dari seed/crm.json dan daftarkan mitra pemanggil dari config['klien_masuk']."""
    seed = json.loads(SEED.read_text(encoding="utf-8"))
    with conn:
        for tabel in ("paket", "pelanggan", "langganan"):
            for r in seed[tabel]:
                _isi(conn, tabel, r)
        for r in seed["tiket"]:
            prioritas, dibuat = TIKET_AWAL.get(r["tiket_id"], ("normal", "2026-12-01T09:00:00"))
            conn.execute("INSERT INTO tiket (tiket_id, pelanggan_id, judul, status, prioritas, dibuat_pada) "
                         "VALUES (?,?,?,?,?,?)",
                         (r["tiket_id"], r["pelanggan_id"], r["judul"], r["status"], prioritas, dibuat))
            conn.execute("INSERT INTO riwayat_tiket (tiket_id, status_lama, status_baru, waktu) VALUES (?,?,?,?)",
                         (r["tiket_id"], None, "terbuka", dibuat))
            if r["status"] != "terbuka":
                conn.execute("INSERT INTO riwayat_tiket (tiket_id, status_lama, status_baru, waktu) VALUES (?,?,?,?)",
                             (r["tiket_id"], "terbuka", r["status"], dibuat))
        for r in seed["kampanye"]:
            _isi(conn, "kampanye", r)
        daftarkan_mitra(conn, cfg)


def daftarkan_mitra(conn, cfg=None):
    """Samakan tabel mitra dengan config['klien_masuk'], jadi secret baru atau klien baru langsung berlaku."""
    for mitra_id, secret in ((cfg or {}).get("klien_masuk") or {}).items():
        if not mitra_id.startswith("_"):
            conn.execute("INSERT INTO mitra (mitra_id, secret_hash) VALUES (?,?) "
                         "ON CONFLICT(mitra_id) DO UPDATE SET secret_hash=excluded.secret_hash",
                         (mitra_id, hash_secret(secret)))


def init_db(conn, cfg=None):
    """Buat skema; isi data awal hanya bila database masih kosong (KF-02)."""
    conn.executescript(SKEMA)
    ada = {r[1] for r in conn.execute("PRAGMA table_info(langganan)")}  # database lama: tambah kolom baru
    for kolom in ("dibayar_pada", "alasan_status"):
        if kolom not in ada:
            conn.execute(f"ALTER TABLE langganan ADD COLUMN {kolom} TEXT")
    if conn.execute("SELECT COUNT(*) FROM pelanggan").fetchone()[0] == 0:
        muat_seed(conn, cfg)
    else:
        with conn:
            daftarkan_mitra(conn, cfg)
    return conn


def reset_demo(conn, cfg=None):
    """Kembalikan data awal dan hapus semua transaksi (POST /v1/demo/reset)."""
    with conn:
        for tabel in TABEL_BERSIH:
            conn.execute(f"DELETE FROM {tabel}")
        conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('riwayat_tiket','log_api','panggilan_keluar')")
    muat_seed(conn, cfg)
    return conn
