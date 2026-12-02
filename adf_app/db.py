"""Akses database SQLite."""
import os
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from flask import current_app, g

from . import constants as C

SCHEMA = Path(__file__).with_name("schema.sql")
SEED_DIR = Path(__file__).with_name("static") / "seed"


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_db():
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE"], timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def q_all(sql, args=()):
    return get_db().execute(sql, args).fetchall()


def q_one(sql, args=()):
    return get_db().execute(sql, args).fetchone()


def run(sql, args=()):
    """Jalankan satu perintah tulis lalu commit. Mengembalikan lastrowid."""
    conn = get_db()
    cur = conn.execute(sql, args)
    conn.commit()
    return cur.lastrowid


def get_setting(key, default=None):
    row = q_one("SELECT value FROM settings WHERE key = ?", (key,))
    if row and row["value"] is not None:
        return row["value"]
    return C.DEFAULTS.get(key, default)


def all_settings():
    data = dict(C.DEFAULTS)
    for r in q_all("SELECT key, value FROM settings"):
        if r["value"] is not None:
            data[r["key"]] = r["value"]
    return data


def set_setting(key, value):
    run(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


LEGACY_BERKAS = ("contoh-g1-", "contoh-g2-", "contoh-g3-", "contoh-g4-",
                 "contoh-l1-", "contoh-l2-", "contoh-l3-", "contoh-l4-")
VERSI_DB = 2


def _bersihkan_contoh_lama():
    """Sekali jalan: hapus 8 livery contoh versi lama dan label 'Terlaris'."""
    upload = Path(current_app.config["UPLOAD_DIR"])
    for r in q_all("SELECT DISTINCT l.id FROM livery l JOIN livery_foto f ON f.livery_id = l.id "
                   "WHERE " + " OR ".join(["f.berkas LIKE ?"] * len(LEGACY_BERKAS)), [b + "%" for b in LEGACY_BERKAS]):
        for f in q_all("SELECT berkas FROM livery_foto WHERE livery_id = ?", (r["id"],)):
            try:
                (upload / f["berkas"]).unlink()
            except OSError:
                pass
        run("DELETE FROM livery WHERE id = ?", (r["id"],))
    run("UPDATE livery SET badge = '' WHERE lower(badge) = 'terlaris'")


def init_db(seed=True):
    """Buat tabel. Jika belum ada livery sama sekali, isi 2 livery contoh."""
    conn = get_db()
    conn.execute("PRAGMA journal_mode = WAL" if os.environ.get("SQLITE_WAL") == "1" else "PRAGMA journal_mode = DELETE")
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    # migrasi database lama: kolom email untuk akun admin
    if "email" not in [r[1] for r in conn.execute("PRAGMA table_info(users)")]:
        conn.execute("ALTER TABLE users ADD COLUMN email TEXT NOT NULL DEFAULT ''")
    if "kode" not in [r[1] for r in conn.execute("PRAGMA table_info(livery)")]:
        conn.execute("ALTER TABLE livery ADD COLUMN kode TEXT NOT NULL DEFAULT ''")           # database versi lama
    if "status" not in [r[1] for r in conn.execute("PRAGMA table_info(livery)")]:
        conn.execute("ALTER TABLE livery ADD COLUMN status TEXT NOT NULL DEFAULT 'tersedia' "
                     "CHECK (status IN ('tersedia','terjual'))")                              # database versi lama
    if "livery_kode" not in [r[1] for r in conn.execute("PRAGMA table_info(pesanan)")]:
        conn.execute("ALTER TABLE pesanan ADD COLUMN livery_kode TEXT NOT NULL DEFAULT ''")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_livery_kode ON livery(kode) WHERE kode != ''")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email) WHERE email != ''")
    conn.commit()
    if seed and conn.execute("PRAGMA user_version").fetchone()[0] < VERSI_DB:
        _bersihkan_contoh_lama()
        conn.execute(f"PRAGMA user_version = {VERSI_DB}")
        conn.commit()
    if seed and q_one("SELECT COUNT(*) AS n FROM livery")["n"] == 0:
        seed_livery()


def seed_livery():
    upload = Path(current_app.config["UPLOAD_DIR"])
    upload.mkdir(parents=True, exist_ok=True)
    t = now_iso()
    from .util import slugify
    for berkas, kode, nama, kat, harga, badge, desk, n in C.SEED_LIVERY:
        lid = run(
            "INSERT INTO livery (slug, kode, nama, kategori, harga, deskripsi, badge, aktif, dibuat, diubah) "
            "VALUES (?,?,?,?,?,?,?,1,?,?)",
            (slugify(nama), kode, nama, kat, harga, desk, badge, t, t),
        )
        for i in range(1, n + 1):
            src = SEED_DIR / f"{berkas}-{i}.jpg"
            if not src.exists():
                continue
            dst = f"contoh-{berkas}-{i}.jpg"
            shutil.copyfile(src, upload / dst)
            run("INSERT INTO livery_foto (livery_id, berkas, urut) VALUES (?,?,?)", (lid, dst, i))
