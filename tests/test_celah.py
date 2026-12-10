"""Tes celah: input aneh dari pemanggil dan respons mitra yang tidak sesuai kontrak tidak boleh membuat CRM error 500."""
import pytest

from app import create_app
from b_bantu import CFG as CFG_B, MitraPalsu, Resp, db_seed
from crm import db
from crm.layanan import katalog, kampanye, tiket

CFG = {"port": 5101, "client_id_sendiri": "crm", "periode_demo": "2026-12", "timeout_detik": 1,
       "klien_masuk": {"keuangan": "s-keu", "demo": "s-demo"}, "mitra": {}}


@pytest.fixture
def app(tmp_path):
    return create_app({**CFG, "db_path": str(tmp_path / "crm.db")})


@pytest.fixture
def klien(app):
    return app.test_client()


@pytest.fixture
def conn():
    c = db_seed()
    yield c
    c.close()


def auth(klien, cid="keuangan", secret="s-keu"):
    r = klien.post("/oauth/token", json={"client_id": cid, "client_secret": secret})
    return {"Authorization": f"Bearer {r.get_json()['access_token']}"}


# ---- API masuk ----
@pytest.mark.parametrize("isi", [{"status": "aktif", "invoice_id": {"x": 1}},
                                 {"status": "aktif", "dibayar_pada": [1, 2]},
                                 {"status": "ditangguhkan", "alasan": {"a": "b"}}])
def test_status_langganan_field_bukan_teks_400(klien, isi):
    r = klien.put("/v1/langganan/SUB-0001/status", json=isi, headers=auth(klien))
    assert r.status_code == 400 and "error" in r.get_json()


def test_v1_tidak_dikenal_dan_metode_salah_tetap_json(klien):
    h = auth(klien)
    r = klien.get("/v1/tidak-ada", headers=h)
    assert r.status_code == 404 and "error" in r.get_json()
    r = klien.get("/v1/langganan/SUB-0001/status", headers=h)
    assert r.status_code == 405 and "error" in r.get_json()


def test_secret_baru_di_config_berlaku_tanpa_reset(tmp_path):
    path = str(tmp_path / "crm.db")
    create_app({**CFG, "db_path": path})
    k = create_app({**CFG, "db_path": path, "klien_masuk": {"keuangan": "secret-baru", "hrm": "s-hrm"}}).test_client()
    assert k.post("/oauth/token", json={"client_id": "keuangan", "client_secret": "secret-baru"}).status_code == 200
    assert k.post("/oauth/token", json={"client_id": "hrm", "client_secret": "s-hrm"}).status_code == 200
    assert k.post("/oauth/token", json={"client_id": "keuangan", "client_secret": "s-keu"}).status_code == 401


def test_cookie_sesi_samesite(app):
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"


# ---- klien keluar: token mitra berbentuk aneh ----
@pytest.mark.parametrize("body", [["bukan", "dict"], {"token": "x"}, {"access_token": "t", "expires_in": "15 menit"}])
def test_token_mitra_aneh_tidak_crash(conn, monkeypatch, body):
    m = MitraPalsu(lambda *a: Resp(200, {"karyawan_id": "EMP-1", "nama": "A"})).pasang(monkeypatch)
    m._post_token = lambda *a, **k: Resp(200, body)
    monkeypatch.setattr("requests.post", m._post_token)
    h = tiket.nama_karyawan(conn, CFG_B, "EMP-1")
    assert h["ok"] in (True, False)


# ---- HRM menjawab dengan bentuk lain ----
@pytest.mark.parametrize("body", [{}, [], None])
def test_eskalasi_hrm_tanpa_tugas_id_tidak_crash(conn, monkeypatch, body):
    MitraPalsu(lambda *a: Resp(201, body)).pasang(monkeypatch)
    r = tiket.eskalasi(conn, CFG_B, "TIK-0002")
    assert r["ok"] is False and "tugas_id" in r["pesan"]
    conn.execute("UPDATE kampanye SET jumlah_sasaran=3 WHERE kampanye_id='CMP-001'")
    r = kampanye.kirim_kampanye(conn, CFG_B, "CMP-001")
    assert r["ok"] is False and "tugas_id" in r["pesan"]


@pytest.mark.parametrize("body", [[], None, "teks"])
def test_tugas_dan_karyawan_bukan_dict_tidak_crash(conn, monkeypatch, body):
    MitraPalsu(lambda *a: Resp(200, body)).pasang(monkeypatch)
    conn.execute("UPDATE tiket SET tugas_id='TSK-0001', karyawan_id='EMP-1' WHERE tiket_id='TIK-0002'")
    assert tiket.refresh_status_tugas(conn, CFG_B, "TIK-0002")["ok"] is False
    assert tiket.tutup_tiket(conn, CFG_B, "TIK-0002")["ok"] is False
    assert tiket.nama_karyawan(conn, CFG_B, "EMP-1")["ok"] is False


def test_tugas_hilang_setelah_hrm_reset_bisa_eskalasi_ulang(conn, monkeypatch):
    def hrm(metode, url, body, headers):
        if metode == "GET":
            return Resp(404, {"error": "Tugas TSK-0001 tidak ditemukan"})
        return Resp(201, {"tugas_id": "TSK-0002", "karyawan_id": "EMP-2", "nama_karyawan": "B"})
    MitraPalsu(hrm).pasang(monkeypatch)
    conn.execute("UPDATE tiket SET tugas_id='TSK-0001', karyawan_id='EMP-1', status='ditangani' WHERE tiket_id='TIK-0002'")
    r = tiket.refresh_status_tugas(conn, CFG_B, "TIK-0002")
    assert not r["ok"] and "eskalasi ulang" in r["pesan"]
    assert conn.execute("SELECT tugas_id FROM tiket WHERE tiket_id='TIK-0002'").fetchone()[0] is None
    assert tiket.eskalasi(conn, CFG_B, "TIK-0002")["data"]["tugas_id"] == "TSK-0002"


def test_tugas_milik_ref_lain_setelah_hrm_reset(conn, monkeypatch):
    MitraPalsu(lambda *a: Resp(200, {"tugas_id": "TSK-0001", "ref": "PO-9", "dari": "scm", "status": "selesai"})
               ).pasang(monkeypatch)
    conn.execute("UPDATE tiket SET tugas_id='TSK-0001', status='ditangani' WHERE tiket_id='TIK-0002'")
    assert tiket.tutup_tiket(conn, CFG_B, "TIK-0002")["ok"] is False
    assert conn.execute("SELECT tugas_id, status FROM tiket WHERE tiket_id='TIK-0002'").fetchone()[:] == (None, "ditangani")


def test_ngrok_404_tidak_menghapus_tugas(conn, monkeypatch):
    MitraPalsu(lambda *a: Resp(404, None)).pasang(monkeypatch)
    conn.execute("UPDATE tiket SET tugas_id='TSK-0001' WHERE tiket_id='TIK-0002'")
    assert tiket.refresh_status_tugas(conn, CFG_B, "TIK-0002")["ok"] is False
    assert conn.execute("SELECT tugas_id FROM tiket WHERE tiket_id='TIK-0002'").fetchone()[0] == "TSK-0001"


# ---- SCM katalog bentuk lain ----
@pytest.mark.parametrize("data", [{"lagu": []}, [None, "x", {"judul": "tanpa id"}]])
def test_katalog_bentuk_lain_tidak_merusak_halaman(conn, monkeypatch, data):
    MitraPalsu(lambda *a: Resp(200, {"status": "sukses", "pesan": "ok", "data": data})).pasang(monkeypatch)
    h = katalog.ambil_katalog(conn, CFG_B)
    assert all(x["konten_id"] for x in h["data"])


def test_halaman_katalog_dengan_lagu_tanpa_id(tmp_path, monkeypatch):
    from werkzeug.security import generate_password_hash
    cfg = {**CFG, "mitra": CFG_B["mitra"], "db_path": str(tmp_path / "crm.db"),
           "akun_web": {"username": "staf", "password_hash": generate_password_hash("x")}}
    MitraPalsu(lambda *a: Resp(200, [{"judul": "tanpa id", "tersedia": True}])).pasang(monkeypatch)
    k = create_app(cfg).test_client()
    with k.session_transaction() as s:
        s["staf"] = "staf"
    assert k.get("/ui/katalog").status_code == 200


def test_init_db_lama_tanpa_kolom_baru(tmp_path):
    import sqlite3
    path = tmp_path / "lama.db"
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE langganan (langganan_id TEXT PRIMARY KEY, pelanggan_id TEXT, paket_id TEXT, mulai TEXT, "
              "status TEXT, invoice_id TEXT)")
    c.commit()
    c.close()
    conn = db.init_db(db.koneksi(str(path)), CFG)
    kolom = {r[1] for r in conn.execute("PRAGMA table_info(langganan)")}
    assert {"dibayar_pada", "alasan_status"} <= kolom


# ---- Cek status kampanye di HRM ----
def test_cek_status_kampanye(conn, monkeypatch):
    MitraPalsu(lambda *a: Resp(200, {"tugas_id": "TSK-0003", "ref": "CMP-001", "status": "dikerjakan",
                                     "karyawan_id": "EMP-018", "nama_karyawan": "Qori"})).pasang(monkeypatch)
    assert not kampanye.cek_status(conn, CFG_B, "CMP-001")["ok"]  # belum dikirim
    conn.execute("UPDATE kampanye SET tugas_id='TSK-0003', karyawan_id='EMP-017' WHERE kampanye_id='CMP-001'")
    r = kampanye.cek_status(conn, CFG_B, "CMP-001")
    assert r["ok"] and r["data"]["status"] == "dikerjakan" and "Qori" in r["pesan"]
    assert conn.execute("SELECT karyawan_id FROM kampanye").fetchone()[0] == "EMP-018"


def test_cek_status_kampanye_tugas_hilang(conn, monkeypatch):
    MitraPalsu(lambda *a: Resp(404, {"error": "Tugas TSK-0003 tidak ditemukan"})).pasang(monkeypatch)
    conn.execute("UPDATE kampanye SET tugas_id='TSK-0003', jumlah_sasaran=3 WHERE kampanye_id='CMP-001'")
    assert "kirim ulang" in kampanye.cek_status(conn, CFG_B, "CMP-001")["pesan"]
    assert conn.execute("SELECT tugas_id FROM kampanye").fetchone()[0] is None


def test_tombol_cek_status_kampanye_di_halaman(tmp_path, monkeypatch):
    from werkzeug.security import generate_password_hash
    cfg = {**CFG, "mitra": CFG_B["mitra"], "db_path": str(tmp_path / "crm.db"),
           "akun_web": {"username": "staf", "password_hash": generate_password_hash("x")}}
    MitraPalsu(lambda *a: Resp(200, {"tugas_id": "TSK-0003", "ref": "CMP-001", "status": "selesai"})).pasang(monkeypatch)
    app = create_app(cfg)
    c = db.koneksi(cfg["db_path"])
    c.execute("UPDATE kampanye SET tugas_id='TSK-0003' WHERE kampanye_id='CMP-001'")
    c.commit()
    k = app.test_client()
    with k.session_transaction() as s:
        s["staf"] = "staf"
    assert b"Cek status" in k.get("/ui/segmentasi").data
    r = k.post("/ui/kampanye/CMP-001/status", follow_redirects=True)
    assert r.status_code == 200 and b"TSK-0003: selesai" in r.data


def test_tombol_kirim_ulang_semua(tmp_path, monkeypatch):
    import requests
    from werkzeug.security import generate_password_hash
    cfg = {**CFG, "mitra": CFG_B["mitra"], "db_path": str(tmp_path / "crm.db"),
           "akun_web": {"username": "staf", "password_hash": generate_password_hash("x")}}
    hidup = {"keu": False}

    def keuangan(metode, url, body, headers):
        if not hidup["keu"]:
            raise requests.ConnectionError()
        return Resp(201, {"invoice_id": "INV-" + body["langganan_id"]})
    MitraPalsu(keuangan).pasang(monkeypatch)
    k = create_app(cfg).test_client()
    with k.session_transaction() as s:
        s["staf"] = "staf"
    for lid in ("SUB-0001", "SUB-0003"):
        k.post(f"/ui/pelanggan/{lid}/invoice")
    assert b"Kirim ulang semua (2)" in k.get("/ui/log").data
    hidup["keu"] = True
    r = k.post("/ui/antrean/kirim-ulang-semua", follow_redirects=True)
    assert b"2 dari 2 berhasil" in r.data and b"Tidak ada panggilan yang gagal" in r.data


# ---- Issue #2: unduh PDF invoice dari Keuangan ----
def _pdf(status=200):
    r = Resp(status, None if status == 200 else {"error": "invoice INV-X tidak ditemukan"})
    r.content = b"%PDF-1.4 uji"
    return r


def test_unduh_pdf_invoice_klien(conn, monkeypatch):
    from crm import klien_keluar
    m = MitraPalsu(lambda metode, url, *a: _pdf() if url.endswith("/v1/invoice/INV-1/pdf") else _pdf(404))
    m.pasang(monkeypatch)
    assert klien_keluar.unduh(conn, CFG_B, "keuangan", "/v1/invoice/INV-1/pdf") == (b"%PDF-1.4 uji", None)
    isi, galat = klien_keluar.unduh(conn, CFG_B, "keuangan", "/v1/invoice/INV-X/pdf")
    assert isi is None and "404" in galat and "tidak ditemukan" in galat
    assert conn.execute("SELECT COUNT(*) FROM log_api WHERE endpoint LIKE 'GET /v1/invoice/%/pdf'").fetchone()[0] == 2


def test_unduh_pdf_keuangan_mati(conn, monkeypatch):
    import requests
    from crm import klien_keluar

    def mati(*a):
        raise requests.ConnectionError()
    MitraPalsu(mati).pasang(monkeypatch)
    isi, galat = klien_keluar.unduh(conn, CFG_B, "keuangan", "/v1/invoice/INV-1/pdf")
    assert isi is None and "tidak dapat dihubungi" in galat


def test_tombol_dan_rute_pdf_invoice(tmp_path, monkeypatch):
    from werkzeug.security import generate_password_hash
    cfg = {**CFG, "mitra": CFG_B["mitra"], "db_path": str(tmp_path / "crm.db"),
           "akun_web": {"username": "staf", "password_hash": generate_password_hash("x")}}
    MitraPalsu(lambda metode, url, *a: _pdf()).pasang(monkeypatch)
    app = create_app(cfg)
    c = db.koneksi(cfg["db_path"])
    c.execute("UPDATE langganan SET invoice_id='INV-2026-0001' WHERE langganan_id='SUB-0001'")
    c.commit()
    k = app.test_client()
    with k.session_transaction() as s:
        s["staf"] = "staf"
    url = "/ui/langganan/SUB-0001/invoice.pdf"
    for hal in ("/ui/pelanggan", "/ui/tutup-bulan"):
        assert url.encode() in k.get(hal).data
    r = k.get(url)
    assert r.status_code == 200 and r.mimetype == "application/pdf" and r.data.startswith(b"%PDF")
    assert "INV-2026-0001.pdf" in r.headers["Content-Disposition"] and "attachment" in r.headers["Content-Disposition"]
    assert "inline" in k.get(url + "?lihat=1").headers["Content-Disposition"]
    r = k.get("/ui/langganan/SUB-0003/invoice.pdf", follow_redirects=True)
    assert r.status_code == 200 and b"belum punya invoice" in r.data


# ---- ngrok mitra mati: 404 + header Ngrok-Error-Code harus masuk antrean, bukan dianggap ditolak ----
def _ngrok_mati():
    r = Resp(404, None)
    r.headers = {"ngrok-error-code": "ERR_NGROK_3200"}
    return r


def test_ngrok_offline_masuk_antrean(conn, monkeypatch):
    from crm import klien_keluar
    from crm.layanan import antrean, pelanggan
    hidup = {"keu": False}
    MitraPalsu(lambda metode, url, body, h: Resp(201, {"invoice_id": "INV-" + body["langganan_id"]})
               if hidup["keu"] else _ngrok_mati()).pasang(monkeypatch)
    r = pelanggan.kirim_tagihan_bulanan(conn, CFG_B)
    n = conn.execute("SELECT COUNT(*) FROM panggilan_keluar WHERE status='gagal'").fetchone()[0]
    assert r["data"]["gagal"] == n > 1 and "offline" in r["data"]["rincian"][0]["pesan"]
    assert klien_keluar.cek_health(CFG_B, "keuangan")["pesan"] == "offline (ngrok)"
    hidup["keu"] = True
    assert antrean.kirim_ulang_semua(conn, CFG_B)["ok"]


def test_token_ngrok_offline(conn, monkeypatch):
    from crm import klien_keluar
    m = MitraPalsu(lambda *a: Resp(200, {})).pasang(monkeypatch)
    monkeypatch.setattr("requests.post", lambda *a, **k: _ngrok_mati())
    h = klien_keluar.panggil(conn, CFG_B, "keuangan", "POST", "/v1/invoice", {"x": 1}, ref="R-1")
    assert not h.ok and h.antre_id and "offline" in h.error
    assert m.panggilan == []


# ---- Checklist tagihan di Tutup bulan ----
def test_checklist_kirim_tagihan_terpilih(tmp_path, monkeypatch):
    from werkzeug.security import generate_password_hash
    cfg = {**CFG, "mitra": CFG_B["mitra"], "db_path": str(tmp_path / "crm.db"),
           "akun_web": {"username": "staf", "password_hash": generate_password_hash("x")}}
    m = MitraPalsu(lambda metode, url, body, h: Resp(201, {"invoice_id": "INV-" + body["langganan_id"]})).pasang(monkeypatch)
    k = create_app(cfg).test_client()
    with k.session_transaction() as s:
        s["staf"] = "staf"
    assert b'name="pilih" value="SUB-0001"' in k.get("/ui/tutup-bulan").data
    r = k.post("/ui/tutup-bulan/kirim", data={"pilihan": "1", "pilih": ["SUB-0001", "SUB-0003", "SUB-0002"]},
               follow_redirects=True)  # SUB-0002 paket Free: diabaikan
    assert {p["json"]["langganan_id"] for p in m.panggilan} == {"SUB-0001", "SUB-0003"}
    assert b"2 terkirim" in r.data
    r = k.post("/ui/tutup-bulan/kirim", data={"pilihan": "1"}, follow_redirects=True)
    assert b"Pilih minimal satu" in r.data and len(m.panggilan) == 2


def test_tombol_saat_sesi_habis_kembali_ke_halaman_asal(app):
    r = app.test_client().post("/ui/kampanye/CMP-001/hitung", headers={"Referer": "http://x/ui/segmentasi"})
    assert r.status_code == 302 and r.headers["Location"].endswith("berikut=/ui/segmentasi")
    r = app.test_client().post("/ui/kampanye/CMP-001/hitung")
    assert r.headers["Location"].endswith("berikut=/ui/")
