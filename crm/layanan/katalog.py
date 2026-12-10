"""Katalog dan putar lagu ke SCM (langkah 2), rekap putar bulanan (langkah 3).

CRM tidak menyimpan riwayat putar (revisi dosen). Yang disimpan hanya draf rekap yang akan dikirim ke
SCM: satu baris panggilan_keluar berstatus 'draf' (ref REKAP-periode-negara) berisi jumlah putar per
lagu. Tombol Kirim rekap mengirim draf itu ke POST /v1/pemutaran/rekap; kalau gagal, baris yang sama
berubah jadi 'gagal' dan bisa dikirim ulang. Tidak ada tabel baru.

Format rekap mengikuti kode SCM saat ini: {"id_rekap", "periode", "items": [{"id_lagu", "negara",
"jumlah_pemutaran"}]}. SCM menolak rekap kedua untuk lagu + periode + negara yang sama, jadi rekap
dikirim sekali per periode.
"""
import json
import random

from crm import klien_keluar
from crm.layanan import hasil, periode_demo

PATH_REKAP = "/v1/pemutaran/rekap"


def _ambil(d, *kunci):
    for k in kunci:
        if isinstance(d, dict) and d.get(k) is not None:
            return d[k]
    return None


def _normal_lagu(d):
    """Terima format SCM (id_lagu, keterangan/alasan) maupun format kontrak (konten_id, alasan)."""
    return {"konten_id": _ambil(d, "konten_id", "id_lagu"), "judul": _ambil(d, "judul"),
            "artis": _ambil(d, "artis"), "nama_pemasok": _ambil(d, "nama_pemasok"),
            "tersedia": bool(_ambil(d, "tersedia")), "alasan": _ambil(d, "alasan", "keterangan") or ""}


def ambil_katalog(conn, cfg, negara="ID"):
    h = klien_keluar.panggil(conn, cfg, "scm", "GET", f"/v1/konten?negara={negara}", antre=False)
    if not h.ok:
        return hasil(False, f"Katalog tidak bisa diambil: {h.error}", [])
    if h.data is not None and not isinstance(h.data, list):
        return hasil(False, "Katalog tidak bisa diambil: jawaban SCM bukan daftar lagu", [])
    lagu = [x for x in (_normal_lagu(d) for d in (h.data or [])) if x["konten_id"]]  # tanpa id tidak bisa diputar
    return hasil(True, f"{len(lagu)} lagu, {sum(x['tersedia'] for x in lagu)} tersedia di {negara}", lagu)


def _ref_rekap(periode, negara):
    return f"REKAP-{periode}-{negara}"


def _draf(conn, periode, negara):
    return conn.execute("SELECT id, isi_json FROM panggilan_keluar WHERE mitra='scm' AND ref=? AND status='draf' "
                        "ORDER BY id DESC LIMIT 1", (_ref_rekap(periode, negara),)).fetchone()


def _tambah_ke_draf(conn, periode, negara, tambahan):
    """tambahan: {konten_id: jumlah}. Menambah jumlah putar di draf rekap periode ini."""
    if not tambahan:
        return
    ref = _ref_rekap(periode, negara)
    row = _draf(conn, periode, negara)
    isi = json.loads(row["isi_json"]) if row else {"id_rekap": ref, "periode": periode, "items": []}
    per_lagu = {i["id_lagu"]: i for i in isi["items"]}
    for kid, n in tambahan.items():
        item = per_lagu.setdefault(kid, {"id_lagu": kid, "negara": negara, "jumlah_pemutaran": 0})
        item["jumlah_pemutaran"] += n
    isi["items"] = sorted(per_lagu.values(), key=lambda i: i["id_lagu"])
    teks = json.dumps(isi, ensure_ascii=False)
    with conn:
        if row:
            conn.execute("UPDATE panggilan_keluar SET isi_json=? WHERE id=?", (teks, row["id"]))
        else:
            conn.execute("INSERT INTO panggilan_keluar (mitra, endpoint, metode, isi_json, ref, status, percobaan) "
                         "VALUES ('scm', ?, 'POST', ?, ?, 'draf', 0)", (PATH_REKAP, teks, ref))


def putar(conn, cfg, konten_id, pelanggan_id=None, negara="ID"):
    """Cek ke SCM dulu. Tersedia: putaran dihitung ke draf rekap. Ditolak: alasan dari SCM ditampilkan."""
    if pelanggan_id:
        aktif = conn.execute("SELECT 1 FROM langganan WHERE pelanggan_id=? AND status='aktif'",
                             (pelanggan_id,)).fetchone()
        if not aktif:
            return hasil(False, f"{pelanggan_id} tidak punya langganan aktif", {"konten_id": konten_id, "tersedia": False})
    h = klien_keluar.panggil(conn, cfg, "scm", "GET", f"/v1/konten/{konten_id}/ketersediaan?negara={negara}",
                             antre=False)
    if not h.ok:
        return hasil(False, f"Lagu tidak diputar: {h.error}", {"konten_id": konten_id, "tersedia": False})
    lagu = _normal_lagu(h.data)
    lagu["konten_id"] = lagu["konten_id"] or konten_id
    if not lagu["tersedia"]:
        return hasil(False, f"{konten_id} ditolak SCM: {lagu['alasan'] or 'tidak tersedia'}", lagu)
    _tambah_ke_draf(conn, periode_demo(cfg), negara, {konten_id: 1})
    oleh = f" oleh {pelanggan_id}" if pelanggan_id else ""
    return hasil(True, f"{konten_id} {lagu['judul'] or ''} diputar{oleh}".replace("  ", " "), lagu)


def generate_pemutaran_dummy(conn, cfg, negara="ID", acak=None):
    """Aturan seed: katalog diambil SEKALI, lalu tiap pelanggan aktif diberi 20-80 putar acak dari lagu
    yang tersedia (tanpa cek ketersediaan per putar)."""
    acak = acak or random.Random()
    kat = ambil_katalog(conn, cfg, negara)
    if not kat["ok"]:
        return kat
    tersedia = [x["konten_id"] for x in kat["data"] if x["tersedia"]]
    if not tersedia:
        return hasil(False, "Tidak ada lagu tersedia di katalog SCM")
    n_pelanggan = conn.execute("SELECT COUNT(DISTINCT pelanggan_id) FROM langganan WHERE status='aktif'").fetchone()[0]
    tambahan = {}
    for _ in range(n_pelanggan):
        for _ in range(acak.randint(20, 80)):
            kid = acak.choice(tersedia)
            tambahan[kid] = tambahan.get(kid, 0) + 1
    _tambah_ke_draf(conn, periode_demo(cfg), negara, tambahan)
    total = sum(tambahan.values())
    return hasil(True, f"{total} putar dummy dibuat untuk {n_pelanggan} pelanggan aktif ({len(tambahan)} lagu)",
                 {"jumlah_pelanggan": n_pelanggan, "total_putar": total, "jumlah_lagu": len(tambahan)})


def rekap_putar(conn, cfg, negara="ID", periode=None):
    """Isi halaman Tutup bulan: rekap terakhir periode ini (draf, gagal, atau terkirim)."""
    periode = periode or periode_demo(cfg)
    row = conn.execute("SELECT id, isi_json, status, alasan_error, waktu_percobaan FROM panggilan_keluar "
                       "WHERE mitra='scm' AND ref=? ORDER BY (status='draf') DESC, id DESC LIMIT 1",
                       (_ref_rekap(periode, negara),)).fetchone()
    items = json.loads(row["isi_json"])["items"] if row else []
    data = {"periode": periode, "negara": negara, "ref": _ref_rekap(periode, negara),
            "status": row["status"] if row else "kosong", "antre_id": row["id"] if row else None,
            "alasan_error": row["alasan_error"] if row else None,
            "items": [{"konten_id": i["id_lagu"], "jumlah_putar": i["jumlah_pemutaran"]} for i in items],
            "total_putar": sum(i["jumlah_pemutaran"] for i in items)}
    return hasil(True, f"{data['total_putar']} putar, {len(items)} lagu ({data['status']})", data)


def kirim_rekap(conn, cfg, negara="ID", periode=None):
    """Tombol Kirim rekap putar: POST /v1/pemutaran/rekap ke SCM, SCM menghitung royalti."""
    periode = periode or periode_demo(cfg)
    row = _draf(conn, periode, negara)
    if row is None:
        return hasil(False, "Belum ada putaran baru untuk direkap periode ini")
    isi = json.loads(row["isi_json"])
    h = klien_keluar.panggil(conn, cfg, "scm", "POST", PATH_REKAP, isi, ref=isi["id_rekap"], antre_id=row["id"])
    if h.ok:
        d = h.data if isinstance(h.data, dict) else {}
        ditolak = d.get("ditolak") or []
        pesan = ("Rekap sudah pernah diterima SCM" if h.duplikat else
                 f"Rekap terkirim: {d.get('jumlah_diterima', len(isi['items']))} lagu diterima, {len(ditolak)} ditolak")
        return hasil(True, pesan, d)
    if h.antre_id:
        return hasil(False, f"{h.error}. Rekap tersimpan di antrean, klik Kirim ulang.", h.data)
    # ditolak permanen (mis. semua item ditolak): kembalikan baris ke draf supaya bisa diperbaiki/dikirim lagi
    with conn:
        conn.execute("UPDATE panggilan_keluar SET status='draf' WHERE id=?", (row["id"],))
    return hasil(False, f"Rekap ditolak SCM: {h.error}", h.data)
