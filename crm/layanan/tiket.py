"""Tiket support dan eskalasi ke HRM (langkah 5). CRM hanya mencatat tiket; penanganannya oleh karyawan
yang dipilih HRM. Nama karyawan tidak disimpan, selalu diminta ke HRM lewat karyawan_id / tugas_id."""
from datetime import date, datetime, timedelta

from crm import klien_keluar
from crm.layanan import hari_ini, hasil, nomor_berikut

SLA_HARI = {"tinggi": 1, "normal": 3, "rendah": 7}  # Tabel 2.11 proposal; dipakai juga untuk tenggat tugas HRM


def tenggat_sla(tiket):
    mulai = (tiket["dibuat_pada"] or hari_ini())[:10]
    return (date.fromisoformat(mulai) + timedelta(days=SLA_HARI.get(tiket["prioritas"], 3))).isoformat()


def _ubah_status(conn, tiket_id, lama, baru):
    conn.execute("UPDATE tiket SET status=? WHERE tiket_id=?", (baru, tiket_id))
    conn.execute("INSERT INTO riwayat_tiket (tiket_id, status_lama, status_baru, waktu) VALUES (?,?,?,?)",
                 (tiket_id, lama, baru, datetime.now().isoformat(timespec="seconds")))


def daftar_tiket(conn):
    rows = conn.execute(
        """SELECT t.*, p.nama AS nama_pelanggan FROM tiket t LEFT JOIN pelanggan p USING (pelanggan_id)
            ORDER BY t.tiket_id DESC""").fetchall()
    data = [{**dict(r), "tenggat_sla": tenggat_sla(r)} for r in rows]
    return hasil(True, f"{len(data)} keluhan", data)


def riwayat(conn, tiket_id):
    rows = conn.execute("SELECT status_lama, status_baru, waktu FROM riwayat_tiket WHERE tiket_id=? ORDER BY id",
                        (tiket_id,)).fetchall()
    return hasil(True, f"{len(rows)} perubahan", [dict(r) for r in rows])


def buat_tiket(conn, pelanggan_id, judul, prioritas="normal"):
    judul = str(judul or "").strip()
    if not judul:
        return hasil(False, "Judul keluhan wajib diisi")
    if prioritas not in SLA_HARI:
        return hasil(False, f"Prioritas harus salah satu dari: {', '.join(SLA_HARI)}")
    if not conn.execute("SELECT 1 FROM pelanggan WHERE pelanggan_id=?", (pelanggan_id,)).fetchone():
        return hasil(False, f"Pelanggan {pelanggan_id} tidak ditemukan")
    tiket_id = nomor_berikut(conn, "tiket", "tiket_id", "TIK-")
    with conn:
        conn.execute("INSERT INTO tiket (tiket_id, pelanggan_id, judul, status, prioritas, dibuat_pada) "
                     "VALUES (?,?,?, 'terbuka', ?, ?)",
                     (tiket_id, pelanggan_id, judul, prioritas, datetime.now().isoformat(timespec="seconds")))
        conn.execute("INSERT INTO riwayat_tiket (tiket_id, status_lama, status_baru, waktu) VALUES (?,?,?,?)",
                     (tiket_id, None, "terbuka", datetime.now().isoformat(timespec="seconds")))
    return hasil(True, f"Keluhan {tiket_id} dibuat", {"tiket_id": tiket_id})


def terapkan_tugas(conn, cfg, tiket_id, data):
    """Simpan jawaban HRM ke tiket. Jawaban 409 HRM hanya berisi tugas_id, jadi karyawan diambil
    lewat GET /v1/tugas/{id}."""
    data = data if isinstance(data, dict) else {}
    tugas_id, karyawan_id, nama = data.get("tugas_id"), data.get("karyawan_id"), data.get("nama_karyawan")
    if tugas_id and not karyawan_id:
        h = klien_keluar.panggil(conn, cfg, "hrm", "GET", f"/v1/tugas/{tugas_id}", antre=False)
        if h.ok and isinstance(h.data, dict):
            karyawan_id, nama = h.data.get("karyawan_id"), h.data.get("nama_karyawan")
    if not tugas_id:
        return None
    t = conn.execute("SELECT status FROM tiket WHERE tiket_id=?", (tiket_id,)).fetchone()
    with conn:
        conn.execute("UPDATE tiket SET tugas_id=?, karyawan_id=? WHERE tiket_id=?", (tugas_id, karyawan_id, tiket_id))
        if t and t["status"] == "terbuka":
            _ubah_status(conn, tiket_id, "terbuka", "ditangani")
    return {"tugas_id": tugas_id, "karyawan_id": karyawan_id, "nama_karyawan": nama}


def eskalasi(conn, cfg, tiket_id):
    """Tombol Eskalasi ke support: POST /v1/tugas ke HRM divisi SUP, ref = nomor tiket. Hanya sekali per tiket."""
    t = conn.execute("SELECT * FROM tiket WHERE tiket_id=?", (tiket_id,)).fetchone()
    if t is None:
        return hasil(False, f"Keluhan {tiket_id} tidak ditemukan")
    if t["tugas_id"]:
        return hasil(False, f"Keluhan {tiket_id} sudah dieskalasi ({t['tugas_id']})", {"tugas_id": t["tugas_id"]})
    if t["status"] == "selesai":
        return hasil(False, f"Keluhan {tiket_id} sudah selesai")
    isi = {"ref": tiket_id, "dari": cfg.get("client_id_sendiri", "crm"), "divisi": "SUP",
           "tenggat": tenggat_sla(t), "judul": f"Eskalasi tiket {tiket_id}: {t['judul']}"}
    h = klien_keluar.panggil(conn, cfg, "hrm", "POST", "/v1/tugas", isi, ref=tiket_id)
    if h.ok:
        d = terapkan_tugas(conn, cfg, tiket_id, h.data)
        if d is None:
            return hasil(False, f"HRM menjawab {h.status} tanpa tugas_id. Coba Eskalasi lagi (HRM akan menjawab 409 "
                                "dengan tugas_id bila tugasnya sudah dibuat).")
        nama = d.get("nama_karyawan") or d.get("karyawan_id")
        awal = "Sudah tercatat di HRM" if h.duplikat else "Tugas dibuat di HRM"
        return hasil(True, f"{awal}: {d['tugas_id']}, ditangani {nama}", d)
    if h.antre_id:
        return hasil(False, f"{h.error}. Keluhan tetap terbuka, eskalasi masuk antrean Kirim ulang.", {"antre_id": h.antre_id})
    return hasil(False, f"HRM menolak eskalasi: {h.error}")


def refresh_status_tugas(conn, cfg, tiket_id):
    """GET /v1/tugas/{id} di HRM: status baru/dikerjakan/selesai dan nama karyawan yang menangani."""
    t = conn.execute("SELECT tugas_id, karyawan_id FROM tiket WHERE tiket_id=?", (tiket_id,)).fetchone()
    if t is None or not t["tugas_id"]:
        return hasil(False, f"Keluhan {tiket_id} belum dieskalasi")
    tid = t["tugas_id"]
    h = klien_keluar.panggil(conn, cfg, "hrm", "GET", f"/v1/tugas/{tid}", antre=False)
    # HRM direset: tugas_id ini tidak ada lagi (404 dari HRM sendiri, bukan ngrok) atau sudah dipakai ref lain.
    hilang = (h.status == 404 and tid in str((h.body or {}).get("error") or "")) or (
        h.ok and isinstance(h.data, dict) and h.data.get("ref") not in (None, tiket_id))
    if hilang:
        with conn:
            conn.execute("UPDATE tiket SET tugas_id=NULL, karyawan_id=NULL WHERE tiket_id=?", (tiket_id,))
        return hasil(False, f"Tugas {tid} tidak ada lagi di HRM untuk {tiket_id} (HRM direset?). "
                            "Silakan eskalasi ulang keluhan ini.")
    if not h.ok:
        return hasil(False, f"Status tugas tidak bisa diambil: {h.error}")
    d = h.data
    if not isinstance(d, dict):
        return hasil(False, f"Jawaban HRM untuk {tid} tidak terbaca")
    if d.get("karyawan_id") and d["karyawan_id"] != t["karyawan_id"]:
        with conn:
            conn.execute("UPDATE tiket SET karyawan_id=? WHERE tiket_id=?", (d["karyawan_id"], tiket_id))
    return hasil(True, f"{t['tugas_id']}: {d.get('status')}", {k: d.get(k) for k in
                 ("tugas_id", "status", "karyawan_id", "nama_karyawan", "tenggat")})


def tutup_tiket(conn, cfg, tiket_id):
    """Tiket yang dieskalasi hanya bisa ditutup setelah tugas HRM selesai."""
    t = conn.execute("SELECT status, tugas_id FROM tiket WHERE tiket_id=?", (tiket_id,)).fetchone()
    if t is None:
        return hasil(False, f"Keluhan {tiket_id} tidak ditemukan")
    if t["status"] == "selesai":
        return hasil(True, f"Keluhan {tiket_id} sudah selesai")
    if t["tugas_id"]:
        s = refresh_status_tugas(conn, cfg, tiket_id)
        if not s["ok"]:
            return s
        if s["data"]["status"] != "selesai":
            return hasil(False, f"Tugas {t['tugas_id']} di HRM masih {s['data']['status']}, keluhan belum bisa ditutup")
    with conn:
        _ubah_status(conn, tiket_id, t["status"], "selesai")
    return hasil(True, f"Keluhan {tiket_id} ditutup")


def nama_karyawan(conn, cfg, karyawan_id):
    """GET /v1/karyawan/{id} di HRM."""
    if not karyawan_id:
        return hasil(False, "Belum ada karyawan")
    h = klien_keluar.panggil(conn, cfg, "hrm", "GET", f"/v1/karyawan/{karyawan_id}", antre=False)
    if not h.ok or not isinstance(h.data, dict):
        return hasil(False, f"Nama karyawan tidak bisa diambil: {h.error or 'jawaban HRM tidak terbaca'}",
                     {"karyawan_id": karyawan_id})
    return hasil(True, h.data.get("nama") or karyawan_id, h.data)
