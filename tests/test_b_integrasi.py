"""Tes bagian B (klien keluar + layanan) dengan mitra palsu. Jalankan: python -m pytest -q"""
import json
import random

import pytest
import requests

from b_bantu import CFG, MitraPalsu, Resp, db_seed
from crm.layanan import antrean, kampanye, katalog, pelanggan, tiket

KATALOG_SCM = [
    {"id_lagu": "TRK-0001", "judul": "Senja di Kota", "tersedia": True, "keterangan": "Kontrak berlaku"},
    {"id_lagu": "TRK-0002", "judul": "Hujan Bulan Juni", "tersedia": True, "keterangan": "Kontrak berlaku"},
    {"id_lagu": "TRK-0017", "judul": "X", "tersedia": False, "keterangan": "Kontrak lisensi sudah habis"},
]


def bungkus_scm(data, status=200, pesan="ok"):
    return Resp(status, {"status": "sukses" if status < 400 else "error", "pesan": pesan, "data": data})


@pytest.fixture
def conn():
    c = db_seed()
    yield c
    c.close()


def keuangan_normal(metode, url, body, headers):
    if url.endswith("/v1/invoice"):
        return Resp(201, {"invoice_id": "INV-2026-0001", "status": "belum_bayar"})
    raise AssertionError(url)


# ---------------------------------------------------------------- langganan dan invoice
def test_free_langsung_aktif_tanpa_panggilan(conn, monkeypatch):
    m = MitraPalsu(keuangan_normal).pasang(monkeypatch)
    r = pelanggan.daftar_langganan(conn, CFG, "Uji", "uji@contoh.id", "Surabaya", "PLAN-FREE")
    assert r["ok"] and r["data"]["pelanggan_id"] == "CUST-0031" and r["data"]["status"] == "aktif"
    assert m.panggilan == []


def test_daftar_berbayar_kirim_invoice(conn, monkeypatch):
    m = MitraPalsu(keuangan_normal).pasang(monkeypatch)
    r = pelanggan.daftar_langganan(conn, CFG, "Rina Ayu", "rina.ayu@contoh.id", "Surabaya", "PLAN-FAM")
    assert r["ok"], r
    body = m.panggilan[0]["json"]
    assert body["ref"] == "SUB-0031-2026-12" and body["jumlah"] == 86990 and body["nama_pelanggan"] == "Rina Ayu"
    assert set(body) == {"ref", "langganan_id", "pelanggan_id", "nama_pelanggan", "paket_id", "periode", "jumlah",
                         "jatuh_tempo"}
    assert m.panggilan[0]["headers"]["Authorization"] == "Bearer tok1"
    assert m.panggilan[0]["headers"]["ngrok-skip-browser-warning"] == "true"
    row = conn.execute("SELECT status, invoice_id FROM langganan WHERE langganan_id='SUB-0031'").fetchone()
    assert tuple(row) == ("menunggu_bayar", "INV-2026-0001")
    log = conn.execute("SELECT arah, mitra, endpoint, status_code, hasil FROM log_api").fetchone()
    assert tuple(log) == ("keluar", "keuangan", "POST /v1/invoice", 201, "sukses")


def test_keuangan_mati_masuk_antrean_lalu_kirim_ulang(conn, monkeypatch):
    hidup = {"v": False}

    def h(metode, url, body, headers):
        if not hidup["v"]:
            raise requests.ConnectionError("refused")
        return keuangan_normal(metode, url, body, headers)

    MitraPalsu(h).pasang(monkeypatch)
    r = pelanggan.daftar_langganan(conn, CFG, "Rina Ayu", "rina.ayu@contoh.id", "Surabaya", "PLAN-FAM")
    assert not r["ok"] and "antrean" in r["pesan"]
    # data CRM tetap tersimpan
    assert conn.execute("SELECT status FROM langganan WHERE langganan_id='SUB-0031'").fetchone()[0] == "menunggu_bayar"
    q = antrean.daftar_antrean(conn)["data"]
    assert len(q) == 1 and q[0]["status"] == "gagal" and q[0]["ref"] == "SUB-0031-2026-12"
    assert conn.execute("SELECT status_code, hasil FROM log_api").fetchone()[0] == 502

    hidup["v"] = True
    k = antrean.kirim_ulang(conn, CFG, q[0]["id"])
    assert k["ok"], k
    assert conn.execute("SELECT invoice_id FROM langganan WHERE langganan_id='SUB-0031'").fetchone()[0] == "INV-2026-0001"
    assert antrean.daftar_antrean(conn)["data"] == []
    assert antrean.kirim_ulang(conn, CFG, q[0]["id"])["ok"] is False  # sudah terkirim


def test_409_dianggap_sukses(conn, monkeypatch):
    MitraPalsu(lambda *a: Resp(409, {"error": "ref sudah tercatat", "invoice_id": "INV-2026-0007"})).pasang(monkeypatch)
    r = pelanggan.kirim_invoice(conn, CFG, "SUB-0001")
    assert r["ok"] and r["data"]["status_kirim"] == "sudah_tercatat" and r["data"]["invoice_id"] == "INV-2026-0007"


def test_401_minta_token_baru_dan_ulangi_sekali(conn, monkeypatch):
    urutan = [Resp(401, {"error": "Token kedaluwarsa"}), Resp(201, {"invoice_id": "INV-2026-0002"})]
    m = MitraPalsu(lambda *a: urutan.pop(0)).pasang(monkeypatch)
    r = pelanggan.kirim_invoice(conn, CFG, "SUB-0001")
    assert r["ok"] and m.token_diminta == 2
    assert m.panggilan[1]["headers"]["Authorization"] == "Bearer tok2"


def test_secret_salah_tidak_crash(conn, monkeypatch):
    m = MitraPalsu(keuangan_normal).pasang(monkeypatch)
    m.token_ditolak = True
    r = pelanggan.kirim_invoice(conn, CFG, "SUB-0001")
    assert not r["ok"] and "secret" in r["pesan"]


def test_400_tidak_masuk_antrean(conn, monkeypatch):
    MitraPalsu(lambda *a: Resp(400, {"error": "jumlah harus bilangan bulat"})).pasang(monkeypatch)
    r = pelanggan.kirim_invoice(conn, CFG, "SUB-0001")
    assert not r["ok"] and r["pesan"] == "jumlah harus bilangan bulat"
    assert antrean.daftar_antrean(conn)["data"] == []


def test_tagihan_bulanan_total_1099800(conn, monkeypatch):
    sudah = set()

    def h(metode, url, body, headers):
        if body["ref"] in sudah:
            return Resp(409, {"error": "duplikat", "invoice_id": "INV-lama"})
        sudah.add(body["ref"])
        return Resp(201, {"invoice_id": f"INV-2026-{len(sudah):04d}"})

    MitraPalsu(h).pasang(monkeypatch)
    pelanggan.daftar_langganan(conn, CFG, "Rina Ayu", "rina.ayu@contoh.id", "Surabaya", "PLAN-FAM")
    conn.execute("UPDATE langganan SET status='aktif' WHERE langganan_id='SUB-0031'")  # Keuangan sudah PUT aktif
    r = pelanggan.kirim_tagihan_bulanan(conn, CFG)
    d = r["data"]
    assert r["ok"] and d["terkirim"] == 19 and d["sudah_tercatat"] == 1 and d["gagal"] == 0
    assert d["total_jumlah"] == 1_099_800


# ---------------------------------------------------------------- katalog, putar, rekap
def scm_handler(rekap_diterima):
    def h(metode, url, body, headers):
        assert headers["X-API-Key"] == "t-scm" and headers["Authorization"] == "Bearer t-scm"
        if "/ketersediaan" in url:
            kid = url.split("/v1/konten/")[1].split("/")[0]
            lagu = next((x for x in KATALOG_SCM if x["id_lagu"] == kid), None)
            if lagu is None:
                return Resp(404, {"status": "error", "kode": 404, "pesan": f"Lagu {kid} tidak ditemukan"})
            return bungkus_scm({**lagu, "alasan": lagu["keterangan"]})
        if "/v1/konten" in url:
            return bungkus_scm(KATALOG_SCM)
        if url.endswith("/v1/pemutaran/rekap"):
            rekap_diterima.append(body)
            return bungkus_scm({"diterima": [{"id_royalti": "ROY-0001"}], "ditolak": [], "jumlah_diterima": 1}, 201)
        raise AssertionError(url)
    return h


def test_katalog_adapter_scm(conn, monkeypatch):
    MitraPalsu(scm_handler([])).pasang(monkeypatch)
    r = katalog.ambil_katalog(conn, CFG)
    assert r["ok"] and r["data"][2] == {"konten_id": "TRK-0017", "judul": "X", "artis": None, "nama_pemasok": None,
                                        "tersedia": False, "alasan": "Kontrak lisensi sudah habis"}


def test_putar_tersedia_dan_ditolak_lalu_rekap(conn, monkeypatch):
    diterima = []
    MitraPalsu(scm_handler(diterima)).pasang(monkeypatch)
    assert katalog.putar(conn, CFG, "TRK-0001", "CUST-0001")["ok"]
    assert katalog.putar(conn, CFG, "TRK-0001")["ok"]
    tolak = katalog.putar(conn, CFG, "TRK-0017")
    assert not tolak["ok"] and "habis" in tolak["pesan"]
    conn.execute("UPDATE langganan SET status='berhenti' WHERE pelanggan_id='CUST-0002'")
    assert not katalog.putar(conn, CFG, "TRK-0001", "CUST-0002")["ok"]  # langganan berhenti
    assert "tidak ditemukan" in katalog.putar(conn, CFG, "TRK-0099")["pesan"]
    rk = katalog.rekap_putar(conn, CFG)["data"]
    assert rk["status"] == "draf" and rk["items"] == [{"konten_id": "TRK-0001", "jumlah_putar": 2}]
    assert antrean.daftar_antrean(conn)["data"] == []  # draf tidak muncul di antrean Kirim ulang
    k = katalog.kirim_rekap(conn, CFG)
    assert k["ok"], k
    assert diterima == [{"id_rekap": "REKAP-2026-12-ID", "periode": "2026-12",
                         "items": [{"id_lagu": "TRK-0001", "negara": "ID", "jumlah_pemutaran": 2}]}]
    assert katalog.rekap_putar(conn, CFG)["data"]["status"] == "terkirim"
    assert not katalog.kirim_rekap(conn, CFG)["ok"]  # tidak ada draf baru


def test_rekap_scm_mati_bisa_dikirim_ulang(conn, monkeypatch):
    hidup, diterima = {"v": True}, []
    normal = scm_handler(diterima)

    def h(metode, url, body, headers):
        if not hidup["v"]:
            raise requests.Timeout()
        return normal(metode, url, body, headers)

    MitraPalsu(h).pasang(monkeypatch)
    katalog.putar(conn, CFG, "TRK-0002")
    hidup["v"] = False
    assert not katalog.kirim_rekap(conn, CFG)["ok"]
    q = antrean.daftar_antrean(conn)["data"]
    assert len(q) == 1 and q[0]["ref"] == "REKAP-2026-12-ID"
    hidup["v"] = True
    assert antrean.kirim_ulang(conn, CFG, q[0]["id"])["ok"]
    assert diterima[0]["items"][0]["id_lagu"] == "TRK-0002"


def test_generate_dummy_hanya_lagu_tersedia(conn, monkeypatch):
    MitraPalsu(scm_handler([])).pasang(monkeypatch)
    r = katalog.generate_pemutaran_dummy(conn, CFG, acak=random.Random(1))
    assert r["ok"] and r["data"]["jumlah_pelanggan"] == 27
    assert 27 * 20 <= r["data"]["total_putar"] <= 27 * 80
    ids = {i["konten_id"] for i in katalog.rekap_putar(conn, CFG)["data"]["items"]}
    assert ids <= {"TRK-0001", "TRK-0002"}


# ---------------------------------------------------------------- tiket dan kampanye
def hrm_handler(metode, url, body, headers):
    if metode == "POST" and url.endswith("/v1/tugas"):
        return Resp(201, {"tugas_id": "TSK-0002", "karyawan_id": "EMP-013", "nama_karyawan": "Lukman Hakim",
                          "status": "baru"})
    if "/v1/tugas/" in url:
        return Resp(200, {"tugas_id": "TSK-0002", "status": "selesai", "karyawan_id": "EMP-013",
                          "nama_karyawan": "Lukman Hakim", "tenggat": "2026-12-04"})
    if "/v1/karyawan/" in url:
        return Resp(200, {"karyawan_id": "EMP-013", "nama": "Lukman Hakim", "divisi": "SUP"})
    raise AssertionError(url)


def test_eskalasi_tiket_sekali(conn, monkeypatch):
    m = MitraPalsu(hrm_handler).pasang(monkeypatch)
    b = tiket.buat_tiket(conn, "CUST-0010", "Lagu tidak bisa diputar", "tinggi")
    tid = b["data"]["tiket_id"]
    assert tid == "TIK-0004"
    r = tiket.eskalasi(conn, CFG, tid)
    assert r["ok"] and "Lukman Hakim" in r["pesan"]
    body = m.panggilan[0]["json"]
    assert body["ref"] == "TIK-0004" and body["dari"] == "crm" and body["divisi"] == "SUP"
    row = conn.execute("SELECT status, tugas_id, karyawan_id FROM tiket WHERE tiket_id=?", (tid,)).fetchone()
    assert tuple(row) == ("ditangani", "TSK-0002", "EMP-013")
    assert not tiket.eskalasi(conn, CFG, tid)["ok"]  # hanya sekali
    assert [x["status_baru"] for x in tiket.riwayat(conn, tid)["data"]] == ["terbuka", "ditangani"]
    assert tiket.nama_karyawan(conn, CFG, "EMP-013")["pesan"] == "Lukman Hakim"
    assert tiket.tutup_tiket(conn, CFG, tid)["ok"]


def test_eskalasi_409_ambil_karyawan_dari_get_tugas(conn, monkeypatch):
    def h(metode, url, body, headers):
        if metode == "POST":
            return Resp(409, {"error": "sudah tercatat sebagai TSK-0002", "tugas_id": "TSK-0002"})
        return hrm_handler(metode, url, body, headers)

    MitraPalsu(h).pasang(monkeypatch)
    r = tiket.eskalasi(conn, CFG, "TIK-0002")
    assert r["ok"] and r["data"]["karyawan_id"] == "EMP-013"


def test_tutup_tiket_menunggu_tugas_selesai(conn, monkeypatch):
    def h(metode, url, body, headers):
        r = hrm_handler(metode, url, body, headers)
        if "/v1/tugas/" in url:
            r._body["status"] = "dikerjakan"
        return r

    MitraPalsu(h).pasang(monkeypatch)
    tiket.eskalasi(conn, CFG, "TIK-0003")
    assert not tiket.tutup_tiket(conn, CFG, "TIK-0003")["ok"]


def test_kampanye_ke_mkt(conn, monkeypatch):
    m = MitraPalsu(hrm_handler).pasang(monkeypatch)
    assert not kampanye.kirim_kampanye(conn, CFG, "CMP-001")["ok"]  # sasaran belum dihitung
    conn.execute("UPDATE kampanye SET jumlah_sasaran=6 WHERE kampanye_id='CMP-001'")
    r = kampanye.kirim_kampanye(conn, CFG, "CMP-001")
    assert r["ok"]
    body = m.panggilan[0]["json"]
    assert body["divisi"] == "MKT" and body["ref"] == "CMP-001" and "6 pelanggan" in body["judul"]
    assert not kampanye.kirim_kampanye(conn, CFG, "CMP-001")["ok"]


def test_status_koneksi(monkeypatch):
    def h(metode, url, body, headers):
        if "scm" in url:
            raise requests.ConnectionError()
        return Resp(200, {"status": "ok"})

    MitraPalsu(h).pasang(monkeypatch)
    r = antrean.status_koneksi(CFG)
    assert [d["online"] for d in r["data"]] == [False, True, True]


def test_config_mitra_kosong(conn, monkeypatch):
    MitraPalsu(keuangan_normal).pasang(monkeypatch)
    cfg = json.loads(json.dumps(CFG))
    cfg["mitra"]["keuangan"]["base_url"] = ""
    r = pelanggan.kirim_invoice(conn, cfg, "SUB-0001")
    assert not r["ok"] and "config.json" in r["pesan"]
