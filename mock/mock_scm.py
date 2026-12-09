"""Server tiruan SCM untuk menguji CRM tanpa menunggu kelompok SCM.

Meniru format kode SCM saat ini (nettaaass/scm_spotify-2): token statis, respons dibungkus
{"status","pesan","data"}, field id_lagu, rekap {"id_rekap","periode","items"} yang ditolak bila
lagu + periode + negara sudah pernah direkap. Data dari mock/scm_seed.json (salinan seed bersama).

Jalankan:  python mock/mock_scm.py            -> http://127.0.0.1:5000 , token: mock-scm-token
Isi config.json CRM: "scm": {"base_url": "http://127.0.0.1:5000", "api_token": "mock-scm-token"}
Matikan (Ctrl+C) untuk menguji Kirim ulang.
"""
import json
import os
from datetime import date, timedelta
from pathlib import Path

from flask import Flask, jsonify, request

SEED = json.loads((Path(__file__).parent / "scm_seed.json").read_text(encoding="utf-8"))
TOKEN = os.environ.get("MOCK_SCM_TOKEN", "mock-scm-token")
app = Flask(__name__)
rekap_tercatat = {}  # (periode, id_lagu, negara) -> jumlah


def ok(data, pesan="Berhasil", code=200):
    return jsonify({"status": "sukses", "pesan": pesan, "data": data}), code


def err(pesan, code, detail=None):
    body = {"status": "error", "kode": code, "pesan": pesan}
    if detail is not None:
        body["detail"] = detail
    return jsonify(body), code


def lisensi(lic_id):
    lic = next(x for x in SEED["kontrak_lisensi"] if x["lisensi_id"] == lic_id)
    berakhir = date.fromisoformat(lic["berakhir"])
    if "berakhir_relatif_hari" in lic:  # sama seperti aturan seed: relatif terhadap hari ini
        berakhir = date.today() + timedelta(days=lic["berakhir_relatif_hari"])
    return lic, berakhir


def cek(lagu, negara):
    lic, berakhir = lisensi(lagu["lisensi_id"])
    hasil = {"id_lagu": lagu["konten_id"], "judul": lagu["judul"], "artis": lagu["artis"],
             "id_pemasok": lagu["pemasok_id"], "negara": negara, "tersedia": False, "alasan": ""}
    if berakhir < date.today():
        hasil["alasan"] = f"Kontrak lisensi {lic['lisensi_id']} sudah habis ({berakhir.isoformat()})"
    elif negara not in lic["wilayah"]:
        hasil["alasan"] = f"Kontrak {lic['lisensi_id']} hanya berlaku di {', '.join(lic['wilayah'])}"
    else:
        hasil.update(tersedia=True, alasan="Kontrak lisensi berlaku untuk wilayah ini")
    return hasil


@app.before_request
def cek_token():
    if request.path == "/v1/health":
        return None
    h = request.headers.get("Authorization", "")
    tok = h[7:].strip() if h.lower().startswith("bearer ") else request.headers.get("X-API-Key", "")
    if tok != TOKEN:
        return err("Token API tidak valid", 401)
    return None


@app.get("/v1/health")
def health():
    return ok({"sistem": "SCM (mock)"}, "SCM server aktif")


@app.get("/v1/konten")
def konten():
    negara = request.args.get("negara", "ID").upper()
    data = []
    for lagu in SEED["konten"]:
        c = cek(lagu, negara)
        data.append({"id_lagu": c["id_lagu"], "judul": c["judul"], "artis": c["artis"], "id_pemasok": c["id_pemasok"],
                     "tersedia": c["tersedia"], "keterangan": c["alasan"]})
    return ok(data, f"Katalog lagu untuk negara {negara}")


@app.get("/v1/konten/<kid>/ketersediaan")
def ketersediaan(kid):
    lagu = next((x for x in SEED["konten"] if x["konten_id"] == kid), None)
    if lagu is None:
        return err(f"Lagu {kid} tidak ditemukan", 404)
    return ok(cek(lagu, request.args.get("negara", "ID").upper()))


@app.post("/v1/pemutaran/rekap")
def rekap():
    body = request.get_json(silent=True) or {}
    periode, items = body.get("periode"), body.get("items") or []
    if not periode or not items:
        return err("Field 'periode' dan 'items' wajib diisi", 422)
    diterima, ditolak = [], []
    for it in items:
        kunci = (periode, it.get("id_lagu"), it.get("negara", "ID"))
        if kunci in rekap_tercatat:
            ditolak.append({**it, "kode": "DUPLIKAT", "alasan": "sudah pernah diterima"})
        else:
            rekap_tercatat[kunci] = it.get("jumlah_pemutaran")
            diterima.append(it)
    data = {"periode": periode, "diterima": diterima, "ditolak": ditolak, "jumlah_diterima": len(diterima)}
    if diterima:
        return ok(data, "Rekap pemutaran diterima dan royalti dihitung", 201)
    return err("Seluruh item rekap sudah pernah diterima (duplikat)", 409, data)


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", 5000)))
