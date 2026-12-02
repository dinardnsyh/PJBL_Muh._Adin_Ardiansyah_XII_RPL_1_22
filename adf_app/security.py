"""Keamanan: CSRF, kata sandi, pembatasan percobaan, hak akses admin."""
import hmac
import re
import secrets
import time
from functools import wraps
from urllib.parse import urlparse

from flask import abort, flash, g, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db

_DUMMY_HASH = generate_password_hash("kata-sandi-palsu-untuk-menyamakan-waktu")


# ---------- CSRF ----------
def csrf_token():
    token = session.get("_csrf")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf"] = token
    return token


def check_csrf():
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.form.get("_csrf") or request.headers.get("X-CSRF-Token", "")
        expected = session.get("_csrf", "")
        if not sent or not expected or not hmac.compare_digest(sent, expected):
            abort(400, "Sesi formulir tidak valid atau sudah kedaluwarsa. Muat ulang halaman lalu coba lagi.")


# ---------- Kata sandi ----------
def validate_password(pw):
    if len(pw) < 8:
        return "Kata sandi minimal 8 karakter."
    if len(pw) > 128:
        return "Kata sandi maksimal 128 karakter."
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        return "Kata sandi harus berisi huruf dan angka."
    return None


def hash_pw(pw):
    return generate_password_hash(pw)


def verify_pw(pw_hash, pw):
    return check_password_hash(pw_hash, pw)


def verify_dummy(pw):
    check_password_hash(_DUMMY_HASH, pw)


def validate_username(u):
    if not re.fullmatch(r"[a-z0-9._-]{3,30}", u):
        return "Username 3-30 karakter: huruf kecil, angka, titik, strip, atau garis bawah."
    return None


def validate_email(e):
    if len(e) > 120 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]{2,}", e):
        return "Format email tidak valid."
    return None


# ---------- Pembatasan percobaan ----------
def client_ip():
    return request.remote_addr or "?"


def rl_count(key, window):
    now = int(time.time())
    db = get_db()
    db.execute("DELETE FROM rate_hits WHERE ts < ?", (now - 86400,))
    row = db.execute("SELECT COUNT(*) AS n FROM rate_hits WHERE key = ? AND ts > ?", (key, now - window)).fetchone()
    return row["n"]


def rl_hit(key):
    db = get_db()
    db.execute("INSERT INTO rate_hits (key, ts) VALUES (?, ?)", (key, int(time.time())))
    db.commit()


def rl_clear(key):
    db = get_db()
    db.execute("DELETE FROM rate_hits WHERE key = ?", (key,))
    db.commit()


# ---------- Hak akses ----------
def aman_next(target):
    """Hanya terima alamat relatif di situs ini."""
    if not target:
        return None
    u = urlparse(target)
    if u.scheme or u.netloc or not target.startswith("/") or target.startswith("//"):
        return None
    return target


def admin_wajib(view):
    @wraps(view)
    def dibungkus(*a, **kw):
        if g.get("admin") is None:
            flash("Silakan masuk sebagai admin.", "galat")
            return redirect(url_for("admin.masuk", next=aman_next(request.full_path.rstrip("?"))))
        return view(*a, **kw)
    return dibungkus
