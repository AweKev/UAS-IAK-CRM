"""Kampanye ke HRM (Fitur A). CRM hanya mengirim jumlah sasaran sebagai tugas divisi MKT;
perhitungan insentif/gaji ada di HRM. jumlah_sasaran diisi logika segmentasi (crm/fitur_segmentasi.py)."""
from crm import klien_keluar
from crm.layanan import hari_ini, hasil


def daftar_kampanye(conn):
    rows = conn.execute("SELECT * FROM kampanye ORDER BY kampanye_id").fetchall()
    return hasil(True, f"{len(rows)} kampanye", [dict(r) for r in rows])


def terapkan_tugas(conn, kampanye_id, data):
    data = data if isinstance(data, dict) else {}
    if not data.get("tugas_id"):
        return None
    with conn:
        conn.execute("UPDATE kampanye SET tugas_id=?, karyawan_id=COALESCE(?, karyawan_id) WHERE kampanye_id=?",
                     (data["tugas_id"], data.get("karyawan_id"), kampanye_id))
    return {k: data.get(k) for k in ("tugas_id", "karyawan_id", "nama_karyawan")}


def kirim_kampanye(conn, cfg, kampanye_id):
    """POST /v1/tugas ke HRM divisi MKT dengan ref = kampanye_id. Hanya sekali per kampanye."""
    k = conn.execute("SELECT * FROM kampanye WHERE kampanye_id=?", (kampanye_id,)).fetchone()
    if k is None:
        return hasil(False, f"Kampanye {kampanye_id} tidak ditemukan")
    if k["tugas_id"]:
        return hasil(False, f"Kampanye {kampanye_id} sudah dikirim ke HRM ({k['tugas_id']})")
    if k["jumlah_sasaran"] is None:
        return hasil(False, "Jumlah sasaran belum dihitung (jalankan segmentasi dulu)")
    tenggat = k["berakhir"] if k["berakhir"] and k["berakhir"] >= hari_ini() else hari_ini()
    isi = {"ref": kampanye_id, "dari": cfg.get("client_id_sendiri", "crm"), "divisi": "MKT", "tenggat": tenggat,
           "judul": f"Kampanye {kampanye_id} {k['nama']}: {k['jumlah_sasaran']} pelanggan sasaran"}
    h = klien_keluar.panggil(conn, cfg, "hrm", "POST", "/v1/tugas", isi, ref=kampanye_id)
    if h.ok:
        d = terapkan_tugas(conn, kampanye_id, h.data)
        if d is None:
            return hasil(False, f"HRM menjawab {h.status} tanpa tugas_id. Coba Kirim lagi (HRM akan menjawab 409 "
                                "dengan tugas_id bila tugasnya sudah dibuat).")
        awal = "Sudah tercatat di HRM" if h.duplikat else "Kampanye dikirim ke HRM"
        return hasil(True, f"{awal}: {d['tugas_id']}", d)
    if h.antre_id:
        return hasil(False, f"{h.error}. Masuk antrean Kirim ulang.", {"antre_id": h.antre_id})
    return hasil(False, f"HRM menolak kampanye: {h.error}")
