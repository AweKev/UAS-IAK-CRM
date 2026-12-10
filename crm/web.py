"""Tampilan web CRM untuk staf (/ui/...), tanpa token. Semua data dan aksi lewat crm/layanan/* dan fitur A/B;
halaman tidak memanggil mitra langsung."""
import io

from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, send_file, url_for

from crm import db, fitur_segmentasi, fitur_sla, klien_keluar, masuk
from crm.api import ambil_db
from crm.layanan import antrean, hari_ini, kampanye, katalog, pelanggan, periode_demo, tiket

bp = Blueprint("web", __name__, url_prefix="/ui")
bp.before_request(masuk.wajib_login)  # semua halaman /ui butuh login staf

MENU = [
    ("Operasional", [
        ("ringkasan", "Ringkasan", "web.ringkasan"),
        ("pelanggan", "Pelanggan", "web.halaman_pelanggan"),
        ("katalog", "Katalog", "web.halaman_katalog"),
        ("tutup", "Tutup bulan", "web.tutup_bulan"),
        ("tiket", "Tiket", "web.halaman_tiket"),
        ("segmentasi", "Segmentasi", "web.segmentasi"),
    ]),
    ("Integrasi", [
        ("mitra", "Mitra terhubung", "web.halaman_mitra"),
        ("log", "Log API", "web.log_api"),
    ]),
]
SEED_TERAKHIR = "SUB-0030"  # langganan sesudah ini dibuat saat demo (Rina Ayu = SUB-0031)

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
    jalur = data.get("jalur") or jalur_demo(c)
    return render_template(templat, halaman=halaman, menu=MENU, periode=periode_demo(cfg()), lencana_nav=lencana_nav,
                           demo_selesai=sum(j["keadaan"] == "selesai" for j in jalur), demo_total=len(jalur), **data)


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


def jalur_demo(c):
    """Langkah skenario demo yang dijalankan CRM (Grand Design bagian 8: langkah 1, 2, 3, 5) dan keadaannya."""
    baru = c.execute("SELECT l.langganan_id, l.status, p.nama FROM langganan l JOIN pelanggan p USING (pelanggan_id) "
                     "WHERE l.langganan_id > ? ORDER BY l.langganan_id DESC LIMIT 1", (SEED_TERAKHIR,)).fetchone()
    rekap = katalog.rekap_putar(c, cfg())["data"]
    eskalasi = c.execute("SELECT tiket_id, karyawan_id FROM tiket WHERE tugas_id IS NOT NULL "
                         "ORDER BY tiket_id DESC LIMIT 1").fetchone()
    if baru is None:
        l1 = ("", "Belum ada pelanggan baru. Daftarkan Rina Ayu di Pelanggan")
    elif baru["status"] == "aktif":
        l1 = ("selesai", f"{baru['nama']} ({baru['langganan_id']}) aktif setelah Keuangan mengonfirmasi bayar")
    else:
        l1 = ("tertahan", f"{baru['nama']} ({baru['langganan_id']}) masih {baru['status'].replace('_', ' ')}")
    l2 = (("selesai", f"{rekap['total_putar']:,} putar dari {len(rekap['items'])} lagu tercatat".replace(",", "."))
          if rekap["total_putar"] else ("", "Belum ada lagu yang diputar periode ini"))
    l3 = {"terkirim": ("selesai", f"Rekap {rekap['ref']} diterima SCM"),
          "gagal": ("tertahan", "Rekap gagal terkirim, ada di antrean Kirim ulang"),
          "draf": ("", "Rekap siap dikirim ke SCM")}.get(rekap["status"], ("", "Menunggu ada lagu yang diputar"))
    l5 = (("selesai", f"{eskalasi['tiket_id']} ditangani {eskalasi['karyawan_id']} dari HRM")
          if eskalasi else ("", "Belum ada tiket yang dieskalasi ke HRM"))
    return [
        {"no": 1, "judul": "Berlangganan", "url": url_for("web.halaman_pelanggan"), "keadaan": l1[0], "ket": l1[1]},
        {"no": 2, "judul": "Putar lagu", "url": url_for("web.halaman_katalog"), "keadaan": l2[0], "ket": l2[1]},
        {"no": 3, "judul": "Tutup bulan", "url": url_for("web.tutup_bulan"), "keadaan": l3[0], "ket": l3[1]},
        {"no": 5, "judul": "Tiket support", "url": url_for("web.halaman_tiket"), "keadaan": l5[0], "ket": l5[1]},
    ]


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
               "jumlah": sum(r["harga"] for r in berbayar if r["invoice_id"])}
    return tampil("ringkasan.html", "ringkasan", kartu=kartu, kampanye=kampanye_jalan, jalur=jalur_demo(c),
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


# ---- Tutup bulan: rekap putar ke SCM dan tagihan ke Keuangan ----
@bp.get("/tutup-bulan")
def tutup_bulan():
    c = ambil_db()
    berbayar = [r for r in pelanggan.daftar_pelanggan(c)["data"]
                if r["status"] == "aktif" and (r["harga"] or 0) > 0]
    return tampil("tutup_bulan.html", "tutup", berbayar=berbayar, total=sum(r["harga"] for r in berbayar),
                  rekap=katalog.rekap_putar(c, cfg())["data"])


@bp.post("/tutup-bulan/rekap")
def kirim_rekap():
    kabari(katalog.kirim_rekap(ambil_db(), cfg()))
    return kembali("web.tutup_bulan")


@bp.post("/tutup-bulan/kirim")
def kirim_tagihan():
    # dari checklist: hanya yang dicentang; tanpa field "pilihan" (mis. tes lama) = semua
    ids = request.form.getlist("pilih") if request.form.get("pilihan") else None
    kabari(pelanggan.kirim_tagihan_bulanan(ambil_db(), cfg(), langganan_ids=ids))
    return kembali("web.tutup_bulan")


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
WARNA_SEGMEN = {"Setia": "#1f5f4a", "Reguler": "#9aa79f", "Berpotensi naik paket": "#5f9c84",
                "Baru": "#c9d3cd", "Berisiko berhenti": "#b9653a"}


@bp.get("/segmentasi")
def segmentasi():
    c = ambil_db()
    return tampil("segmentasi.html", "segmentasi", ringkas=fitur_segmentasi.ringkasan_segmen(c)["data"],
                  baris=fitur_segmentasi.hitung_segmentasi(c)["data"], kampanye=kampanye.daftar_kampanye(c)["data"],
                  warna=WARNA_SEGMEN)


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
    kabari(kampanye.cek_status(ambil_db(), cfg(), kampanye_id))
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
