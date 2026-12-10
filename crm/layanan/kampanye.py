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


def cek_status(conn, cfg, kampanye_id):
    """Tombol Cek status: GET /v1/tugas/{id} di HRM (baru/dikerjakan/selesai dan karyawan yang mengerjakan).
    Status tidak disimpan di CRM, selalu diminta ke HRM."""
    k = conn.execute("SELECT tugas_id, karyawan_id FROM kampanye WHERE kampanye_id=?", (kampanye_id,)).fetchone()
    if k is None or not k["tugas_id"]:
        return hasil(False, f"Kampanye {kampanye_id} belum dikirim ke HRM")
    tid = k["tugas_id"]
    h = klien_keluar.panggil(conn, cfg, "hrm", "GET", f"/v1/tugas/{tid}", antre=False)
    # HRM direset: tugas tidak ada lagi (404 dari HRM sendiri) atau nomornya sudah dipakai ref lain
    hilang = (h.status == 404 and tid in str((h.body or {}).get("error") or "")) or (
        h.ok and isinstance(h.data, dict) and h.data.get("ref") not in (None, kampanye_id))
    if hilang:
        with conn:
            conn.execute("UPDATE kampanye SET tugas_id=NULL WHERE kampanye_id=?", (kampanye_id,))
        return hasil(False, f"Tugas {tid} tidak ada lagi di HRM untuk {kampanye_id} (HRM direset?). "
                            "Silakan kirim ulang kampanye ini.")
    if not h.ok:
        return hasil(False, f"Status tugas tidak bisa diambil: {h.error}")
    d = h.data
    if not isinstance(d, dict):
        return hasil(False, f"Jawaban HRM untuk {tid} tidak terbaca")
    if d.get("karyawan_id") and d["karyawan_id"] != k["karyawan_id"]:
        with conn:
            conn.execute("UPDATE kampanye SET karyawan_id=? WHERE kampanye_id=?", (d["karyawan_id"], kampanye_id))
    oleh = d.get("nama_karyawan") or d.get("karyawan_id") or "-"
    return hasil(True, f"{tid}: {d.get('status') or '-'}, dikerjakan {oleh}",
                 {x: d.get(x) for x in ("tugas_id", "status", "karyawan_id", "nama_karyawan", "tenggat")})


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
