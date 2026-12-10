"""Endpoint REST CRM untuk sistem lain (kontrak bersama: /v1, token Bearer 15 menit, error {"error": "..."}).

POST /oauth/token                   token (200, 400, 401)
GET  /v1/health                     di app.py, tanpa token
PUT  /v1/langganan/{id}/status      hanya client keuangan: aktif atau ditangguhkan, idempoten (200, 400, 401, 404)
GET  /v1/pelanggan/{id}             nama dan kontak pelanggan (200, 401, 404)
POST /v1/demo/reset                 hanya client 'demo' (200, 401)
Setiap panggilan masuk dicatat ke log_api (arah 'masuk') untuk panel Log API.
"""
import time

from flask import Blueprint, current_app, g, jsonify, request

from crm import auth, db

bp = Blueprint("api", __name__)

STATUS_DARI_KEUANGAN = ("aktif", "ditangguhkan")


def ambil_db():
    if "db" not in g:
        g.db = db.koneksi(current_app.config["DB_PATH"])
    return g.db


@bp.teardown_app_request
def tutup_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def galat(kode, pesan, **tambahan):
    return jsonify({"error": pesan, **tambahan}), kode


@bp.before_request
def periksa_token():
    g.mulai = time.perf_counter()
    g.mitra = None
    if request.path == "/oauth/token":
        return None
    mitra, alasan = auth.mitra_dari_token(ambil_db(), request.headers.get("Authorization"))
    if mitra is None:
        return galat(401, alasan)
    g.mitra = mitra
    return None


@bp.after_request
def catat_panggilan_masuk(resp):
    # Hanya rute milik blueprint ini (request.endpoint diawali "api.").
    if (request.endpoint or "").startswith("api."):
        sukses = resp.status_code < 400
        alasan = None if sukses else (resp.get_json(silent=True) or {}).get("error")
        ms = int((time.perf_counter() - g.get("mulai", time.perf_counter())) * 1000)
        conn = ambil_db()
        conn.execute(
            "INSERT INTO log_api (waktu, arah, mitra, endpoint, status_code, hasil, alasan_error, durasi_ms) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (time.strftime("%Y-%m-%dT%H:%M:%S"), "masuk", g.get("mitra"),
             f"{request.method} {request.path}", resp.status_code, "sukses" if sukses else "gagal", alasan, ms))
        conn.commit()
    return resp


@bp.post("/oauth/token")
def token():
    isi = request.get_json(silent=True)
    if not isinstance(isi, dict):
        isi = request.form.to_dict()
    cid, secret = isi.get("client_id"), isi.get("client_secret")
    if not cid or not secret:
        return galat(400, "client_id dan client_secret wajib diisi")
    hasil = auth.terbitkan_token(ambil_db(), str(cid), str(secret))
    if hasil is None:
        return galat(401, "client_id atau client_secret salah")
    return jsonify(hasil), 200


@bp.put("/v1/langganan/<langganan_id>/status")
def ubah_status_langganan(langganan_id):
    if g.mitra != "keuangan":
        return galat(401, "Hanya client keuangan yang boleh mengubah status langganan")
    isi = request.get_json(silent=True)
    if not isinstance(isi, dict):
        return galat(400, "Isi harus berupa JSON")
    status = isi.get("status")
    if status not in STATUS_DARI_KEUANGAN:
        return galat(400, f"status harus salah satu dari: {', '.join(STATUS_DARI_KEUANGAN)}")
    salah = [k for k in ("invoice_id", "dibayar_pada", "alasan") if isi.get(k) is not None and not isinstance(isi[k], str)]
    if salah:
        return galat(400, f"{', '.join(salah)} harus berupa teks")
    conn = ambil_db()
    row = conn.execute("SELECT * FROM langganan WHERE langganan_id=?", (langganan_id,)).fetchone()
    if row is None:
        return galat(404, f"Langganan {langganan_id} tidak ditemukan")
    if row["status"] == "berhenti":
        return galat(400, f"Langganan {langganan_id} sudah berhenti, status tidak bisa diubah")
    invoice_id = isi.get("invoice_id") or row["invoice_id"]
    with conn:  # idempoten: kiriman ulang dengan isi sama menghasilkan keadaan yang sama
        conn.execute("UPDATE langganan SET status=?, invoice_id=?, dibayar_pada=?, alasan_status=? "
                     "WHERE langganan_id=?",
                     (status, invoice_id,
                      (isi.get("dibayar_pada") or row["dibayar_pada"]) if status == "aktif" else row["dibayar_pada"],
                      isi.get("alasan") if status == "ditangguhkan" else None, langganan_id))
    return jsonify({"langganan_id": langganan_id, "status": status, "invoice_id": invoice_id}), 200


@bp.get("/v1/pelanggan/<pelanggan_id>")
def ambil_pelanggan(pelanggan_id):
    row = ambil_db().execute(
        "SELECT pelanggan_id, nama, email, kota, negara, status FROM pelanggan WHERE pelanggan_id=?",
        (pelanggan_id,)).fetchone()
    if row is None:
        return galat(404, f"Pelanggan {pelanggan_id} tidak ditemukan")
    return jsonify(dict(row)), 200


@bp.post("/v1/demo/reset")
def reset_demo():
    if g.mitra != "demo":
        return galat(401, "Hanya client demo yang boleh mereset data")
    db.reset_demo(ambil_db(), current_app.config["CRM"])
    return jsonify({"status": "ok", "pesan": "Data demo dikembalikan ke kondisi awal"}), 200
