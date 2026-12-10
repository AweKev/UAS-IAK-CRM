"""Pembantu Nyalakan.bat.

    python skrip/setup.py atur     -> tanya domain ngrok + URL/secret kelompok lain, tulis config.json
    python skrip/setup.py ringkas  -> tampilkan alamat publik, secret untuk dibagikan, status koneksi
"""
import json
import secrets
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config.json"
CONTOH = ROOT / "config.contoh.json"
PORT = 5101
NAMA = {"keuangan": "Keuangan", "hrm": "HRM", "scm": "SCM"}


def muat():
    return json.loads((CONFIG if CONFIG.exists() else CONTOH).read_text(encoding="utf-8"))


def tanya(label, bawaan="", wajib=False, contoh=""):
    petunjuk = f" [{bawaan}]" if bawaan else (f" (contoh: {contoh})" if contoh else "")
    while True:
        try:
            isi = input(f"  {label}{petunjuk}: ").strip()
        except EOFError:
            isi = ""
        isi = isi or bawaan
        if isi or not wajib:
            return isi
        print("  Wajib diisi.")


def rapikan_url(url):
    url = url.strip().rstrip("/")
    if url and "://" not in url:
        url = "https://" + url
    return url


def atur():
    cfg = muat()
    print("\n1. Alamat ngrok CRM (kita)")
    print("  Domain statis gratis ada di dashboard.ngrok.com > Domains. Kosongkan untuk alamat acak.")
    domain = tanya("Domain ngrok", cfg.get("_setup", {}).get("ngrok_domain", ""), contoh="crm-kel9.ngrok-free.dev")
    domain = domain.replace("https://", "").replace("http://", "").strip("/")

    print("\n2. Server kelompok lain")
    print("  Isi alamat ngrok tiap kelompok dan secret yang MEREKA berikan untuk client_id 'crm'.")
    print("  Enter = pakai nilai di dalam kurung.")
    mitra = cfg.setdefault("mitra", {})
    for nama in ("keuangan", "hrm", "scm"):
        m = mitra.get(nama, {})
        print(f"\n  {NAMA[nama]}")
        url = rapikan_url(tanya("URL", m.get("base_url", ""), wajib=True))
        if nama == "scm":  # SCM tidak memakai OAuth, hanya token tetap SCM_API_TOKEN
            token = tanya("Token API dari SCM (SCM_API_TOKEN)", m.get("api_token", ""), wajib=True)
            mitra[nama] = {"base_url": url, "api_token": token, "auth": "token"}
        else:
            lama = m.get("client_secret", "")
            lama = "" if lama.startswith(("isi-", "dev-")) else lama
            mitra[nama] = {"base_url": url, "client_secret": tanya(f"Secret dari {NAMA[nama]} untuk client_id 'crm'", lama, wajib=True)}

    # Secret yang kita berikan ke kelompok lain: dibuat acak sekali, lalu dipakai terus.
    masuk = cfg.setdefault("klien_masuk", {})
    for k in ("keuangan", "scm", "hrm", "demo"):
        if not masuk.get(k) or str(masuk[k]).startswith(("ganti-", "dev-")):
            masuk[k] = secrets.token_urlsafe(24)

    cfg["_setup"] = {"ngrok_domain": domain}
    cfg["_catatan"] = "Dibuat oleh Nyalakan.bat. Jangan di-push (ada di .gitignore)."
    CONFIG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("\n  config.json tersimpan.")


def _get(url, timeout=3):
    req = urllib.request.Request(url, headers={"ngrok-skip-browser-warning": "true"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return None


def alamat_publik():
    try:
        with urllib.request.urlopen("http://127.0.0.1:4040/api/tunnels", timeout=1) as r:
            for t in json.load(r).get("tunnels", []):
                if t.get("public_url", "").startswith("https://"):
                    return t["public_url"]
    except Exception:
        pass
    return None


def ringkas():
    cfg = muat()
    publik = alamat_publik()
    print("\n" + "-" * 64 + "\n  Server CRM")
    print(f"  Tampilan      http://127.0.0.1:{PORT}/ui/")
    print(f"  Alamat publik {publik or 'ngrok belum jalan, lihat instance/run/ngrok.log'}")
    print("\n  Bagikan ke kelompok lain (secara pribadi), bersama alamat publik di atas:")
    for k in ("keuangan", "scm", "hrm", "demo"):
        print(f"    {k:<9} {cfg['klien_masuk'].get(k, '-')}")
    print("\n  Koneksi ke kelompok lain")
    for nama in ("keuangan", "hrm", "scm"):
        m = cfg["mitra"].get(nama, {})
        ok = m.get("base_url") and _get(m["base_url"].rstrip("/") + "/v1/health") == 200
        print(f"    {NAMA[nama]:<9} {'terhubung' if ok else 'belum terhubung'}  {m.get('base_url', '-')}")
    print("-" * 64 + "\n")


if __name__ == "__main__":
    {"atur": atur, "ringkas": ringkas}[sys.argv[1] if len(sys.argv) > 1 else "atur"]()
