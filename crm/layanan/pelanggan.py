"""Pelanggan, langganan, dan invoice ke Keuangan (langkah 1 skenario demo)."""
from datetime import date, timedelta

from crm import klien_keluar
from crm.layanan import hari_ini, hasil, nomor_berikut, periode_demo

JATUH_TEMPO_HARI = 7


def daftar_pelanggan(conn):
    rows = conn.execute(
        """SELECT p.pelanggan_id, p.nama, p.email, p.kota, p.negara, p.tanggal_daftar, p.status AS status_pelanggan,
                  l.langganan_id, l.paket_id, k.nama AS nama_paket, k.harga, l.mulai, l.status, l.invoice_id
             FROM pelanggan p
             LEFT JOIN langganan l ON l.pelanggan_id = p.pelanggan_id
             LEFT JOIN paket k ON k.paket_id = l.paket_id
            ORDER BY p.pelanggan_id DESC""").fetchall()
    return hasil(True, f"{len(rows)} pelanggan", [dict(r) for r in rows])


def daftar_paket(conn):
    rows = conn.execute("SELECT paket_id, nama, harga, maks_akun FROM paket ORDER BY harga").fetchall()
    return hasil(True, f"{len(rows)} paket", [dict(r) for r in rows])


def daftar_langganan(conn, cfg, nama, email, kota, paket_id, negara="ID"):
    """Form Daftar langganan: buat pelanggan + langganan. Free langsung aktif; berbayar menunggu_bayar
    lalu invoice dikirim ke Keuangan. Kalau Keuangan gagal, data tetap tersimpan dan masuk antrean."""
    nama, email, kota = (str(x or "").strip() for x in (nama, email, kota))
    if not nama or not email or "@" not in email:
        return hasil(False, "Nama dan email yang valid wajib diisi")
    paket = conn.execute("SELECT paket_id, harga FROM paket WHERE paket_id = ?", (paket_id,)).fetchone()
    if paket is None:
        return hasil(False, f"Paket {paket_id} tidak dikenal")

    pelanggan_id = nomor_berikut(conn, "pelanggan", "pelanggan_id", "CUST-")
    langganan_id = nomor_berikut(conn, "langganan", "langganan_id", "SUB-")
    status = "aktif" if paket["harga"] == 0 else "menunggu_bayar"
    with conn:
        conn.execute("INSERT INTO pelanggan (pelanggan_id, nama, email, kota, negara, tanggal_daftar, status) "
                     "VALUES (?,?,?,?,?,?, 'aktif')", (pelanggan_id, nama, email, kota, negara, hari_ini()))
        conn.execute("INSERT INTO langganan (langganan_id, pelanggan_id, paket_id, mulai, status) VALUES (?,?,?,?,?)",
                     (langganan_id, pelanggan_id, paket_id, hari_ini(), status))
    data = {"pelanggan_id": pelanggan_id, "langganan_id": langganan_id, "status": status}
    if status == "aktif":
        return hasil(True, f"{pelanggan_id} terdaftar di {paket_id}, langsung aktif (tanpa invoice)", data)
    inv = kirim_invoice(conn, cfg, langganan_id)
    data.update(inv["data"] or {})
    return hasil(inv["ok"], f"{pelanggan_id} / {langganan_id} tersimpan (menunggu_bayar). {inv['pesan']}", data)


def _isi_invoice(conn, langganan_id, periode):
    row = conn.execute(
        """SELECT l.langganan_id, l.pelanggan_id, p.nama, l.paket_id, k.harga
             FROM langganan l JOIN pelanggan p USING (pelanggan_id) JOIN paket k ON k.paket_id = l.paket_id
            WHERE l.langganan_id = ?""", (langganan_id,)).fetchone()
    if row is None:
        return None
    return {"ref": f"{row['langganan_id']}-{periode}", "langganan_id": row["langganan_id"],
            "pelanggan_id": row["pelanggan_id"], "nama_pelanggan": row["nama"], "paket_id": row["paket_id"],
            "periode": periode, "jumlah": int(row["harga"]),
            "jatuh_tempo": (date.today() + timedelta(days=JATUH_TEMPO_HARI)).isoformat()}


def terapkan_invoice(conn, langganan_id, data):
    """Simpan invoice_id dari jawaban Keuangan (201 maupun 409)."""
    invoice_id = (data or {}).get("invoice_id") if isinstance(data, dict) else None
    if invoice_id:
        with conn:
            conn.execute("UPDATE langganan SET invoice_id = ? WHERE langganan_id = ?", (invoice_id, langganan_id))
    return invoice_id


def kirim_invoice(conn, cfg, langganan_id, periode=None):
    """POST /v1/invoice ke Keuangan dengan ref SUB-xxxx-periode. Aman diulang (409 = sudah tercatat)."""
    periode = periode or periode_demo(cfg)
    isi = _isi_invoice(conn, langganan_id, periode)
    if isi is None:
        return hasil(False, f"Langganan {langganan_id} tidak ditemukan")
    if isi["jumlah"] == 0:
        return hasil(True, "Paket Free tidak memerlukan invoice", {"langganan_id": langganan_id})
    h = klien_keluar.panggil(conn, cfg, "keuangan", "POST", "/v1/invoice", isi, ref=isi["ref"])
    data = {"langganan_id": langganan_id, "ref": isi["ref"], "jumlah": isi["jumlah"], "antre_id": h.antre_id,
            "invoice_id": None, "status_kirim": "gagal"}
    if h.ok:
        data["invoice_id"] = terapkan_invoice(conn, langganan_id, h.data)
        data["status_kirim"] = "sudah_tercatat" if h.duplikat else "terkirim"
        pesan = (f"Sudah tercatat di Keuangan ({data['invoice_id']})" if h.duplikat
                 else f"Invoice {data['invoice_id']} dibuat di Keuangan")
        return hasil(True, pesan, data)
    if h.antre_id:
        return hasil(False, f"{h.error}. Tersimpan di antrean, klik Kirim ulang.", data)
    return hasil(False, h.error, data)


def kirim_tagihan_bulanan(conn, cfg, periode=None, langganan_ids=None):
    """Kirim invoice untuk langganan aktif berbayar (semua, atau hanya `langganan_ids` yang dipilih di checklist).
    Yang sudah tercatat dijawab 409 dan dihitung."""
    periode = periode or periode_demo(cfg)
    ids = [r[0] for r in conn.execute(
        "SELECT l.langganan_id FROM langganan l JOIN paket k ON k.paket_id = l.paket_id "
        "WHERE l.status = 'aktif' AND k.harga > 0 ORDER BY l.langganan_id")]
    if langganan_ids is not None:
        pilih = set(langganan_ids)
        ids = [i for i in ids if i in pilih]
        if not ids:
            return hasil(False, "Pilih minimal satu langganan berbayar aktif untuk ditagih")
    ringkas = {"periode": periode, "terkirim": 0, "sudah_tercatat": 0, "gagal": 0, "total_jumlah": 0, "rincian": []}
    for lid in ids:
        r = kirim_invoice(conn, cfg, lid, periode)
        d = r["data"] or {}
        ringkas["rincian"].append({**d, "pesan": r["pesan"]})
        if r["ok"]:
            ringkas[d["status_kirim"]] += 1
            ringkas["total_jumlah"] += d["jumlah"]
        else:
            ringkas["gagal"] += 1
    total = f"{ringkas['total_jumlah']:,}".replace(",", ".")
    pesan = (f"Tagihan {periode}: {ringkas['terkirim']} terkirim, {ringkas['sudah_tercatat']} sudah tercatat, "
             f"{ringkas['gagal']} gagal. Total Rp{total}")
    return hasil(ringkas["gagal"] == 0, pesan, ringkas)
