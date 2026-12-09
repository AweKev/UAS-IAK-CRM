"""Token Bearer untuk panggilan masuk ke /v1 (KF-01): client_id + client_secret ditukar token 15 menit."""
import hmac
import secrets
from datetime import datetime, timedelta

from crm.db import hash_secret

UMUR_TOKEN_DETIK = 900


def _sekarang():
    return datetime.now()


def terbitkan_token(conn, client_id, client_secret):
    """Kembalikan dict token, atau None bila client_id/secret salah."""
    row = conn.execute("SELECT secret_hash FROM mitra WHERE mitra_id=?", (client_id,)).fetchone()
    if row is None or not hmac.compare_digest(row["secret_hash"], hash_secret(client_secret)):
        return None
    token = secrets.token_urlsafe(32)
    kedaluwarsa = (_sekarang() + timedelta(seconds=UMUR_TOKEN_DETIK)).isoformat(timespec="seconds")
    with conn:
        conn.execute("DELETE FROM token WHERE kedaluwarsa < ?", (_sekarang().isoformat(timespec="seconds"),))
        conn.execute("INSERT INTO token (token, mitra_id, kedaluwarsa) VALUES (?,?,?)", (token, client_id, kedaluwarsa))
    return {"access_token": token, "token_type": "Bearer", "expires_in": UMUR_TOKEN_DETIK}


def mitra_dari_token(conn, header_authorization):
    """Kembalikan (mitra_id, None) bila token sah, atau (None, alasan) bila tidak."""
    h = header_authorization or ""
    if not h.lower().startswith("bearer ") or not h[7:].strip():
        return None, "Token tidak ada. Kirim header Authorization: Bearer <token>"
    row = conn.execute("SELECT mitra_id, kedaluwarsa FROM token WHERE token=?", (h[7:].strip(),)).fetchone()
    if row is None:
        return None, "Token tidak dikenal"
    if row["kedaluwarsa"] < _sekarang().isoformat(timespec="seconds"):
        return None, "Token sudah kedaluwarsa, minta token baru lewat POST /oauth/token"
    return row["mitra_id"], None
