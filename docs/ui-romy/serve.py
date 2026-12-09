"""Pratinjau tampilan CRM (mockup Stitch) di komputer lokal. Tanpa dependensi.
Jalankan: python serve.py   lalu buka http://localhost:5000
Perlu internet (Tailwind, font, ikon dimuat dari CDN)."""
import re, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DIR = Path(__file__).parent / "halaman"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
RUTE = {  # url -> (berkas, label menu aktif)
    "/": ("ringkasan_crm_musik", "Ringkasan"),
    "/ringkasan-peta": ("ringkasan_peta_integrasi_crm_musik", "Ringkasan"),
    "/pelanggan": ("pelanggan_crm_musik", "Pelanggan"),
    "/pelanggan-360": ("pelanggan_dock_360_crm_musik", "Pelanggan"),
    "/katalog": ("katalog_crm_musik", "Katalog"),
    "/tutup-bulan": ("tutup_bulan_crm_musik", "Tutup bulan"),
    "/segmentasi": ("segmentasi_crm_musik", "Segmentasi"),
    "/log-api": ("log_api_crm_musik", "Log API"),
    "/tiket": ("tiket_crm_musik", "Tiket"),
}
MENU = {"Ringkasan": "/", "Pelanggan": "/pelanggan", "Katalog": "/katalog",
        "Tutup bulan": "/tutup-bulan", "Tiket": "/tiket", "Segmentasi": "/segmentasi", "Log API": "/log-api"}
LINK = re.compile(r'<a href="#"([^>]*)>(.*?)</a>', re.S)

def pasang_menu(html):
    def ganti(m):
        label = re.search(r'label-md">([^<]+)<', m.group(2))
        url = MENU.get(label.group(1).strip()) if label else None
        return f'<a href="{url}"{m.group(1)}>{m.group(2)}</a>' if url else m.group(0)
    html = LINK.sub(ganti, html)
    return html.replace("../log-api/LogApi.html", "/log-api")

TIKET = """<!doctype html><meta charset=utf-8><title>Tiket</title><body style="background:#12100E;color:#FAF8F5;font-family:system-ui;padding:48px">
<h1>Tiket</h1><p>Halaman ini belum dirancang (belum ada desainnya).</p><p><a style="color:#60A5FA" href="/">Kembali ke Ringkasan</a></p>"""

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0].rstrip("/") or "/"
        if path not in RUTE:
            self.send_error(404); return
        nama, _ = RUTE[path]
        body = TIKET if nama is None else pasang_menu((DIR / f"{nama}.html").read_text(encoding="utf-8"))
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers(); self.wfile.write(data)
    def log_message(self, *a): pass

if __name__ == "__main__":
    print(f"CRM pratinjau jalan di http://localhost:{PORT}  (Ctrl+C untuk berhenti)")
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
