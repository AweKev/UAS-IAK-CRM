"""Titik masuk server CRM. Jalankan: python app.py (port dari config.json, default 5101)."""
import json
import time
from pathlib import Path

from flask import Flask, jsonify, redirect

from crm import api, db, web

AKAR = Path(__file__).parent


def muat_config():
    p = AKAR / "config.json"
    if not p.exists():
        p = AKAR / "config.contoh.json"
    return json.loads(p.read_text(encoding="utf-8"))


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

    app.secret_key = app.config["CRM"].get("secret_key", "crm-demo-tidak-rahasia")
    app.register_blueprint(api.bp)
    app.register_blueprint(web.bp)

    @app.get("/")
    def beranda():
        return redirect("/ui/")
    return app


if __name__ == "__main__":
    cfg = muat_config()
    create_app(cfg).run(port=cfg.get("port", 5101), debug=True, threaded=True)
