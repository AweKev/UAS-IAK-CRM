"""Halaman depan dan login staf CRM. Hanya melindungi tampilan /ui; endpoint /v1 tetap memakai token Bearer.

Akun staf ada di config.json:  "akun_web": {"username": "staf", "password_hash": "..."}
Bila password_hash kosong, password acak dibuat saat server menyala, dicetak sekali di terminal,
dan hash-nya disimpan ke config.json (kalau file itu ada). Password asli tidak pernah disimpan.
"""
import json
import secrets
import time
from pathlib import Path
from urllib.parse import urlsplit

from flask import Blueprint, current_app, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

bp = Blueprint("masuk", __name__)
BATAS_GAGAL, KUNCI_DETIK = 5, 60
_gagal = {}  # alamat ip -> (jumlah gagal, waktu kunci berakhir)


def siapkan_akun(cfg):
    """Pastikan ada akun staf. Dipanggil sekali saat create_app. Hash hanya disimpan bila config
    dimuat dari config.json (cfg["_path"]), bukan dari config.contoh.json atau config tes."""
    akun = cfg.setdefault("akun_web", {})
    akun.setdefault("username", "staf")
    if akun.get("password_hash"):
        return None
    sandi = secrets.token_urlsafe(9)
    akun["password_hash"] = generate_password_hash(sandi)
    path = Path(cfg["_path"]) if str(cfg.get("_path", "")).endswith("config.json") else None
    if path and path.name == "config.json" and path.exists():
        isi = json.loads(path.read_text(encoding="utf-8"))
        isi.setdefault("akun_web", {}).update(username=akun["username"], password_hash=akun["password_hash"])
        path.write_text(json.dumps(isi, indent=2, ensure_ascii=False), encoding="utf-8")
        tempat = "hash disimpan di config.json"
    else:
        tempat = "berlaku sampai server dimatikan (buat config.json supaya tetap)"
    print(f"\n  Login tampilan CRM  ->  username: {akun['username']}   password: {sandi}\n  ({tempat})\n")
    return sandi


def wajib_login():
    """before_request untuk blueprint /ui."""
    if session.get("staf"):
        return None
    if request.path.endswith("/koneksi") or request.path.startswith("/ui/karyawan/"):
        return {"error": "Sesi berakhir, silakan masuk lagi"}, 401
    if request.method != "GET":
        # Tombol (POST) saat sesi habis: setelah masuk kembali ke halaman asal, karena alamat POST tidak bisa dibuka lewat GET
        asal = urlsplit(request.referrer or "").path
        return redirect(url_for("masuk.halaman", berikut=asal if asal.startswith("/ui") else "/ui/"))
    return redirect(url_for("masuk.halaman", berikut=request.full_path.rstrip("?")))


def _paket():
    from crm.api import ambil_db  # impor lokal: crm.api sudah memuat modul ini lewat web
    return [dict(r) for r in ambil_db().execute("SELECT nama, harga, maks_akun FROM paket ORDER BY harga")]


def _halaman(berikut, galat=None, kode=200):
    return render_template("masuk.html", berikut=berikut, galat=galat, paket=_paket()), kode


def _aman(berikut):
    return berikut if berikut and berikut.startswith("/ui") else url_for("web.ringkasan")


@bp.get("/")
def halaman():
    if session.get("staf"):
        return redirect(_aman(request.args.get("berikut")))
    return _halaman(request.args.get("berikut", ""))


@bp.post("/masuk")
def proses():
    ip = request.remote_addr or "?"
    n, sampai = _gagal.get(ip, (0, 0))
    berikut = request.form.get("berikut", "")
    if time.time() < sampai:
        sisa = int(sampai - time.time()) + 1
        return _halaman(berikut, f"Terlalu banyak percobaan. Coba lagi dalam {sisa} detik", 429)
    akun = current_app.config["CRM"].get("akun_web") or {}
    nama, sandi = request.form.get("username", "").strip(), request.form.get("password", "")
    if nama == akun.get("username") and akun.get("password_hash") and check_password_hash(akun["password_hash"], sandi):
        _gagal.pop(ip, None)
        session.clear()
        session["staf"] = nama
        session.permanent = False
        return redirect(_aman(berikut))
    n += 1
    _gagal[ip] = (0, time.time() + KUNCI_DETIK) if n >= BATAS_GAGAL else (n, 0)
    return _halaman(berikut, "Username atau password salah", 401)


@bp.post("/keluar")
def keluar():
    session.clear()
    return redirect(url_for("masuk.halaman"))
