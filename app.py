"""Titik masuk server CRM. Jalankan: python app.py (port dari config.json, default 5101)."""
import json
import time
from pathlib import Path

from flask import Flask, jsonify

AKAR = Path(__file__).parent


def muat_config():
    p = AKAR / "config.json"
    if not p.exists():
        p = AKAR / "config.contoh.json"
    return json.loads(p.read_text(encoding="utf-8"))


def create_app(config=None):
    app = Flask(__name__, template_folder="crm/templates", static_folder="crm/static")
    app.config["CRM"] = config or muat_config()

    @app.get("/v1/health")
    def health():
        return jsonify({"status": "ok", "sistem": "crm", "waktu": time.strftime("%Y-%m-%dT%H:%M:%S")})

    # TODO (Kevin): daftarkan blueprint API -> crm/api.py
    # TODO (Teman): daftarkan blueprint web -> crm/web.py
    return app


if __name__ == "__main__":
    cfg = muat_config()
    create_app(cfg).run(port=cfg.get("port", 5101), debug=True, threaded=True)
