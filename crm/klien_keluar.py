"""Klien keluar CRM: satu pintu untuk memanggil Keuangan, HRM, dan SCM.

Tugasnya:
- Token: Keuangan dan HRM memakai POST /oauth/token (15 menit, disimpan di memori dan diminta
  ulang 30 detik sebelum habis atau saat dijawab 401). SCM memakai token statis dari config.
- Header ngrok-skip-browser-warning di setiap panggilan, timeout dari config (default 10 detik).
- Setiap panggilan dicatat ke tabel log_api (arah keluar).
- Timeout, koneksi ditolak, atau 5xx: panggilan POST/PUT disimpan di tabel panggilan_keluar
  (status 'gagal') supaya bisa dikirim ulang dengan ref dan isi yang sama persis.
- 409 dianggap sukses (data sudah tercatat di mitra), body-nya tetap dikembalikan.
- Adapter SCM: respons SCM dibungkus {"status","pesan","data"} dan error memakai "pesan";
  keduanya diratakan supaya pemanggil cukup membaca Hasil.data dan Hasil.error.

Config yang dipakai (config.json):
  client_id_sendiri, timeout_detik (opsional),
  mitra.keuangan/hrm: base_url, client_secret
  mitra.scm: base_url, api_token
"""
import json
import time
from dataclasses import dataclass, field
from datetime import datetime

import requests

HEADER_NGROK = {"ngrok-skip-browser-warning": "true"}
NAMA_MITRA = {"keuangan": "Keuangan", "hrm": "HRM", "scm": "SCM"}
MITRA_OAUTH = ("keuangan", "hrm")

# (mitra, base_url, secret) -> (token, berlaku_sampai_epoch)
_token_cache = {}


@dataclass
class Hasil:
    ok: bool                 # True bila 2xx atau 409
    status: int              # status HTTP; 502 bila mitra tidak bisa dihubungi
    data: object = None      # body JSON (untuk SCM: isi field "data")
    error: str = ""          # pesan error yang siap ditampilkan
    duplikat: bool = False   # True bila dijawab 409
    antre_id: int = None     # id baris panggilan_keluar bila masuk antrean
    body: dict = field(default_factory=dict)  # body JSON mentah


def _sekarang():
    return datetime.now().isoformat(timespec="seconds")


def _mitra_cfg(cfg, mitra):
    m = (cfg.get("mitra") or {}).get(mitra)
    if not m or not m.get("base_url"):
        raise KeyError(f"Alamat {NAMA_MITRA.get(mitra, mitra)} belum diisi di config.json (mitra.{mitra}.base_url)")
    return m


def _timeout(cfg):
    return cfg.get("timeout_detik", 10)


def _ambil_token(cfg, mitra, paksa_baru=False):
    m = _mitra_cfg(cfg, mitra)
    kunci = (mitra, m["base_url"], m.get("client_secret"))
    simpan = _token_cache.get(kunci)
    if simpan and not paksa_baru and time.time() < simpan[1]:
        return simpan[0]
    r = requests.post(m["base_url"].rstrip("/") + "/oauth/token", headers=HEADER_NGROK, timeout=_timeout(cfg),
                      json={"client_id": cfg.get("client_id_sendiri", "crm"), "client_secret": m.get("client_secret")})
    if _offline(r):
        raise PermissionError(f"{NAMA_MITRA[mitra]} sedang offline (ngrok {_offline(r)})")
    if r.status_code != 200:
        raise PermissionError(f"Token {NAMA_MITRA[mitra]} ditolak ({r.status_code}), cek client_secret di config.json")
    try:
        d = r.json()
        token, umur = d["access_token"], int(d.get("expires_in", 900))
    except (ValueError, TypeError, KeyError, AttributeError):
        raise PermissionError(f"Jawaban token {NAMA_MITRA[mitra]} tidak berisi access_token yang sah") from None
    _token_cache[kunci] = (token, time.time() + umur - 30)
    return token


def _header(cfg, mitra, paksa_token_baru=False):
    h = dict(HEADER_NGROK)
    if mitra == "scm":
        m = _mitra_cfg(cfg, "scm")
        token = m.get("api_token") or m.get("client_secret", "")
        h.update({"Authorization": f"Bearer {token}", "X-API-Key": token, "X-Client-System": "CRM"})
    else:
        h["Authorization"] = f"Bearer {_ambil_token(cfg, mitra, paksa_token_baru)}"
    return h


def _baca_body(resp):
    try:
        b = resp.json()
    except ValueError:
        return {}, None
    if isinstance(b, dict) and b.get("status") in ("sukses", "error") and ("pesan" in b or "data" in b):
        # format SCM: {"status": "sukses", "pesan", "data"} / {"status": "error", "kode", "pesan"}
        return b, b.get("data", b.get("detail"))
    return (b if isinstance(b, dict) else {"_list": b}), b


def _offline(resp):
    """Kode error ngrok (mis. ERR_NGROK_3200 = endpoint offline) bila jawaban datang dari ngrok, bukan dari
    server mitra. Ngrok menjawab 404/502/503 dengan header Ngrok-Error-Code saat tunnel mitra mati."""
    headers = getattr(resp, "headers", None) or {}
    return headers.get("Ngrok-Error-Code") or headers.get("ngrok-error-code") or ""


def _pesan_error(body, status):
    if isinstance(body, dict):
        return body.get("error") or body.get("pesan") or f"HTTP {status}"
    return f"HTTP {status}"


def catat_log(conn, mitra, endpoint, status_code, hasil, alasan_error, durasi_ms, arah="keluar"):
    """endpoint ditulis lengkap dengan metode, misalnya 'POST /v1/invoice'."""
    conn.execute(
        "INSERT INTO log_api (waktu, arah, mitra, endpoint, status_code, hasil, alasan_error, durasi_ms) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (_sekarang(), arah, mitra, endpoint, status_code, hasil, alasan_error or None, durasi_ms))
    conn.commit()


def _antrekan(conn, mitra, metode, path, body, ref, alasan, antre_id=None):
    isi = json.dumps(body, ensure_ascii=False) if body is not None else None
    if antre_id is None and ref:
        row = conn.execute("SELECT id FROM panggilan_keluar WHERE mitra=? AND ref=? AND endpoint=? AND status='gagal'",
                           (mitra, ref, path)).fetchone()
        antre_id = row[0] if row else None
    if antre_id is None:
        cur = conn.execute(
            "INSERT INTO panggilan_keluar (mitra, endpoint, metode, isi_json, ref, status, percobaan, "
            "waktu_percobaan, alasan_error) VALUES (?,?,?,?,?, 'gagal', 1, ?, ?)",
            (mitra, path, metode, isi, ref, _sekarang(), alasan))
        antre_id = cur.lastrowid
    else:
        conn.execute("UPDATE panggilan_keluar SET status='gagal', percobaan=percobaan+1, waktu_percobaan=?, "
                     "alasan_error=? WHERE id=?", (_sekarang(), alasan, antre_id))
    conn.commit()
    return antre_id


def panggil(conn, cfg, mitra, metode, path, body=None, ref=None, antre=True, antre_id=None):
    """Panggil endpoint mitra. Tidak pernah melempar exception untuk kegagalan jaringan;
    hasilnya selalu objek Hasil. antre=False untuk GET (tidak perlu dikirim ulang)."""
    endpoint = f"{metode} {path}"
    nama = NAMA_MITRA.get(mitra, mitra)
    t0 = time.perf_counter()
    resp, alasan = None, ""
    try:
        m = _mitra_cfg(cfg, mitra)
        url = m["base_url"].rstrip("/") + path
        for percobaan in (1, 2):
            resp = requests.request(metode, url, json=body, timeout=_timeout(cfg),
                                    headers=_header(cfg, mitra, paksa_token_baru=(percobaan == 2)))
            if resp.status_code != 401 or mitra not in MITRA_OAUTH or percobaan == 2:
                break
    except requests.Timeout:
        alasan = f"{nama} tidak menjawab dalam {_timeout(cfg)} detik (timeout)"
    except requests.ConnectionError:
        alasan = f"{nama} tidak dapat dihubungi (koneksi ditolak)"
    except (KeyError, PermissionError) as e:
        alasan = str(e).strip("'\"")
    except requests.RequestException as e:
        alasan = f"{nama} gagal dipanggil: {e.__class__.__name__}"
    durasi = int((time.perf_counter() - t0) * 1000)
    if resp is not None and _offline(resp):  # ngrok mitra mati: diperlakukan seperti koneksi gagal, masuk antrean
        alasan = f"{nama} sedang offline (ngrok {_offline(resp)})"
        resp = None

    if resp is None:  # jaringan gagal atau token tidak bisa didapat
        catat_log(conn, mitra, endpoint, 502, "gagal", alasan, durasi)
        aid = _antrekan(conn, mitra, metode, path, body, ref, alasan, antre_id) if antre else None
        return Hasil(False, 502, error=alasan, antre_id=aid)

    mentah, data = _baca_body(resp)
    s = resp.status_code
    if 200 <= s < 300 or s == 409:
        catat_log(conn, mitra, endpoint, s, "sukses", "duplikat, sudah tercatat" if s == 409 else None, durasi)
        if antre_id is not None:
            conn.execute("UPDATE panggilan_keluar SET status='terkirim', percobaan=percobaan+1, waktu_percobaan=?, "
                         "alasan_error=NULL WHERE id=?", (_sekarang(), antre_id))
            conn.commit()
        return Hasil(True, s, data=data, duplikat=(s == 409), body=mentah)

    alasan = _pesan_error(mentah, s)
    if s == 401:
        alasan = f"{nama} menolak token/secret CRM (401): {alasan}"
    catat_log(conn, mitra, endpoint, s, "gagal", alasan, durasi)
    aid = None
    if s >= 500 and antre:
        aid = _antrekan(conn, mitra, metode, path, body, ref, f"{nama} error {s}: {alasan}", antre_id)
        return Hasil(False, 502, data=data, error=f"{nama} error {s}: {alasan}", antre_id=aid, body=mentah)
    if antre_id is not None:  # kirim ulang ditolak permanen (400/401/404): simpan alasannya
        conn.execute("UPDATE panggilan_keluar SET percobaan=percobaan+1, waktu_percobaan=?, alasan_error=? WHERE id=?",
                     (_sekarang(), alasan, antre_id))
        conn.commit()
    return Hasil(False, s, data=data, error=alasan, body=mentah)


def unduh(conn, cfg, mitra, path):
    """GET file (mis. PDF invoice Keuangan) dari mitra, dengan token yang sama seperti panggil().
    Dicatat ke log_api. Hasil: (bytes, None) atau (None, pesan_error); tidak pernah melempar exception."""
    nama = NAMA_MITRA.get(mitra, mitra)
    t0 = time.perf_counter()
    r, alasan = None, ""
    try:
        url = _mitra_cfg(cfg, mitra)["base_url"].rstrip("/") + path
        for percobaan in (1, 2):
            r = requests.get(url, timeout=_timeout(cfg), headers=_header(cfg, mitra, paksa_token_baru=(percobaan == 2)))
            if r.status_code != 401 or mitra not in MITRA_OAUTH or percobaan == 2:
                break
    except requests.Timeout:
        alasan = f"{nama} tidak menjawab dalam {_timeout(cfg)} detik (timeout)"
    except requests.ConnectionError:
        alasan = f"{nama} tidak dapat dihubungi (koneksi ditolak)"
    except (KeyError, PermissionError) as e:
        alasan = str(e).strip("'\"")
    except requests.RequestException as e:
        alasan = f"{nama} gagal dipanggil: {e.__class__.__name__}"
    durasi = int((time.perf_counter() - t0) * 1000)
    if r is None:
        catat_log(conn, mitra, f"GET {path}", 502, "gagal", alasan, durasi)
        return None, alasan
    if _offline(r):
        alasan = f"{nama} sedang offline (ngrok {_offline(r)})"
        catat_log(conn, mitra, f"GET {path}", 502, "gagal", alasan, durasi)
        return None, alasan
    if r.status_code != 200:
        alasan = _pesan_error(_baca_body(r)[0], r.status_code)
        catat_log(conn, mitra, f"GET {path}", r.status_code, "gagal", alasan, durasi)
        return None, f"{nama} menjawab {r.status_code}: {alasan}"
    catat_log(conn, mitra, f"GET {path}", 200, "sukses", None, durasi)
    return r.content, None


def cek_health(cfg, mitra, timeout=3):
    """GET /v1/health tanpa token, tidak dicatat ke log (sama seperti HRM). Hasil: dict online/ms/pesan."""
    t0 = time.perf_counter()
    try:
        m = _mitra_cfg(cfg, mitra)
        r = requests.get(m["base_url"].rstrip("/") + "/v1/health", headers=HEADER_NGROK, timeout=timeout)
        ms = int((time.perf_counter() - t0) * 1000)
        return {"mitra": mitra, "nama": NAMA_MITRA[mitra], "online": r.status_code == 200, "ms": ms,
                "pesan": "online" if r.status_code == 200 else
                ("offline (ngrok)" if _offline(r) else f"HTTP {r.status_code}")}
    except KeyError as e:
        return {"mitra": mitra, "nama": NAMA_MITRA[mitra], "online": False, "ms": None, "pesan": str(e).strip("'\"")}
    except requests.RequestException as e:
        return {"mitra": mitra, "nama": NAMA_MITRA[mitra], "online": False, "ms": None,
                "pesan": "timeout" if isinstance(e, requests.Timeout) else "tidak dapat dihubungi"}
