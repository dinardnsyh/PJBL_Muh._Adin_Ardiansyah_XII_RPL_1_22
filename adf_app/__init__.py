"""Website marketplace livery ADF CONCEPT (Flask + SQLite)."""
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, g, render_template, request, send_from_directory, session
from werkzeug.middleware.proxy_fix import ProxyFix

from . import constants as C
from .db import all_settings, close_db, init_db, q_all, q_one
from .util import nomor_wa, rupiah, thumb_nama

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _secret_key(instance_path):
    env = os.environ.get("SECRET_KEY", "").strip()
    if env:
        return env
    f = Path(instance_path) / "secret_key"
    if f.exists():
        return f.read_text().strip()
    key = secrets.token_hex(32)
    f.write_text(key)
    try:
        f.chmod(0o600)
    except OSError:
        pass
    return key


def create_app(test_config=None):
    _load_dotenv(BASE_DIR / ".env")
    app = Flask(__name__, instance_path=str(BASE_DIR / "instance"))
    os.makedirs(app.instance_path, exist_ok=True)

    app.config.update(
        SECRET_KEY=_secret_key(app.instance_path),
        DATABASE=os.path.join(app.instance_path, "adf-concept.db"),
        UPLOAD_DIR=os.path.join(app.instance_path, "uploads"),
        MAX_CONTENT_LENGTH=24 * 1024 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(days=14),
        PER_PAGE=12,
        SMTP_HOST=os.environ.get("SMTP_HOST", "").strip(),
        SMTP_PORT=int(os.environ.get("SMTP_PORT", "587") or 587),
        SMTP_USER=os.environ.get("SMTP_USER", "").strip(),
        SMTP_PASSWORD=os.environ.get("SMTP_PASSWORD", ""),
        SMTP_FROM=os.environ.get("SMTP_FROM", "").strip(),
        SMTP_SECURITY=os.environ.get("SMTP_SECURITY", "starttls").strip().lower(),
    )
    if test_config:
        app.config.update(test_config)
    os.makedirs(app.config["UPLOAD_DIR"], exist_ok=True)

    if os.environ.get("TRUST_PROXY", "0") == "1":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    app.teardown_appcontext(close_db)

    # Database dibuat otomatis saat pertama kali dijalankan (dan diisi 8 livery contoh).
    with app.app_context():
        init_db()

    from . import admin, publik
    from .security import check_csrf, csrf_token

    app.register_blueprint(publik.bp)
    app.register_blueprint(admin.bp)

    @app.before_request
    def muat_admin():
        g.admin = None
        uid = session.get("uid")
        if uid:
            row = q_one("SELECT * FROM users WHERE id = ?", (uid,))
            if row and row["session_version"] == session.get("sv"):
                g.admin = row
            else:
                session.clear()
        check_csrf()

    @app.after_request
    def header_keamanan(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        resp.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; "
            "img-src 'self' data:; "
            "frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
        )
        if app.config["SESSION_COOKIE_SECURE"]:
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        if request.endpoint and not request.endpoint.endswith("static") and request.endpoint != "media":
            resp.headers.setdefault("Cache-Control", "no-store")
        return resp

    @app.get("/media/<path:nama>")
    def media(nama):
        resp = send_from_directory(app.config["UPLOAD_DIR"], nama, max_age=86400)
        return resp

    def _versi_statis():
        d = os.path.join(os.path.dirname(__file__), "static")
        fs = [os.path.join(d, f) for f in ("app.js", "style.css")]
        return str(int(max((os.path.getmtime(f) for f in fs if os.path.exists(f)), default=0)))

    @app.context_processor
    def konteks():
        if request.endpoint in ("media", "static"):
            return {}
        s = all_settings()
        menu = q_all("SELECT slug, judul FROM halaman WHERE aktif = 1 AND di_menu = 1 ORDER BY urut, id")
        baru = 0
        if g.get("admin"):
            baru = q_one("SELECT COUNT(*) AS n FROM pesanan WHERE status = 'baru'")["n"]
        return {
            "S": s, "ASET_V": _versi_statis(), "csrf_token": csrf_token, "C": C,
            "admin_aktif": g.get("admin"), "menu_halaman": menu, "badge_baru": baru,
            "wa_nomor": nomor_wa(s.get("wa", "")),
        }

    app.jinja_env.filters["rp"] = rupiah
    app.jinja_env.globals["thumb"] = lambda berkas, lebar=640: thumb_nama(app.config["UPLOAD_DIR"], berkas, lebar)

    zona = timezone(timedelta(hours=7))
    try:
        from zoneinfo import ZoneInfo
        zona = ZoneInfo(os.environ.get("TZ_NAME", "Asia/Jakarta"))
    except Exception:
        pass
    bulan = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

    @app.template_filter("tglwaktu")
    def filter_tglwaktu(iso):
        if not iso:
            return "-"
        try:
            dt = datetime.fromisoformat(iso)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            d = dt.astimezone(zona)
            return f"{d.day} {bulan[d.month - 1]} {d.year}, {d.hour:02d}:{d.minute:02d}"
        except ValueError:
            return iso

    @app.template_filter("paragraf")
    def filter_paragraf(teks):
        from markupsafe import Markup, escape
        bagian = [p.strip() for p in (teks or "").replace("\r", "").split("\n\n") if p.strip()]
        return Markup("".join("<p>" + str(escape(p)).replace("\n", "<br>") + "</p>" for p in bagian))

    @app.get("/robots.txt")
    def robots():
        return ("User-agent: *\nDisallow: /admin\nDisallow: /pesanan/\n", 200, {"Content-Type": "text/plain; charset=utf-8"})

    @app.errorhandler(500)
    def galat_server(err):
        app.logger.exception("Galat 500", exc_info=err)
        try:
            return render_template("galat.html", kode=500, pesan="Terjadi kesalahan di server. Silakan coba lagi sebentar lagi."), 500
        except Exception:
            return "Terjadi kesalahan di server.", 500

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def galat(err):
        pesan = {
            400: getattr(err, "description", None) or "Permintaan tidak valid.",
            403: "Anda tidak memiliki akses ke halaman ini.",
            404: "Halaman yang Anda cari tidak ditemukan.",
            413: "Berkas terlalu besar. Kecilkan ukuran foto lalu coba lagi.",
        }[err.code]
        return render_template("galat.html", kode=err.code, pesan=pesan), err.code

    from . import cli
    cli.register(app)
    return app
