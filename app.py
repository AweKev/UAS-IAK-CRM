"""Titik masuk server CRM. Jalankan: python app.py (port dari config.json, default 5101)."""
import json
import secrets
import time
from pathlib import Path

from flask import Flask, jsonify, request

from crm import api, db, masuk, web

AKAR = Path(__file__).parent


def muat_config():
    p = AKAR / "config.json"
    if not p.exists():
        p = AKAR / "config.contoh.json"
    cfg = json.loads(p.read_text(encoding="utf-8"))
    cfg["_path"] = str(p)  # dipakai login staf untuk menyimpan hash password ke config.json
    return cfg


def create_app(config=None):
    app = Flask(__name__, template_folder="crm/templates", static_folder="crm/static")
    app.config["CRM"] = config or muat_config()
    app.config["DB_PATH"] = app.config["CRM"].get("db_path") or str(AKAR / "crm.db")
    conn = db.koneksi(app.config["DB_PATH"])
    db.init_db(conn, app.config["CRM"])  # isi data awal bila kosong (KF-02)
    conn.close()

    @app.get("/v1/health")
    def health():
        return jsonify({"status": "ok", "sistem": "crm", "waktu": time.strftime("%Y-%m-%dT%H:%M:%S")})

    # sesi login staf ditandatangani kunci ini; kosong = kunci acak per proses (login ulang setelah restart)
    app.secret_key = app.config["CRM"].get("secret_key") or secrets.token_hex(32)
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"  # form POST /ui dari situs lain tidak membawa sesi (CSRF)
    masuk.siapkan_akun(app.config["CRM"])

    def galat_json(kode, pesan):
        """Rute /v1 dan /oauth yang tidak ada tetap dijawab {"error"} sesuai kontrak, bukan halaman HTML."""
        def tangani(e):
            if request.path.startswith(("/v1/", "/oauth/")):
                return jsonify({"error": pesan}), kode
            return e
        app.register_error_handler(kode, tangani)

    galat_json(404, "Endpoint tidak ditemukan")
    galat_json(405, "Metode tidak diizinkan untuk endpoint ini")
    app.register_blueprint(api.bp)
    app.register_blueprint(web.bp)
    app.register_blueprint(masuk.bp)
    return app


if __name__ == "__main__":
    cfg = muat_config()
    create_app(cfg).run(port=cfg.get("port", 5101), debug=True, threaded=True)
