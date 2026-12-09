"""Fitur B: tanda SLA tiket (proposal 2.4.3, Tabel 2.11).

Tenggat dihitung di crm/layanan/tiket.py (tenggat_sla, SLA_HARI). Modul ini menentukan tandanya:
dalam_sla, mendekati_tenggat (sisa 1 hari atau kurang), terlambat, atau selesai.
Eskalasi satu kali per tiket dijaga di tiket.eskalasi (tombol mati setelah tugas_id tersimpan).
"""
from datetime import date

from crm.layanan import hari_ini, hasil
from crm.layanan.tiket import daftar_tiket

HARI_MENDEKATI = 1

LABEL = {"dalam_sla": "Dalam SLA", "mendekati_tenggat": "Mendekati tenggat",
         "terlambat": "Terlambat", "selesai": "Selesai"}


def tanda_sla(tiket, acuan=None):
    """tiket: dict/Row dengan status dan tenggat_sla (YYYY-MM-DD)."""
    if tiket["status"] == "selesai":
        return "selesai"
    sisa = (date.fromisoformat(tiket["tenggat_sla"]) - date.fromisoformat(acuan or hari_ini())).days
    if sisa < 0:
        return "terlambat"
    return "mendekati_tenggat" if sisa <= HARI_MENDEKATI else "dalam_sla"


def tiket_dengan_sla(conn, acuan=None):
    """Daftar tiket + tanda_sla + label + bisa_eskalasi (belum punya tugas_id dan belum selesai)."""
    data = []
    for t in daftar_tiket(conn)["data"]:
        tanda = tanda_sla(t, acuan)
        data.append({**t, "tanda_sla": tanda, "label_sla": LABEL[tanda],
                     "bisa_eskalasi": not t["tugas_id"] and t["status"] != "selesai"})
    return hasil(True, f"{len(data)} tiket", data)
