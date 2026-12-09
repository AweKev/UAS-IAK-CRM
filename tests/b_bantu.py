"""Alat bantu tes bagian B: skema sementara (kolom persis ERD proposal) dan mitra palsu.

Skema ini hanya untuk tes sampai crm/db.py (bagian A) jadi; setelah itu tes bisa memakai skema asli.
"""
import json
import sqlite3
from pathlib import Path

import requests

AKAR = Path(__file__).resolve().parent.parent

SKEMA = """
CREATE TABLE paket (paket_id TEXT PRIMARY KEY, nama TEXT, harga INTEGER, maks_akun INTEGER);
CREATE TABLE pelanggan (pelanggan_id TEXT PRIMARY KEY, nama TEXT, email TEXT, kota TEXT, negara TEXT,
    tanggal_daftar TEXT, status TEXT CHECK (status IN ('aktif','nonaktif')));
CREATE TABLE langganan (langganan_id TEXT PRIMARY KEY, pelanggan_id TEXT REFERENCES pelanggan,
    paket_id TEXT REFERENCES paket, mulai TEXT,
    status TEXT CHECK (status IN ('menunggu_bayar','aktif','ditangguhkan','berhenti')), invoice_id TEXT);
CREATE TABLE tiket (tiket_id TEXT PRIMARY KEY, pelanggan_id TEXT REFERENCES pelanggan, judul TEXT,
    status TEXT CHECK (status IN ('terbuka','ditangani','selesai')), prioritas TEXT, dibuat_pada TEXT,
    tugas_id TEXT, karyawan_id TEXT);
CREATE TABLE riwayat_tiket (id INTEGER PRIMARY KEY AUTOINCREMENT, tiket_id TEXT REFERENCES tiket,
    status_lama TEXT, status_baru TEXT, waktu TEXT);
CREATE TABLE kampanye (kampanye_id TEXT PRIMARY KEY, nama TEXT, paket_id TEXT REFERENCES paket, mulai TEXT,
    berakhir TEXT, jumlah_sasaran INTEGER, karyawan_id TEXT, tugas_id TEXT);
CREATE TABLE mitra (mitra_id TEXT PRIMARY KEY, secret_hash TEXT);
CREATE TABLE token (token TEXT PRIMARY KEY, mitra_id TEXT REFERENCES mitra, kedaluwarsa TEXT);
CREATE TABLE log_api (id INTEGER PRIMARY KEY AUTOINCREMENT, waktu TEXT, arah TEXT, mitra TEXT, endpoint TEXT,
    status_code INTEGER, hasil TEXT, alasan_error TEXT, durasi_ms INTEGER);
CREATE TABLE panggilan_keluar (id INTEGER PRIMARY KEY AUTOINCREMENT, mitra TEXT, endpoint TEXT, metode TEXT,
    isi_json TEXT, ref TEXT, status TEXT CHECK (status IN ('draf','gagal','terkirim')), percobaan INTEGER,
    waktu_percobaan TEXT, alasan_error TEXT);
"""


def db_seed(path=":memory:"):
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(SKEMA)
    seed = json.loads((AKAR / "seed" / "crm.json").read_text(encoding="utf-8"))
    for tabel in ("paket", "pelanggan", "langganan"):
        for r in seed[tabel]:
            conn.execute(f"INSERT INTO {tabel} ({','.join(r)}) VALUES ({','.join('?' * len(r))})", tuple(r.values()))
    for r in seed["tiket"]:
        conn.execute("INSERT INTO tiket (tiket_id, pelanggan_id, judul, status, prioritas, dibuat_pada) "
                     "VALUES (?,?,?,?, 'normal', '2026-12-01')", (r["tiket_id"], r["pelanggan_id"], r["judul"], r["status"]))
    for r in seed["kampanye"]:
        conn.execute("INSERT INTO kampanye (kampanye_id, nama, paket_id, mulai, berakhir) VALUES (?,?,?,?,?)",
                     (r["kampanye_id"], r["nama"], r["paket_id"], r["mulai"], r["berakhir"]))
    conn.commit()
    return conn


CFG = {
    "client_id_sendiri": "crm", "periode_demo": "2026-12", "timeout_detik": 2,
    "mitra": {"keuangan": {"base_url": "http://keu.test", "client_secret": "s-keu"},
              "hrm": {"base_url": "http://hrm.test", "client_secret": "s-hrm"},
              "scm": {"base_url": "http://scm.test", "api_token": "t-scm"}},
}


class Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        if self._body is None:
            raise ValueError("bukan JSON")
        return self._body


class MitraPalsu:
    """Pasang dengan pasang(monkeypatch). handler(metode, url, json, headers) -> Resp atau raise.
    Semua panggilan dicatat di .panggilan. Token selalu diberi kecuali .token_ditolak True."""

    def __init__(self, handler):
        self.handler, self.panggilan, self.token_diminta, self.token_ditolak = handler, [], 0, False

    def _post_token(self, url, json=None, headers=None, timeout=None):
        self.token_diminta += 1
        if self.token_ditolak:
            return Resp(401, {"error": "client_id atau client_secret salah"})
        return Resp(200, {"access_token": f"tok{self.token_diminta}", "token_type": "Bearer", "expires_in": 900})

    def _request(self, metode, url, json=None, headers=None, timeout=None):
        self.panggilan.append({"metode": metode, "url": url, "json": json, "headers": headers})
        return self.handler(metode, url, json, headers)

    def _get(self, url, headers=None, timeout=None):
        return self.handler("GET", url, None, headers)

    def pasang(self, monkeypatch):
        from crm import klien_keluar
        klien_keluar._token_cache.clear()
        monkeypatch.setattr(requests, "post", self._post_token)
        monkeypatch.setattr(requests, "request", self._request)
        monkeypatch.setattr(requests, "get", self._get)
        return self
