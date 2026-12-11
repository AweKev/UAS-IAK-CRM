"""Tampilan web CRM untuk staf (/ui/...), tanpa token. Semua data dan aksi lewat crm/layanan/* dan fitur A/B;
halaman tidak memanggil mitra langsung."""
import io
from datetime import datetime

from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, send_file, session, url_for

from crm import db, fitur_segmentasi, fitur_sla, klien_keluar, masuk
from crm.api import ambil_db
from crm.layanan import antrean, hari_ini, kampanye, katalog, pelanggan, periode_demo, tiket

bp = Blueprint("web", __name__, url_prefix="/ui")
bp.before_request(masuk.wajib_login)  # semua halaman /ui butuh login staf

MENU = [
    ("Operasional", [
        ("ringkasan", "Ringkasan", "web.ringkasan"),
        ("pelanggan", "Pelanggan", "web.halaman_pelanggan"),
        ("katalog", "Daftar Lagu", "web.halaman_katalog"),
        ("tiket", "Keluhan Pelanggan", "web.halaman_tiket"),
        ("segmentasi", "Pemasaran", "web.segmentasi"),
    ]),
    ("Pembayaran", [
        ("tagihan", "Tagihan Pelanggan", "web.tagihan"),
        ("royalti", "Royalti", "web.royalti"),
    ]),
    ("Integrasi", [
        ("mitra", "Mitra terhubung", "web.halaman_mitra"),
        ("log", "Log API", "web.log_api"),
    ]),
]

# Peran tiap mitra bagi CRM (Grand Design bagian 5). Dipakai halaman Mitra terhubung.
MITRA = [
    {"kunci": "keuangan", "nama": "Keuangan", "peran": "Invoice langganan dan konfirmasi bayar", "auth": "OAuth, token 15 menit",
     "keluar": ["POST /v1/invoice", "GET /v1/invoice/{id}/pdf"], "masuk": ["PUT /v1/langganan/{id}/status", "GET /v1/pelanggan/{id}"]},
    {"kunci": "hrm", "nama": "HRM", "peran": "Karyawan support untuk tiket dan tugas kampanye", "auth": "OAuth, token 15 menit",
     "keluar": ["POST /v1/tugas", "GET /v1/tugas/{id}", "GET /v1/karyawan/{id}"], "masuk": []},
    {"kunci": "scm", "nama": "SCM", "peran": "Katalog lagu, cek lisensi, dan royalti dari rekap putar", "auth": "Token statis",
     "keluar": ["GET /v1/konten", "GET /v1/konten/{id}/ketersediaan", "POST /v1/pemutaran/rekap"], "masuk": []},
]


def cfg():
    return current_app.config["CRM"]


def tampil(templat, halaman, **data):
    c = ambil_db()
    satu = lambda sql: c.execute(sql).fetchone()[0]  # noqa: E731
    lencana_nav = {"tiket": satu("SELECT COUNT(*) FROM tiket WHERE status != 'selesai'"),
                   "log": satu("SELECT COUNT(*) FROM panggilan_keluar WHERE status='gagal'")}
    return render_template(templat, halaman=halaman, menu=MENU, periode=periode_demo(cfg()), lencana_nav=lencana_nav, **data)


def kabari(h):
    """Tampilkan pesan hasil layanan apa adanya (berhasil atau gagal)."""
    flash(h["pesan"], "ok" if h["ok"] else "gagal")
    return h


def kembali(endpoint):
    return redirect(url_for(endpoint))


@bp.get("/koneksi")
def koneksi():
    """Dipakai lampu koneksi di bilah samping (fetch tiap 30 detik)."""
    return jsonify(antrean.status_koneksi(cfg())["data"])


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
    berbayar = [r for r in pelanggan.daftar_pelanggan(c)["data"] if r["status"] == "aktif" and (r["harga"] or 0) > 0]
    tagihan = {"total": len(berbayar), "tertagih": sum(1 for r in berbayar if r["invoice_id"]),
               "jumlah": sum(r["harga"] for r in berbayar if r["invoice_id"]),
               "nilai": sum(r["harga"] for r in berbayar)}
    paket_tiles = [dict(r) for r in c.execute(
        "SELECT p.paket_id, p.nama, p.harga, COUNT(l.langganan_id) AS n FROM paket p "
        "LEFT JOIN langganan l ON l.paket_id = p.paket_id AND l.status = 'aktif' GROUP BY p.paket_id ORDER BY p.harga DESC")]
    segmen = fitur_segmentasi.ringkasan_segmen(c)["data"]
    jam = datetime.now().hour
    sapaan = "Selamat pagi" if jam < 11 else "Selamat siang" if jam < 15 else "Selamat sore" if jam < 18 else "Selamat malam"
    return tampil("ringkasan.html", "ringkasan", sapaan=sapaan, paket_tiles=paket_tiles, segmen=segmen, warna=WARNA_SEGMEN, kartu=kartu, kampanye=kampanye_jalan,
                  log=antrean.daftar_log(c, 5)["data"], tagihan=tagihan,
                  terlambat=[t for t in fitur_sla.tiket_dengan_sla(c)["data"] if t["tanda_sla"] == "terlambat"])


@bp.get("/mitra")
def halaman_mitra():
    """Siapa saja yang sudah terhubung: mitra yang dipanggil CRM dan klien yang memanggil CRM, dari log_api."""
    c = ambil_db()
    stat = {}
    for r in c.execute("SELECT mitra, arah, COUNT(*) AS n, SUM(hasil IN ('sukses', 'berhasil')) AS ok, MAX(waktu) AS akhir "
                       "FROM log_api GROUP BY mitra, arah"):
        stat[(r["mitra"], r["arah"])] = dict(r)
    akhir = {}
    for r in c.execute("SELECT mitra, arah, endpoint, status_code, waktu FROM log_api ORDER BY id DESC"):
        akhir.setdefault((r["mitra"], r["arah"]), dict(r))
    gagal = dict(c.execute("SELECT mitra, COUNT(*) FROM panggilan_keluar WHERE status='gagal' GROUP BY mitra").fetchall())
    kartu = []
    for m in MITRA:
        k, s = m["kunci"], stat.get((m["kunci"], "keluar")) or {"n": 0, "ok": 0, "akhir": None}
        masuk = stat.get((k, "masuk")) or {"n": 0}
        kartu.append({**m, "base_url": ((cfg().get("mitra") or {}).get(k) or {}).get("base_url") or "",
                      "n": s["n"], "ok": s["ok"] or 0, "gagal_n": (s["n"] or 0) - (s["ok"] or 0), "antre": gagal.get(k, 0),
                      "masuk_n": masuk["n"], "akhir": akhir.get((k, "keluar")) or akhir.get((k, "masuk"))})
    terdaftar = [r[0] for r in c.execute("SELECT mitra_id FROM mitra ORDER BY mitra_id")]
    klien = []
    for mid in terdaftar:
        if mid == "demo":  # klien alat reset bersama, bukan mitra; tidak perlu tampil
            continue
        s = stat.get((mid, "masuk"))
        klien.append({"mitra_id": mid, "n": s["n"] if s else 0, "akhir": (akhir.get((mid, "masuk")) or {})})
    return tampil("mitra.html", "mitra", kartu=kartu, klien=klien)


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


@bp.get("/langganan/<langganan_id>/invoice.pdf")
def unduh_invoice(langganan_id):
    """PDF invoice dari Keuangan (GET /v1/invoice/{id}/pdf); setelah lunas memuat bukti bayar. ?lihat=1 buka di browser."""
    row = ambil_db().execute("SELECT invoice_id FROM langganan WHERE langganan_id=?", (langganan_id,)).fetchone()
    if row is None or not row["invoice_id"]:
        flash(f"{langganan_id} belum punya invoice di Keuangan", "gagal")
        return redirect(request.referrer or url_for("web.halaman_pelanggan"))
    inv = row["invoice_id"]
    isi, galat = klien_keluar.unduh(ambil_db(), cfg(), "keuangan", f"/v1/invoice/{inv}/pdf")
    if galat:
        flash(f"Invoice {inv} tidak bisa diunduh: {galat}", "gagal")
        return redirect(request.referrer or url_for("web.halaman_pelanggan"))
    return send_file(io.BytesIO(isi), mimetype="application/pdf", download_name=f"{inv}.pdf",
                     as_attachment=not request.args.get("lihat"))


# ---- Katalog ----
@bp.get("/katalog")
def halaman_katalog():
    c = ambil_db()
    h = katalog.ambil_katalog(c, cfg())
    return tampil("katalog.html", "katalog", lagu=h["data"] or [], galat=None if h["ok"] else h["pesan"],
                  ringkas=h["pesan"] if h["ok"] else "", rekap=katalog.rekap_putar(c, cfg())["data"])


@bp.post("/katalog/<konten_id>/putar")
def putar(konten_id):
    kabari(katalog.putar(ambil_db(), cfg(), konten_id))
    return kembali("web.halaman_katalog")


@bp.post("/katalog/generate")
def generate_dummy():
    kabari(katalog.generate_pemutaran_dummy(ambil_db(), cfg()))
    return kembali("web.halaman_katalog")


# ---- Royalti (rekap putar ke SCM) dan Tagihan (invoice ke Keuangan) ----
@bp.get("/tutup-bulan")
def tutup_bulan():
    """Alamat lama sebelum halaman dipisah."""
    return redirect(url_for("web.royalti"))


def daftar_periode():
    """Periode berjalan dan 11 bulan sebelumnya, terbaru dulu (untuk pemilih bulan)."""
    tahun, bulan = (int(x) for x in periode_demo(cfg()).split("-"))
    hasil_ = []
    for _ in range(12):
        hasil_.append(f"{tahun:04d}-{bulan:02d}")
        bulan -= 1
        if bulan == 0:
            tahun, bulan = tahun - 1, 12
    return hasil_


def periode_pilihan(sumber):
    """Periode dari ?periode= atau isian form; di luar daftar kembali ke periode berjalan."""
    p = sumber.get("periode", "")
    return p if p in daftar_periode() else periode_demo(cfg())


@bp.get("/royalti")
def royalti():
    p = periode_pilihan(request.args)
    return tampil("royalti.html", "royalti", pilih_periode=p, daftar_periode=daftar_periode(),
                  rekap=katalog.rekap_putar(ambil_db(), cfg(), periode=p)["data"])


@bp.post("/royalti/kirim")
def kirim_rekap():
    p = periode_pilihan(request.form)
    kabari(katalog.kirim_rekap(ambil_db(), cfg(), periode=p))
    return redirect(url_for("web.royalti", periode=p))


@bp.get("/tagihan")
def tagihan():
    p = periode_pilihan(request.args)
    berbayar = [r for r in pelanggan.daftar_pelanggan(ambil_db())["data"]
                if r["status"] == "aktif" and (r["harga"] or 0) > 0]
    return tampil("tagihan.html", "tagihan", berbayar=berbayar, total=sum(r["harga"] for r in berbayar),
                  pilih_periode=p, daftar_periode=daftar_periode(), periode_ini=(p == periode_demo(cfg())))


@bp.post("/tagihan/kirim")
def kirim_tagihan():
    # dari checklist: hanya yang dicentang; tanpa field "pilihan" (mis. tes lama) = semua
    ids = request.form.getlist("pilih") if request.form.get("pilihan") else None
    p = periode_pilihan(request.form)
    kabari(pelanggan.kirim_tagihan_bulanan(ambil_db(), cfg(), periode=p, langganan_ids=ids))
    return redirect(url_for("web.tagihan", periode=p))


# ---- Tiket (fitur B) ----
@bp.get("/tiket")
def halaman_tiket():
    c = ambil_db()
    riwayat = {t["tiket_id"]: tiket.riwayat(c, t["tiket_id"])["data"] for t in tiket.daftar_tiket(c)["data"]}
    return tampil("tiket.html", "tiket", baris=fitur_sla.tiket_dengan_sla(c)["data"], riwayat=riwayat,
                  pelanggan=pelanggan.daftar_pelanggan(c)["data"], sla_hari=tiket.SLA_HARI)


@bp.get("/karyawan/<karyawan_id>")
def nama_karyawan(karyawan_id):
    """Nama karyawan tidak disimpan CRM; halaman Tiket memintanya ke HRM lewat sini setelah halaman tampil."""
    h = tiket.nama_karyawan(ambil_db(), cfg(), karyawan_id)
    return jsonify({"karyawan_id": karyawan_id, "ok": h["ok"], "nama": h["pesan"] if h["ok"] else None})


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
WARNA_SEGMEN = {"Setia": "#237a4b", "Reguler": "#b4bfae", "Berpotensi naik paket": "#6bb08a", "Baru": "#cfd9c6", "Berisiko berhenti": "#d0653c"}


@bp.get("/segmentasi")
def segmentasi():
    c = ambil_db()
    return tampil("segmentasi.html", "segmentasi", ringkas=fitur_segmentasi.ringkasan_segmen(c)["data"],
                  baris=fitur_segmentasi.hitung_segmentasi(c)["data"], kampanye=kampanye.daftar_kampanye(c)["data"],
                  warna=WARNA_SEGMEN, status_cek=session.get("status_kampanye") or {},
                  sasaran={k["kampanye_id"]: fitur_segmentasi.sasaran_kampanye(c, k["kampanye_id"])["data"]
                           for k in kampanye.daftar_kampanye(c)["data"] if k["jumlah_sasaran"] is not None})


@bp.post("/kampanye/<kampanye_id>/hitung")
def hitung_sasaran(kampanye_id):
    kabari(fitur_segmentasi.simpan_jumlah_sasaran(ambil_db(), kampanye_id))
    return kembali("web.segmentasi")


@bp.post("/kampanye/<kampanye_id>/kirim")
def kirim_kampanye(kampanye_id):
    kabari(kampanye.kirim_kampanye(ambil_db(), cfg(), kampanye_id))
    return kembali("web.segmentasi")


@bp.post("/kampanye/<kampanye_id>/status")
def status_kampanye(kampanye_id):
    # Hasil tampil di dalam kartu kampanye (bukan toast), disimpan di sesi sampai dicek lagi
    h = kampanye.cek_status(ambil_db(), cfg(), kampanye_id)
    cek = dict(session.get("status_kampanye") or {})
    cek[kampanye_id] = {"ok": h["ok"], "pesan": h["pesan"], "data": h.get("data") or {},
                        "waktu": datetime.now().strftime("%H:%M:%S")}
    session["status_kampanye"] = cek
    return kembali("web.segmentasi")


# ---- Log API, antrean, reset ----
@bp.get("/log")
def log_api():
    c = ambil_db()
    return tampil("log_api.html", "log", log=antrean.daftar_log(c, 100)["data"],
                  antre=antrean.daftar_antrean(c)["data"])


@bp.post("/antrean/<int:antre_id>/kirim-ulang")
def kirim_ulang(antre_id):
    kabari(antrean.kirim_ulang(ambil_db(), cfg(), antre_id))
    return kembali("web.log_api")


@bp.post("/antrean/kirim-ulang-semua")
def kirim_ulang_semua():
    kabari(antrean.kirim_ulang_semua(ambil_db(), cfg()))
    return kembali("web.log_api")


@bp.post("/reset")
def reset():
    db.reset_demo(ambil_db(), cfg())
    flash("Data demo dikembalikan ke kondisi awal", "ok")
    return kembali("web.ringkasan")
