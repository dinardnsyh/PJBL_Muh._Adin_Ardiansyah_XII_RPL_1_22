"""Halaman untuk pembeli."""
import sqlite3
from functools import lru_cache
from pathlib import Path

from PIL import Image

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for

from . import constants as C
from .db import get_setting, now_iso, q_all, q_one, run
from .security import client_ip, rl_count, rl_hit
from .util import kode_pesanan, rupiah, tautan_wa

bp = Blueprint("publik", __name__)

DASAR = (
    "SELECT l.*, (SELECT berkas FROM livery_foto WHERE livery_id = l.id ORDER BY urut, id LIMIT 1) AS foto "
    "FROM livery l WHERE l.aktif = 1"
)


@bp.get("/")
def beranda():
    terbaru = _dengan_sampul(q_all(DASAR + " ORDER BY (l.status = 'terjual'), l.id DESC LIMIT 4"))
    # Slider hero: foto utama SEMUA livery yang tampil di katalog (yang terbaru dulu)
    slider = [r for r in _dengan_sampul(q_all(DASAR + " ORDER BY (l.status = 'terjual'), l.id DESC"), lebar=True) if r["foto"]]
    jumlah = {k: q_one("SELECT COUNT(*) AS n FROM livery WHERE aktif = 1 AND kategori = ?", (k,))["n"] for k in C.KATEGORI}
    return render_template("beranda.html", terbaru=terbaru, slider=slider, jumlah=jumlah)


@bp.get("/katalog")
def katalog():
    kat = request.args.get("kategori", "")
    q = request.args.get("q", "").strip()[:80]
    urut = request.args.get("urut", "terbaru")
    stok = request.args.get("stok", "")
    if stok not in ("tersedia", "terjual"):
        stok = ""
    try:
        hal = max(1, int(request.args.get("hal", "1")))
    except ValueError:
        hal = 1
    where, args = "", []
    if kat in C.KATEGORI:
        where += " AND l.kategori = ?"
        args.append(kat)
    else:
        kat = ""
    if stok:
        where += " AND l.status = ?"
        args.append(stok)
    if q:
        where += " AND (l.nama LIKE ? ESCAPE '\\' OR l.deskripsi LIKE ? ESCAPE '\\' OR l.kode LIKE ? ESCAPE '\\')"
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        args += [like, like, like]
    order = {"termurah": "l.harga ASC, l.id DESC", "termahal": "l.harga DESC, l.id DESC"}.get(urut, "l.id DESC")
    if urut not in ("termurah", "termahal"):
        urut = "terbaru"
    total = q_one("SELECT COUNT(*) AS n FROM livery l WHERE l.aktif = 1" + where, args)["n"]
    per = current_app.config["PER_PAGE"]
    halaman_total = max(1, -(-total // per))
    hal = min(hal, halaman_total)
    items = _dengan_sampul(q_all(DASAR + where + f" ORDER BY (l.status = 'terjual'), {order} LIMIT ? OFFSET ?", args + [per, (hal - 1) * per]))
    hitung = {k: q_one("SELECT COUNT(*) AS n FROM livery WHERE aktif = 1 AND kategori = ?" + (" AND status = ?" if stok else ""), (k, stok) if stok else (k,))["n"]
              for k in C.KATEGORI}
    return render_template("katalog.html", items=items, kat=kat, q=q, urut=urut, stok=stok, hal=hal,
                           halaman_total=halaman_total, total=total, hitung=hitung)


def _ambil(slug):
    row = q_one("SELECT * FROM livery WHERE slug = ?", (slug,))
    from flask import g
    if row is None or (not row["aktif"] and g.get("admin") is None):
        abort(404)
    return row


@lru_cache(maxsize=1024)
def _bentuk_cache(folder, berkas):
    try:
        with Image.open(Path(folder) / berkas) as im:
            w, h = im.size
        return "kotak" if h and 0.85 <= w / h <= 1.18 else "lebar"
    except Exception:
        return "lebar"


def _bentuk_foto(berkas):
    """'kotak' bila fotonya hampir persegi (mis. kolase), selain itu 'lebar' (2:1)."""
    return _bentuk_cache(str(current_app.config["UPLOAD_DIR"]), berkas)


def _dengan_sampul(rows, lebar=False):
    """Kartu katalog memakai foto utama (pertama, berbentuk kotak) apa adanya. Slider hero beranda (2:1)
    memakai lebar=True: foto kedua (2:1), atau foto pertama bila livery hanya punya satu foto."""
    rows = [dict(r) for r in rows]
    if not rows:
        return rows
    ids = [r["id"] for r in rows]
    per = {}
    for f in q_all("SELECT livery_id, berkas FROM livery_foto WHERE livery_id IN (%s) ORDER BY urut, id" % ",".join("?" * len(ids)), ids):
        per.setdefault(f["livery_id"], []).append(f["berkas"])
    for r in rows:
        daftar = per.get(r["id"], [])
        if lebar:
            r["foto"] = daftar[1] if len(daftar) > 1 else (daftar[0] if daftar else None)
        else:
            r["foto"] = daftar[0] if daftar else None
    return rows


@bp.get("/livery/<slug>")
def detail(slug):
    row = _ambil(slug)
    foto = [dict(berkas=f["berkas"], bentuk=_bentuk_foto(f["berkas"]))
            for f in q_all("SELECT berkas FROM livery_foto WHERE livery_id = ? ORDER BY urut, id", (row["id"],))]
    lain = _dengan_sampul(q_all(DASAR + " AND l.id != ? ORDER BY (l.status = 'terjual'), (l.kategori = ?) DESC, l.id DESC LIMIT 4", (row["id"], row["kategori"])))
    sampul = next((f["berkas"] for f in foto if f["bentuk"] == "lebar"), foto[0]["berkas"] if foto else None)
    return render_template("detail.html", l=row, foto=foto, lain=lain, sampul=sampul)


@bp.post("/livery/<slug>/pesan")
def pesan(slug):
    row = _ambil(slug)
    if not row["aktif"]:
        abort(404)
    if row["status"] == "terjual":
        flash("Maaf, livery ini sudah terjual dan tidak bisa dipesan lagi. Silakan pilih livery lain yang masih tersedia.", "galat")
        return redirect(url_for("publik.detail", slug=slug))
    if request.form.get("website"):          # kolom jebakan untuk bot
        return redirect(url_for("publik.detail", slug=slug))
    nama = " ".join(request.form.get("nama", "").split())[:60]
    catatan = request.form.get("catatan", "").strip()[:600]
    if len(nama) < 2:
        flash("Isi nama Anda (minimal 2 huruf).", "galat")
        return redirect(url_for("publik.detail", slug=slug) + "#form-pesan")
    kunci = "pesan:" + client_ip()
    if rl_count(kunci, 3600) >= 8:
        flash("Terlalu banyak pesanan dari perangkat ini. Coba lagi satu jam lagi, atau chat langsung lewat WhatsApp.", "galat")
        return redirect(url_for("publik.detail", slug=slug) + "#form-pesan")
    rl_hit(kunci)
    t = now_iso()
    kode = None
    for _ in range(5):
        kode = kode_pesanan()
        try:
            run("INSERT INTO pesanan (kode, livery_id, livery_kode, livery_nama, harga, nama, catatan, status, dibuat, diubah) "
                "VALUES (?,?,?,?,?,?,?, 'baru', ?, ?)",
                (kode, row["id"], row["kode"], row["nama"], row["harga"], nama, catatan, t, t))
            break
        except sqlite3.IntegrityError:
            kode = None
    if not kode:
        abort(400, "Gagal membuat kode pesanan. Coba lagi.")
    return redirect(url_for("publik.terkirim", kode=kode))


@bp.get("/pesanan/<kode>")
def terkirim(kode):
    p = q_one("SELECT * FROM pesanan WHERE kode = ?", (kode.upper(),))
    if p is None:
        abort(404)
    teks = (f"Halo ADF CONCEPT, saya {p['nama']} mau pesan {p['livery_nama']}"
            f"{' (kode ' + p['livery_kode'] + ')' if p['livery_kode'] else ''}, {rupiah(p['harga'])}. "
            f"Kode pesanan: {p['kode']}.")
    if p["catatan"]:
        teks += f"\nCatatan: {p['catatan']}"
    return render_template("terkirim.html", p=p, wa=tautan_wa(get_setting("wa"), teks))


@bp.get("/cara-order")
def cara_order():
    return render_template("cara_order.html")


@bp.get("/cara-request")
def cara_request():
    return render_template("cara_request.html")


# Warna gradasi tiap metode (hanya warna, bukan logo). Nama tidak dikenal memakai warna merah marun.
WARNA_BAYAR = {
    "qris": ("#7a0f1f", "#e0242f"),
    "livin": ("#0a2a66", "#1f6fd1"),
    "seabank": ("#c2410c", "#fb923c"),
    "dana": ("#0b5fb8", "#2fa4f5"),
    "ovo": ("#3b1d7a", "#7c4dcc"),
    "gopay": ("#0a4f8f", "#16b5c9"),
    "shopeepay": ("#c2310f", "#f2653a"),
}


@bp.get("/metode-pembayaran")
def metode_pembayaran():
    import os
    from flask import current_app
    folder = os.path.join(current_app.static_folder, "img", "bayar")
    daftar = []
    for baris in get_setting("bayar_metode", "").splitlines():
        nama = baris.strip()
        if not nama:
            continue
        kunci = "".join(ch for ch in nama.lower() if ch.isalnum())
        a, b = WARNA_BAYAR.get(kunci, ("#4a0f23", "#8a2a45"))
        logo = None
        for ekst in ("png", "webp", "svg"):
            if kunci and os.path.exists(os.path.join(folder, f"{kunci}.{ekst}")):
                logo = f"img/bayar/{kunci}.{ekst}"
                break
        daftar.append(dict(nama=nama, a=a, b=b, logo=logo, awal=nama[:1].upper()))
    return render_template("metode_pembayaran.html", metode=daftar)


@bp.get("/jenis-pelayanan")
def jenis_pelayanan():
    return render_template("jenis_pelayanan.html")


@bp.get("/kontak")
def kontak():
    return render_template("kontak.html")


@bp.get("/p/<slug>")
def halaman(slug):
    from flask import g
    h = q_one("SELECT * FROM halaman WHERE slug = ?", (slug,))
    if h is None or (not h["aktif"] and g.get("admin") is None):
        abort(404)
    return render_template("halaman.html", h=h)
