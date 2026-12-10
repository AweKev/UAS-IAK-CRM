"""Tampilan web CRM untuk staf (/ui/...), tanpa token. Semua data dan aksi lewat crm/layanan/* dan fitur A/B;
halaman tidak memanggil mitra langsung."""
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from crm import db, fitur_segmentasi, fitur_sla
from crm.api import ambil_db
from crm.layanan import antrean, hari_ini, kampanye, katalog, pelanggan, periode_demo, tiket

bp = Blueprint("web", __name__, url_prefix="/ui")

MENU = [
    ("ringkasan", "Ringkasan", "dashboard", "web.ringkasan"),
    ("pelanggan", "Pelanggan", "group", "web.halaman_pelanggan"),
    ("katalog", "Katalog", "library_music", "web.halaman_katalog"),
    ("tutup", "Tutup bulan", "event_available", "web.tutup_bulan"),
    ("tiket", "Tiket", "confirmation_number", "web.halaman_tiket"),
    ("segmentasi", "Segmentasi", "donut_small", "web.segmentasi"),
    ("log", "Log API", "terminal", "web.log_api"),
]


def cfg():
    return current_app.config["CRM"]


def tampil(templat, halaman, **data):
    return render_template(templat, halaman=halaman, menu=MENU, periode=periode_demo(cfg()), **data)


def kabari(h):
    """Tampilkan pesan hasil layanan apa adanya (berhasil atau gagal)."""
    flash(h["pesan"], "ok" if h["ok"] else "gagal")
    return h


def kembali(endpoint):
    return redirect(url_for(endpoint))


@bp.get("/")
def ringkasan():
    c = ambil_db()
    satu = lambda sql: c.execute(sql).fetchone()[0]  # noqa: E731
    kartu = {
        "pelanggan_aktif": satu("SELECT COUNT(*) FROM pelanggan WHERE status='aktif'"),
        "langganan_aktif": satu("SELECT COUNT(*) FROM langganan WHERE status='aktif'"),
        "menunggu_bayar": satu("SELECT COUNT(*) FROM langganan WHERE status='menunggu_bayar'"),
        "ditangguhkan": satu("SELECT COUNT(*) FROM langganan WHERE status='ditangguhkan'"),
        "tiket_terbuka": satu("SELECT COUNT(*) FROM tiket WHERE status != 'selesai'"),
        "antrean_gagal": satu("SELECT COUNT(*) FROM panggilan_keluar WHERE status='gagal'"),
    }
    acuan = hari_ini()
    kampanye_jalan = [k for k in kampanye.daftar_kampanye(c)["data"]
                      if (k["mulai"] or "") <= acuan <= (k["berakhir"] or "9999")]
    return tampil("ringkasan.html", "ringkasan", kartu=kartu, kampanye=kampanye_jalan,
                  koneksi=antrean.status_koneksi(cfg())["data"],
                  terlambat=[t for t in fitur_sla.tiket_dengan_sla(c)["data"] if t["tanda_sla"] == "terlambat"])


# ---- Pelanggan ----
@bp.get("/pelanggan")
def halaman_pelanggan():
    c = ambil_db()
    ekstra = {r["langganan_id"]: dict(r) for r in
              c.execute("SELECT langganan_id, dibayar_pada, alasan_status FROM langganan")}
    return tampil("pelanggan.html", "pelanggan", baris=pelanggan.daftar_pelanggan(c)["data"],
                  paket=pelanggan.daftar_paket(c)["data"], ekstra=ekstra)


@bp.post("/pelanggan/daftar")
def daftar_langganan():
    f = request.form
    kabari(pelanggan.daftar_langganan(ambil_db(), cfg(), f.get("nama"), f.get("email"), f.get("kota"),
                                      f.get("paket_id")))
    return kembali("web.halaman_pelanggan")


@bp.post("/pelanggan/<langganan_id>/invoice")
def kirim_invoice(langganan_id):
    kabari(pelanggan.kirim_invoice(ambil_db(), cfg(), langganan_id))
    return kembali("web.halaman_pelanggan")


# ---- Katalog ----
@bp.get("/katalog")
def halaman_katalog():
    h = katalog.ambil_katalog(ambil_db(), cfg())
    return tampil("katalog.html", "katalog", lagu=h["data"] or [], galat=None if h["ok"] else h["pesan"],
                  ringkas=h["pesan"] if h["ok"] else "")


@bp.post("/katalog/<konten_id>/putar")
def putar(konten_id):
    kabari(katalog.putar(ambil_db(), cfg(), konten_id))
    return kembali("web.halaman_katalog")


# ---- Tutup bulan ----
@bp.get("/tutup-bulan")
def tutup_bulan():
    c = ambil_db()
    berbayar = [r for r in pelanggan.daftar_pelanggan(c)["data"]
                if r["status"] == "aktif" and (r["harga"] or 0) > 0]
    return tampil("tutup_bulan.html", "tutup", berbayar=berbayar, total=sum(r["harga"] for r in berbayar))


@bp.post("/tutup-bulan/kirim")
def kirim_tagihan():
    kabari(pelanggan.kirim_tagihan_bulanan(ambil_db(), cfg()))
    return kembali("web.tutup_bulan")


# ---- Tiket (fitur B) ----
@bp.get("/tiket")
def halaman_tiket():
    c = ambil_db()
    riwayat = {t["tiket_id"]: tiket.riwayat(c, t["tiket_id"])["data"] for t in tiket.daftar_tiket(c)["data"]}
    return tampil("tiket.html", "tiket", baris=fitur_sla.tiket_dengan_sla(c)["data"], riwayat=riwayat,
                  pelanggan=pelanggan.daftar_pelanggan(c)["data"], sla_hari=tiket.SLA_HARI)


@bp.post("/tiket/buat")
def buat_tiket():
    f = request.form
    kabari(tiket.buat_tiket(ambil_db(), f.get("pelanggan_id"), f.get("judul"), f.get("prioritas", "normal")))
    return kembali("web.halaman_tiket")


@bp.post("/tiket/<tiket_id>/<aksi>")
def aksi_tiket(tiket_id, aksi):
    fungsi = {"eskalasi": tiket.eskalasi, "segarkan": tiket.refresh_status_tugas, "tutup": tiket.tutup_tiket}.get(aksi)
    if fungsi is None:
        flash(f"Aksi {aksi} tidak dikenal", "gagal")
    else:
        kabari(fungsi(ambil_db(), cfg(), tiket_id))
    return kembali("web.halaman_tiket")


# ---- Segmentasi dan kampanye (fitur A) ----
@bp.get("/segmentasi")
def segmentasi():
    c = ambil_db()
    return tampil("segmentasi.html", "segmentasi", ringkas=fitur_segmentasi.ringkasan_segmen(c)["data"],
                  baris=fitur_segmentasi.hitung_segmentasi(c)["data"], kampanye=kampanye.daftar_kampanye(c)["data"])


@bp.post("/kampanye/<kampanye_id>/hitung")
def hitung_sasaran(kampanye_id):
    kabari(fitur_segmentasi.simpan_jumlah_sasaran(ambil_db(), kampanye_id))
    return kembali("web.segmentasi")


@bp.post("/kampanye/<kampanye_id>/kirim")
def kirim_kampanye(kampanye_id):
    kabari(kampanye.kirim_kampanye(ambil_db(), cfg(), kampanye_id))
    return kembali("web.segmentasi")


# ---- Log API, antrean, reset ----
@bp.get("/log")
def log_api():
    c = ambil_db()
    return tampil("log_api.html", "log", log=antrean.daftar_log(c, 100)["data"],
                  antre=antrean.daftar_antrean(c)["data"], koneksi=antrean.status_koneksi(cfg())["data"])


@bp.post("/antrean/<int:antre_id>/kirim-ulang")
def kirim_ulang(antre_id):
    kabari(antrean.kirim_ulang(ambil_db(), cfg(), antre_id))
    return kembali("web.log_api")


@bp.post("/reset")
def reset():
    db.reset_demo(ambil_db(), cfg())
    flash("Data demo dikembalikan ke kondisi awal", "ok")
    return kembali("web.ringkasan")
