"""Antrean Kirim ulang, panel log API, dan lampu koneksi."""
import json
from concurrent.futures import ThreadPoolExecutor

from crm import klien_keluar
from crm.layanan import hasil, kampanye, pelanggan, tiket


def daftar_antrean(conn, semua=False):
    """Default hanya yang gagal (yang bisa dikirim ulang). semua=True ikut draf rekap dan yang terkirim."""
    sql = "SELECT * FROM panggilan_keluar" + ("" if semua else " WHERE status='gagal'") + " ORDER BY id DESC"
    rows = conn.execute(sql).fetchall()
    return hasil(True, f"{len(rows)} panggilan", [dict(r) for r in rows])


def _terapkan(conn, cfg, row, isi, data):
    """Setelah kirim ulang sukses, hasilnya disimpan sama seperti pengiriman pertama."""
    if row["endpoint"] == "/v1/invoice":
        pelanggan.terapkan_invoice(conn, isi["langganan_id"], data)
    elif row["endpoint"] == "/v1/tugas" and str(row["ref"]).startswith("TIK-"):
        tiket.terapkan_tugas(conn, cfg, row["ref"], data)
    elif row["endpoint"] == "/v1/tugas" and str(row["ref"]).startswith("CMP-"):
        kampanye.terapkan_tugas(conn, row["ref"], data)


def kirim_ulang(conn, cfg, antre_id):
    """Kirim ulang dengan ref dan isi yang sama persis, jadi mitra menjawab 409 bila sebenarnya sudah sampai."""
    row = conn.execute("SELECT * FROM panggilan_keluar WHERE id=?", (antre_id,)).fetchone()
    if row is None:
        return hasil(False, f"Antrean #{antre_id} tidak ditemukan")
    if row["status"] != "gagal":
        return hasil(False, f"Antrean #{antre_id} berstatus {row['status']}, tidak perlu dikirim ulang")
    isi = json.loads(row["isi_json"]) if row["isi_json"] else None
    h = klien_keluar.panggil(conn, cfg, row["mitra"], row["metode"], row["endpoint"], isi, ref=row["ref"],
                             antre_id=row["id"])
    nama = klien_keluar.NAMA_MITRA.get(row["mitra"], row["mitra"])
    if h.ok:
        _terapkan(conn, cfg, row, isi, h.data)
        awal = "sudah tercatat sebelumnya (409)" if h.duplikat else "berhasil"
        return hasil(True, f"Kirim ulang {row['ref']} ke {nama} {awal}", h.data)
    return hasil(False, f"Kirim ulang {row['ref']} gagal: {h.error}", h.data)


def kirim_ulang_semua(conn, cfg):
    ids = [r[0] for r in conn.execute("SELECT id FROM panggilan_keluar WHERE status='gagal' ORDER BY id")]
    hasil_semua = [kirim_ulang(conn, cfg, i) for i in ids]
    berhasil = sum(r["ok"] for r in hasil_semua)
    return hasil(berhasil == len(ids), f"{berhasil} dari {len(ids)} berhasil dikirim ulang", hasil_semua)


def daftar_log(conn, batas=100, arah=None, mitra=None):
    sql, arg = "SELECT * FROM log_api WHERE 1=1", []
    if arah:
        sql += " AND arah=?"
        arg.append(arah)
    if mitra:
        sql += " AND mitra=?"
        arg.append(mitra)
    rows = conn.execute(sql + " ORDER BY id DESC LIMIT ?", (*arg, batas)).fetchall()
    return hasil(True, f"{len(rows)} log", [dict(r) for r in rows])


def status_koneksi(cfg):
    """Lampu koneksi: GET /v1/health ke ketiga mitra secara paralel (timeout 3 detik)."""
    with ThreadPoolExecutor(max_workers=3) as ex:
        data = list(ex.map(lambda m: klien_keluar.cek_health(cfg, m), ("scm", "hrm", "keuangan")))
    online = sum(d["online"] for d in data)
    return hasil(online == 3, f"{online} dari 3 mitra online", data)
