"""Tes tampilan web /ui: semua halaman terbuka dan aksi utama bekerja tanpa mitra (mitra mati = pesan jelas)."""
import pytest

from app import create_app

CFG = {"port": 5101, "client_id_sendiri": "crm", "periode_demo": "2026-12", "timeout_detik": 1,
       "klien_masuk": {"keuangan": "s-keu", "demo": "s-demo"}, "mitra": {}}
HALAMAN = ["/ui/", "/ui/pelanggan", "/ui/katalog", "/ui/tutup-bulan", "/ui/tiket", "/ui/segmentasi", "/ui/log"]


@pytest.fixture
def klien(tmp_path):
    return create_app({**CFG, "db_path": str(tmp_path / "crm.db")}).test_client()


def test_semua_halaman_terbuka(klien):
    for url in HALAMAN:
        r = klien.get(url)
        assert r.status_code == 200, url
        assert b"CRM" in r.data


def test_beranda_mengarah_ke_ui(klien):
    assert klien.get("/").headers["Location"].endswith("/ui/")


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


def test_tombol_tema_ada_di_semua_halaman(klien):
    for url in HALAMAN:
        h = klien.get(url).data
        assert b'id="tombol-tema"' in h and b"crm-tema" in h and b'data-theme="light"' in h, url
