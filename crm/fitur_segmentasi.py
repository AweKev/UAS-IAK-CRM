"""Fitur A: segmentasi pelanggan dan sasaran kampanye (proposal 2.4.2, Tabel 2.10).

Hanya memakai data CRM sendiri: lama langganan, jumlah tiket, dan harga paket.
Tiap komponen diberi skor 1-3 menurut sepertiga data, skor total 3-9. Segmen dicek berurutan dari atas.
"""
from datetime import date

from crm.layanan import hari_ini, hasil

HARI_BARU = 30
PAKET_GRATIS = "PLAN-FREE"
PAKET_NAIK = ("PLAN-FREE", "PLAN-STU")  # paket yang ditawari naik ke Individu/Duo/Family

TINDAKAN = {
    "Baru": "Pantau aktivitas pelanggan",
    "Berisiko berhenti": "Tandai untuk dihubungi staf",
    "Berpotensi naik paket": "Tawarkan paket Individu, Duo, atau Family",
    "Setia": "Pertahankan loyalitas pelanggan",
    "Reguler": "Berikan penawaran sesuai kebutuhan",
}
URUTAN_SEGMEN = tuple(TINDAKAN)


def skor_sepertiga(nilai, semua):
    """Skor 1-3 untuk `nilai` di antara `semua` (makin besar makin baik). Batas diambil dari data terurut,
    jadi nilai yang sama selalu dapat skor sama."""
    urut = sorted(semua)
    n = len(urut)
    if n == 0:
        return 2
    bawah, atas = urut[n // 3], urut[(2 * n) // 3]
    if nilai < bawah:
        return 1
    if nilai >= atas:
        return 3
    return 2


def _hari(a, b):
    return (date.fromisoformat(a[:10]) - date.fromisoformat(b[:10])).days


def tentukan_segmen(umur_daftar, skor_lama, skor_keluhan, skor_total, ditangguhkan, paket_id):
    if umur_daftar < HARI_BARU:
        return "Baru"
    if skor_keluhan == 1 or ditangguhkan:
        return "Berisiko berhenti"
    if skor_lama == 3 and paket_id in PAKET_NAIK:
        return "Berpotensi naik paket"
    if skor_total >= 8:
        return "Setia"
    return "Reguler"


def hitung_segmentasi(conn, acuan=None):
    """Segmentasi semua pelanggan aktif. `acuan` = tanggal hitung (YYYY-MM-DD), default hari ini."""
    acuan = acuan or hari_ini()
    rows = conn.execute(
        """SELECT p.pelanggan_id, p.nama, p.tanggal_daftar, l.langganan_id, l.paket_id, l.mulai,
                  l.status AS status_langganan, k.harga,
                  (SELECT COUNT(*) FROM tiket t WHERE t.pelanggan_id = p.pelanggan_id) AS jumlah_tiket
             FROM pelanggan p
             JOIN langganan l ON l.pelanggan_id = p.pelanggan_id
             JOIN paket k ON k.paket_id = l.paket_id
            WHERE p.status = 'aktif' AND l.status != 'berhenti'
            ORDER BY p.pelanggan_id""").fetchall()
    lama = {r["pelanggan_id"]: _hari(acuan, r["mulai"]) for r in rows}
    semua_lama = list(lama.values())
    semua_keluhan = [-r["jumlah_tiket"] for r in rows]  # makin sedikit tiket makin baik
    semua_harga = [r["harga"] for r in rows]
    data = []
    for r in rows:
        s_lama = skor_sepertiga(lama[r["pelanggan_id"]], semua_lama)
        s_keluhan = skor_sepertiga(-r["jumlah_tiket"], semua_keluhan)
        s_nilai = skor_sepertiga(r["harga"], semua_harga)
        total = s_lama + s_keluhan + s_nilai
        segmen = tentukan_segmen(_hari(acuan, r["tanggal_daftar"]), s_lama, s_keluhan, total,
                                 r["status_langganan"] == "ditangguhkan", r["paket_id"])
        data.append({"pelanggan_id": r["pelanggan_id"], "nama": r["nama"], "langganan_id": r["langganan_id"],
                     "paket_id": r["paket_id"], "hari_langganan": lama[r["pelanggan_id"]],
                     "jumlah_tiket": r["jumlah_tiket"], "skor_lama": s_lama, "skor_keluhan": s_keluhan,
                     "skor_nilai": s_nilai, "skor_total": total, "segmen": segmen, "tindakan": TINDAKAN[segmen]})
    return hasil(True, f"{len(data)} pelanggan disegmentasi", data)


def ringkasan_segmen(conn, acuan=None):
    """Jumlah pelanggan per segmen, urutan sama dengan Tabel 2.10."""
    data = hitung_segmentasi(conn, acuan)["data"]
    hitung = {s: 0 for s in URUTAN_SEGMEN}
    for d in data:
        hitung[d["segmen"]] += 1
    return hasil(True, f"{len(data)} pelanggan aktif", hitung)


def sasaran_kampanye(conn, kampanye_id, acuan=None):
    """Sasaran kampanye paket tertentu: pelanggan segmen Baru atau Berpotensi naik paket yang masih di paket
    gratis atau paket kampanye (asumsi rancangan; ubah aturan di sini bila disepakati lain)."""
    k = conn.execute("SELECT * FROM kampanye WHERE kampanye_id=?", (kampanye_id,)).fetchone()
    if k is None:
        return hasil(False, f"Kampanye {kampanye_id} tidak ditemukan")
    layak = {PAKET_GRATIS, k["paket_id"]}
    sasaran = [d for d in hitung_segmentasi(conn, acuan)["data"]
               if d["segmen"] in ("Baru", "Berpotensi naik paket") and d["paket_id"] in layak]
    return hasil(True, f"{len(sasaran)} pelanggan sasaran {kampanye_id}", sasaran)


def simpan_jumlah_sasaran(conn, kampanye_id, acuan=None):
    """Isi kampanye.jumlah_sasaran supaya tombol Kirim kampanye ke HRM bisa dipakai."""
    h = sasaran_kampanye(conn, kampanye_id, acuan)
    if not h["ok"]:
        return h
    with conn:
        conn.execute("UPDATE kampanye SET jumlah_sasaran=? WHERE kampanye_id=?", (len(h["data"]), kampanye_id))
    return hasil(True, h["pesan"], {"kampanye_id": kampanye_id, "jumlah_sasaran": len(h["data"])})
