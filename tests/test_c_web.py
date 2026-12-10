"""Tes tampilan web /ui: semua halaman terbuka dan aksi utama bekerja tanpa mitra (mitra mati = pesan jelas)."""
import pytest

from app import create_app

CFG = {"port": 5101, "client_id_sendiri": "crm", "periode_demo": "2026-12", "timeout_detik": 1,
       "klien_masuk": {"keuangan": "s-keu", "demo": "s-demo"}, "mitra": {}}
HALAMAN = ["/ui/", "/ui/pelanggan", "/ui/katalog", "/ui/tutup-bulan", "/ui/tiket", "/ui/segmentasi", "/ui/mitra", "/ui/log"]


@pytest.fixture
def aplikasi(tmp_path):
    from werkzeug.security import generate_password_hash
    akun = {"username": "staf", "password_hash": generate_password_hash("rahasia-uji")}
    return create_app({**CFG, "db_path": str(tmp_path / "crm.db"), "akun_web": akun})


@pytest.fixture
def klien(aplikasi):
    k = aplikasi.test_client()
    with k.session_transaction() as s:
        s["staf"] = "staf"
    return k


def test_semua_halaman_terbuka(klien):
    for url in HALAMAN:
        r = klien.get(url)
        assert r.status_code == 200, url
        assert b"CRM" in r.data


def test_beranda_mengarah_ke_ui_bila_sudah_login(klien):
    assert klien.get("/").headers["Location"].endswith("/ui/")


def test_ui_tanpa_login_diarahkan_ke_halaman_masuk(aplikasi):
    k = aplikasi.test_client()
    r = k.get("/ui/pelanggan")
    assert r.status_code == 302 and "berikut=/ui/pelanggan" in r.headers["Location"]
    assert k.get("/ui/koneksi").status_code == 401
    assert k.get("/v1/health").status_code == 200  # API antarsistem tidak memakai login web
    assert b"Selamat datang kembali" in k.get("/").data


def test_login_salah_lalu_benar(aplikasi):
    k = aplikasi.test_client()
    r = k.post("/masuk", data={"username": "staf", "password": "salah"})
    assert r.status_code == 401 and b"salah" in r.data
    r = k.post("/masuk", data={"username": "staf", "password": "rahasia-uji", "berikut": "/ui/tiket"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/ui/tiket")
    assert k.get("/ui/tiket").status_code == 200
    k.post("/keluar")
    assert k.get("/ui/tiket").status_code == 302


def test_berikut_hanya_ke_ui(aplikasi):
    k = aplikasi.test_client()
    r = k.post("/masuk", data={"username": "staf", "password": "rahasia-uji", "berikut": "https://jahat.contoh"})
    assert r.headers["Location"].endswith("/ui/")


def test_akun_tanpa_hash_dibuatkan_password(tmp_path, capsys):
    app = create_app({**CFG, "db_path": str(tmp_path / "b.db")})
    assert app.config["CRM"]["akun_web"]["password_hash"]
    assert "password:" in capsys.readouterr().out


def test_data_seed_tampil(klien):
    assert b"Andi Wijaya" in klien.get("/ui/pelanggan").data
    assert b"TIK-0002" in klien.get("/ui/tiket").data
    assert b"CMP-001" in klien.get("/ui/segmentasi").data


def test_buat_tiket_dan_eskalasi_tanpa_hrm(klien):
    r = klien.post("/ui/tiket/buat", data={"pelanggan_id": "CUST-0001", "judul": "Uji tiket", "prioritas": "tinggi"},
                   follow_redirects=True)
    assert b"TIK-0004" in r.data
    r = klien.post("/ui/tiket/TIK-0004/eskalasi", follow_redirects=True)  # HRM tidak dikonfigurasi
    assert r.status_code == 200 and b"role=\"status\"" in r.data


def test_hitung_sasaran_lalu_kampanye(klien):
    r = klien.post("/ui/kampanye/CMP-001/hitung", follow_redirects=True)
    assert b"pelanggan sasaran" in r.data


def test_reset_lewat_ui(klien):
    klien.post("/ui/tiket/buat", data={"pelanggan_id": "CUST-0001", "judul": "Sementara"})
    r = klien.post("/ui/reset", follow_redirects=True)
    assert b"kondisi awal" in r.data
    assert b"Sementara" not in klien.get("/ui/tiket").data


def test_aksi_tiket_tidak_dikenal(klien):
    assert b"tidak dikenal" in klien.post("/ui/tiket/TIK-0002/hapus", follow_redirects=True).data


def test_kerangka_ada_di_semua_halaman_tanpa_cdn_css(klien):
    for url in HALAMAN:
        h = klien.get(url).data
        assert b'id="sinyal"' in h and b"Reset data demo" in h, url
        assert b"cdn.tailwindcss.com" not in h, url


def test_lampu_koneksi_json(klien):
    data = klien.get("/ui/koneksi").get_json()
    assert [k["nama"] for k in data] == ["SCM", "HRM", "Keuangan"]
    assert not any(k["online"] for k in data)  # mitra belum diisi di config


def test_nama_karyawan_json_tanpa_hrm(klien):
    d = klien.get("/ui/karyawan/EMP-013").get_json()
    assert d == {"karyawan_id": "EMP-013", "ok": False, "nama": None}


def test_tutup_bulan_rekap_kosong_ditolak_dengan_pesan(klien):
    r = klien.post("/ui/tutup-bulan/rekap", follow_redirects=True)
    assert "Belum ada putaran baru".encode() in r.data


def test_jalur_demo_di_ringkasan(klien):
    h = klien.get("/ui/").data.decode()
    for judul in ("Berlangganan", "Putar lagu", "Tutup bulan", "Tiket support"):
        assert judul in h


def test_halaman_mitra_menampilkan_tiga_mitra_dan_klien(klien):
    h = klien.get("/ui/mitra").data.decode()
    for nama in ("Keuangan", "HRM", "SCM", "POST /v1/invoice", "keuangan", "demo"):
        assert nama in h
