"""Tes bagian A: API masuk (token, status langganan, pelanggan, reset), segmentasi, dan SLA."""
import pytest

from app import create_app
from crm import db, fitur_segmentasi as seg, fitur_sla as sla

CFG = {"port": 5101, "client_id_sendiri": "crm", "periode_demo": "2026-12",
       "klien_masuk": {"keuangan": "s-keu", "demo": "s-demo"}, "mitra": {}}
ACUAN = "2026-12-09"


@pytest.fixture
def app(tmp_path):
    return create_app({**CFG, "db_path": str(tmp_path / "crm.db")})


@pytest.fixture
def klien(app):
    return app.test_client()


def token(klien, cid="keuangan", secret="s-keu"):
    r = klien.post("/oauth/token", json={"client_id": cid, "client_secret": secret})
    return r.get_json()["access_token"]


def auth(klien, cid="keuangan", secret="s-keu"):
    return {"Authorization": f"Bearer {token(klien, cid, secret)}"}


def conn_app(app):
    return db.koneksi(app.config["DB_PATH"])


# ---- token dan keamanan ----
def test_health_tanpa_token(klien):
    assert klien.get("/v1/health").status_code == 200


def test_token_sah(klien):
    r = klien.post("/oauth/token", json={"client_id": "keuangan", "client_secret": "s-keu"})
    assert r.status_code == 200
    b = r.get_json()
    assert b["token_type"] == "Bearer" and b["expires_in"] == 900 and b["access_token"]


def test_token_salah_401_dan_kosong_400(klien):
    assert klien.post("/oauth/token", json={"client_id": "keuangan", "client_secret": "x"}).status_code == 401
    assert klien.post("/oauth/token", json={"client_id": "tidak-ada", "client_secret": "x"}).status_code == 401
    assert klien.post("/oauth/token", json={"client_id": "keuangan"}).status_code == 400


def test_v1_tanpa_token_ditolak(klien):
    for r in (klien.get("/v1/pelanggan/CUST-0001"), klien.put("/v1/langganan/SUB-0001/status", json={}),
              klien.post("/v1/demo/reset")):
        assert r.status_code == 401 and "error" in r.get_json()


def test_token_kedaluwarsa_ditolak(app, klien):
    h = auth(klien)
    c = conn_app(app)
    c.execute("UPDATE token SET kedaluwarsa='2020-01-01T00:00:00'")
    c.commit()
    assert klien.get("/v1/pelanggan/CUST-0001", headers=h).status_code == 401


# ---- status langganan (KF-05) ----
def test_status_aktif_idempoten(app, klien):
    h = auth(klien)
    isi = {"status": "aktif", "invoice_id": "INV-2026-0001", "dibayar_pada": "2026-12-10"}
    r1 = klien.put("/v1/langganan/SUB-0001/status", json=isi, headers=h)
    r2 = klien.put("/v1/langganan/SUB-0001/status", json=isi, headers=h)
    assert r1.status_code == r2.status_code == 200
    assert r1.get_json() == r2.get_json() == {"langganan_id": "SUB-0001", "status": "aktif", "invoice_id": "INV-2026-0001"}
    row = conn_app(app).execute("SELECT status, invoice_id FROM langganan WHERE langganan_id='SUB-0001'").fetchone()
    assert tuple(row) == ("aktif", "INV-2026-0001")


def test_dibayar_pada_dan_alasan_tersimpan(app, klien):
    h = auth(klien)
    klien.put("/v1/langganan/SUB-0001/status", json={"status": "aktif", "invoice_id": "INV-1", "dibayar_pada": "2026-12-10"}, headers=h)
    c = conn_app(app)
    assert tuple(c.execute("SELECT dibayar_pada, alasan_status FROM langganan WHERE langganan_id='SUB-0001'").fetchone()) == ("2026-12-10", None)
    klien.put("/v1/langganan/SUB-0001/status", json={"status": "ditangguhkan", "alasan": "invoice lewat jatuh tempo"}, headers=h)
    assert tuple(c.execute("SELECT dibayar_pada, alasan_status FROM langganan WHERE langganan_id='SUB-0001'").fetchone()) == ("2026-12-10", "invoice lewat jatuh tempo")
    with klien.session_transaction() as s:  # halaman /ui butuh login staf
        s["staf"] = "staf"
    assert b"invoice lewat jatuh tempo" in klien.get("/ui/pelanggan").data


def test_database_lama_dimigrasi(tmp_path):
    c = db.koneksi(str(tmp_path / "lama.db"))
    db.init_db(c, CFG)
    for kolom in ("dibayar_pada", "alasan_status"):  # meniru database dari versi sebelum kolom ini ada
        c.execute(f"ALTER TABLE langganan DROP COLUMN {kolom}")
    db.init_db(c, CFG)
    assert {"dibayar_pada", "alasan_status"} <= {r[1] for r in c.execute("PRAGMA table_info(langganan)")}
    assert c.execute("SELECT COUNT(*) FROM pelanggan").fetchone()[0] == 27


def test_status_ditangguhkan(klien):
    r = klien.put("/v1/langganan/SUB-0001/status", headers=auth(klien),
                  json={"status": "ditangguhkan", "invoice_id": "INV-2026-0002", "alasan": "invoice lewat jatuh tempo"})
    assert r.status_code == 200 and r.get_json()["status"] == "ditangguhkan"


def test_status_hanya_untuk_keuangan(app, klien):
    r = klien.put("/v1/langganan/SUB-0001/status", json={"status": "aktif"}, headers=auth(klien, "demo", "s-demo"))
    assert r.status_code == 401 and "keuangan" in r.get_json()["error"]
    row = conn_app(app).execute("SELECT status FROM langganan WHERE langganan_id='SUB-0001'").fetchone()
    assert row[0] == "aktif"  # tidak berubah


def test_status_error(app, klien):
    h = auth(klien)
    c = conn_app(app)
    c.execute("UPDATE langganan SET status='berhenti' WHERE langganan_id='SUB-0002'")
    c.commit()
    assert klien.put("/v1/langganan/SUB-0001/status", json={"status": "bebas"}, headers=h).status_code == 400
    assert klien.put("/v1/langganan/SUB-0001/status", data="bukan json", headers=h).status_code == 400
    assert klien.put("/v1/langganan/SUB-9999/status", json={"status": "aktif"}, headers=h).status_code == 404
    assert klien.put("/v1/langganan/SUB-0002/status", json={"status": "aktif"}, headers=h).status_code == 400  # berhenti


# ---- pelanggan, reset, log ----
def test_ambil_pelanggan(klien):
    h = auth(klien)
    r = klien.get("/v1/pelanggan/CUST-0001", headers=h)
    assert r.status_code == 200 and r.get_json()["nama"] == "Andi Wijaya"
    assert klien.get("/v1/pelanggan/CUST-9999", headers=h).status_code == 404


def test_reset_hanya_demo_dan_mengembalikan_data(app, klien):
    klien.put("/v1/langganan/SUB-0001/status", json={"status": "ditangguhkan", "invoice_id": "INV-X"},
              headers=auth(klien))
    assert klien.post("/v1/demo/reset", headers=auth(klien)).status_code == 401
    r = klien.post("/v1/demo/reset", headers=auth(klien, "demo", "s-demo"))
    assert r.status_code == 200
    row = conn_app(app).execute("SELECT status, invoice_id FROM langganan WHERE langganan_id='SUB-0001'").fetchone()
    assert tuple(row) == ("aktif", None)
    # token lama hangus setelah reset, tapi client masih terdaftar
    assert klien.get("/v1/pelanggan/CUST-0001", headers=auth(klien)).status_code == 200


def test_panggilan_masuk_tercatat_di_log(app, klien):
    h = auth(klien)
    klien.get("/v1/pelanggan/CUST-9999", headers=h)
    klien.get("/v1/pelanggan/CUST-0001")
    rows = conn_app(app).execute("SELECT * FROM log_api WHERE arah='masuk' ORDER BY id").fetchall()
    assert [r["status_code"] for r in rows if "pelanggan" in r["endpoint"]] == [404, 401]
    assert rows[-1]["hasil"] == "gagal" and rows[-1]["alasan_error"]
    assert any(r["mitra"] == "keuangan" and r["endpoint"] == "GET /v1/pelanggan/CUST-9999" for r in rows)


def test_data_awal_sesuai_seed(app):
    c = conn_app(app)
    assert c.execute("SELECT COUNT(*) FROM pelanggan").fetchone()[0] == 27
    assert c.execute("SELECT COUNT(*) FROM langganan").fetchone()[0] == 27
    assert c.execute("SELECT prioritas FROM tiket WHERE tiket_id='TIK-0002'").fetchone()[0] == "tinggi"
    db.init_db(c, CFG)  # kedua kali tidak menggandakan
    assert c.execute("SELECT COUNT(*) FROM pelanggan").fetchone()[0] == 27


# ---- fitur A ----
def test_skor_sepertiga():
    semua = list(range(9))
    assert [seg.skor_sepertiga(v, semua) for v in semua] == [1, 1, 1, 2, 2, 2, 3, 3, 3]
    assert {seg.skor_sepertiga(0, [0] * 10)} == {3}


def test_segmentasi_aturan_berurutan():
    t = seg.tentukan_segmen
    assert t(10, 3, 1, 9, True, "PLAN-FREE") == "Baru"
    assert t(100, 3, 1, 6, False, "PLAN-IND") == "Berisiko berhenti"
    assert t(100, 3, 3, 7, True, "PLAN-IND") == "Berisiko berhenti"
    assert t(100, 3, 2, 7, False, "PLAN-STU") == "Berpotensi naik paket"
    assert t(100, 3, 3, 9, False, "PLAN-FAM") == "Setia"
    assert t(100, 2, 2, 6, False, "PLAN-IND") == "Reguler"


def test_segmentasi_data_seed(app):
    c = conn_app(app)
    data = seg.hitung_segmentasi(c, ACUAN)["data"]
    ids = {d["pelanggan_id"] for d in data}
    assert len(data) == 27 and not ids & {"CUST-0005", "CUST-0017", "CUST-0026"}  # berhenti/nonaktif tidak ikut
    assert all(3 <= d["skor_total"] <= 9 and d["segmen"] in seg.URUTAN_SEGMEN for d in data)
    per = {d["pelanggan_id"]: d for d in data}
    assert seg.ringkasan_segmen(c, "2026-11-20")["data"]["Baru"] == 1  # CUST-0029 daftar 2026-10-26
    assert per["CUST-0029"]["segmen"] != "Baru"                        # per 9 Des sudah lewat 30 hari
    assert per["CUST-0010"]["segmen"] == "Berisiko berhenti"   # punya tiket keluhan
    ring = seg.ringkasan_segmen(c, ACUAN)["data"]
    assert sum(ring.values()) == 27 and list(ring) == list(seg.URUTAN_SEGMEN)
    assert ring == {"Baru": 0, "Berisiko berhenti": 3, "Berpotensi naik paket": 2, "Setia": 10, "Reguler": 12}
    c.execute("UPDATE langganan SET status='ditangguhkan' WHERE langganan_id='SUB-0001'")
    per = {d["pelanggan_id"]: d for d in seg.hitung_segmentasi(c, ACUAN)["data"]}
    assert per["CUST-0001"]["segmen"] == "Berisiko berhenti"  # ditangguhkan Keuangan


def test_sasaran_dan_simpan_jumlah(app):
    c = conn_app(app)
    h = seg.sasaran_kampanye(c, "CMP-001", ACUAN)
    assert h["ok"] and all(d["paket_id"] in ("PLAN-FREE", "PLAN-STU") for d in h["data"])
    s = seg.simpan_jumlah_sasaran(c, "CMP-001", ACUAN)
    assert s["data"]["jumlah_sasaran"] == len(h["data"])
    assert c.execute("SELECT jumlah_sasaran FROM kampanye WHERE kampanye_id='CMP-001'").fetchone()[0] == len(h["data"])
    assert not seg.sasaran_kampanye(c, "CMP-999")["ok"]


# ---- fitur B ----
def test_tanda_sla():
    def t(status, tenggat):
        return {"status": status, "tenggat_sla": tenggat}
    assert sla.tanda_sla(t("terbuka", "2026-12-12"), ACUAN) == "dalam_sla"
    assert sla.tanda_sla(t("terbuka", "2026-12-10"), ACUAN) == "mendekati_tenggat"
    assert sla.tanda_sla(t("ditangani", "2026-12-09"), ACUAN) == "mendekati_tenggat"
    assert sla.tanda_sla(t("terbuka", "2026-12-08"), ACUAN) == "terlambat"
    assert sla.tanda_sla(t("selesai", "2026-12-01"), ACUAN) == "selesai"


def test_tiket_seed_dengan_sla(app):
    data = {t["tiket_id"]: t for t in sla.tiket_dengan_sla(conn_app(app), ACUAN)["data"]}
    assert data["TIK-0002"]["tenggat_sla"] == "2026-12-08" and data["TIK-0002"]["tanda_sla"] == "terlambat"
    assert data["TIK-0003"]["tenggat_sla"] == "2026-12-11" and data["TIK-0003"]["tanda_sla"] == "dalam_sla"
    assert data["TIK-0001"]["tanda_sla"] == "selesai" and not data["TIK-0001"]["bisa_eskalasi"]
    assert data["TIK-0002"]["bisa_eskalasi"]
