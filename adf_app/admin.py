"""Halaman admin: login, kelola livery, pesanan, halaman, akun."""
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import tempfile
import time
import zipfile
from datetime import datetime
from pathlib import Path

from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template, request, send_file, session, url_for)

from . import constants as C
from .db import all_settings, get_db, now_iso, q_all, q_one, run, set_setting
from .security import (admin_wajib, aman_next, client_ip, hash_pw, rl_clear, rl_count, rl_hit,
                       validate_email, validate_password, validate_username,
                       verify_dummy, verify_pw)
from .mailer import kirim_email, smtp_aktif
from .util import angka, kode_valid, normal_kode, simpan_foto, slugify, unik_slug

bp = Blueprint("admin", __name__, url_prefix="/admin")

MAKS_FOTO = 6


# ---------- masuk / keluar ----------
@bp.route("/masuk", methods=["GET", "POST"])
def masuk():
    if g.admin:
        return redirect(url_for("admin.ringkasan"))
    if request.method == "POST":
        user = request.form.get("username", "").strip().lower()[:120]
        pw = request.form.get("password", "")
        kunci_ip, kunci_user = "login-ip:" + client_ip(), "login-user:" + user
        if rl_count(kunci_ip, 600) >= 15 or rl_count(kunci_user, 600) >= 5:
            flash("Terlalu banyak percobaan. Tunggu 10 menit lalu coba lagi.", "galat")
            return render_template("admin/masuk.html"), 429
        row = q_one("SELECT * FROM users WHERE username = ? OR (email != '' AND email = ?)", (user, user))
        if row and verify_pw(row["pw_hash"], pw):
            rl_clear(kunci_user)
            session.clear()
            session["uid"], session["sv"] = row["id"], row["session_version"]
            session.permanent = True
            return redirect(aman_next(request.args.get("next")) or url_for("admin.ringkasan"))
        if not row:
            verify_dummy(pw)
        rl_hit(kunci_ip)
        rl_hit(kunci_user)
        flash("Username atau kata sandi salah.", "galat")
    return render_template("admin/masuk.html")


@bp.post("/keluar")
def keluar():
    session.clear()
    flash("Anda sudah keluar.", "ok")
    return redirect(url_for("admin.masuk"))


# ---------- ringkasan ----------
@bp.get("/")
@admin_wajib
def ringkasan():
    stat = {
        "livery": q_one("SELECT COUNT(*) AS n FROM livery")["n"],
        "aktif": q_one("SELECT COUNT(*) AS n FROM livery WHERE aktif = 1")["n"],
        "baru": q_one("SELECT COUNT(*) AS n FROM pesanan WHERE status = 'baru'")["n"],
        "diproses": q_one("SELECT COUNT(*) AS n FROM pesanan WHERE status = 'diproses'")["n"],
        "selesai": q_one("SELECT COUNT(*) AS n FROM pesanan WHERE status = 'selesai'")["n"],
    }
    omzet = q_one("SELECT COALESCE(SUM(harga),0) AS n FROM pesanan WHERE status = 'selesai'")["n"]
    terakhir = q_all("SELECT * FROM pesanan ORDER BY id DESC LIMIT 6")
    return render_template("admin/ringkasan.html", stat=stat, omzet=omzet, terakhir=terakhir)


# ---------- livery ----------
LIST_SQL = (
    "SELECT l.*, (SELECT berkas FROM livery_foto WHERE livery_id = l.id ORDER BY urut, id LIMIT 1) AS foto, "
    "(SELECT COUNT(*) FROM pesanan p WHERE p.livery_id = l.id) AS n_pesanan FROM livery l"
)


@bp.get("/livery")
@admin_wajib
def livery_daftar():
    q = request.args.get("q", "").strip()[:80]
    kat = request.args.get("kategori", "")
    where, args = [], []
    if q:
        where.append("(l.nama LIKE ? ESCAPE '\\' OR l.kode LIKE ? ESCAPE '\\')")
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        args += [like, like]
    if kat in C.KATEGORI:
        where.append("l.kategori = ?")
        args.append(kat)
    sql = LIST_SQL + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY l.id DESC"
    return render_template("admin/livery_daftar.html", items=q_all(sql, args), q=q, kat=kat)


def _baca_livery_form():
    f = request.form
    nama = " ".join(f.get("nama", "").split())[:90]
    kode = normal_kode(f.get("kode", ""))
    kat = f.get("kategori", "")
    harga = angka(f.get("harga"))
    deskripsi = f.get("deskripsi", "").strip()[:1200]
    badge = " ".join(f.get("badge", "").split())[:20]
    aktif = 1 if f.get("aktif") else 0
    status = f.get("status", "tersedia")
    if status not in C.STATUS_LIVERY:
        status = "tersedia"
    galat = None
    if not kode_valid(kode):
        galat = "Kode livery wajib diisi: 2-20 karakter huruf, angka, titik, atau strip. Contoh: ADF-003."
    elif q_one("SELECT 1 FROM livery WHERE kode = ? AND id != ?", (kode, int(request.view_args.get("lid", 0)))):
        galat = f"Kode {kode} sudah dipakai livery lain. Pakai kode yang berbeda."
    elif len(nama) < 3:
        galat = "Nama livery minimal 3 huruf."
    elif kat not in C.KATEGORI:
        galat = "Pilih kategori Garis atau Lengkung."
    elif not (1000 <= harga <= 5_000_000):
        galat = "Harga tidak masuk akal. Isi angka, misalnya 35000."
    return dict(kode=kode, nama=nama, kategori=kat, harga=harga, deskripsi=deskripsi, badge=badge, aktif=aktif, status=status), galat


def _tambah_foto(lid):
    """Simpan unggahan baru. Mengembalikan (jumlah_tersimpan, pesan_galat)."""
    sudah = q_one("SELECT COUNT(*) AS n FROM livery_foto WHERE livery_id = ?", (lid,))["n"]
    urut = q_one("SELECT COALESCE(MAX(urut),0) AS n FROM livery_foto WHERE livery_id = ?", (lid,))["n"]
    ok, galat = 0, None
    for fs in request.files.getlist("foto"):
        if not fs or not fs.filename:
            continue
        if sudah + ok >= MAKS_FOTO:
            galat = f"Maksimal {MAKS_FOTO} foto per livery."
            break
        try:
            nama = simpan_foto(fs, current_app.config["UPLOAD_DIR"])
        except ValueError as e:
            galat = str(e)
            continue
        urut += 1
        run("INSERT INTO livery_foto (livery_id, berkas, urut) VALUES (?,?,?)", (lid, nama, urut))
        ok += 1
    return ok, galat


def _hapus_berkas(nama):
    folder = Path(current_app.config["UPLOAD_DIR"])
    for f in [folder / nama, *folder.glob(f"{Path(nama).stem}-w*.jpg")]:
        try:
            f.unlink()
        except OSError:
            pass


@bp.route("/livery/baru", methods=["GET", "POST"])
@admin_wajib
def livery_baru():
    if request.method == "POST":
        data, galat = _baca_livery_form()
        if galat:
            flash(galat, "galat")
            return render_template("admin/livery_form.html", l=data, foto=[], baru=True), 400
        t = now_iso()
        slug = unik_slug(slugify(data["nama"]), lambda s: q_one("SELECT 1 FROM livery WHERE slug = ?", (s,)))
        lid = run("INSERT INTO livery (slug, kode, nama, kategori, harga, deskripsi, badge, aktif, status, dibuat, diubah) "
                  "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                  (slug, data["kode"], data["nama"], data["kategori"], data["harga"], data["deskripsi"], data["badge"],
                   data["aktif"], data["status"], t, t))
        ok, g_foto = _tambah_foto(lid)
        flash("Livery ditambahkan." + (f" {g_foto}" if g_foto else ""), "galat" if g_foto and not ok else "ok")
        return redirect(url_for("admin.livery_ubah", lid=lid))
    return render_template("admin/livery_form.html", l=dict(nama="", kategori="garis", harga="", deskripsi="",
                           badge="", aktif=1, status="tersedia"), foto=[], baru=True)


@bp.route("/livery/<int:lid>/ubah", methods=["GET", "POST"])
@admin_wajib
def livery_ubah(lid):
    row = q_one("SELECT * FROM livery WHERE id = ?", (lid,))
    if row is None:
        abort(404)
    if request.method == "POST":
        data, galat = _baca_livery_form()
        if galat:
            flash(galat, "galat")
            foto = q_all("SELECT * FROM livery_foto WHERE livery_id = ? ORDER BY urut, id", (lid,))
            return render_template("admin/livery_form.html", l=dict(data, id=lid, slug=row["slug"]), foto=foto, baru=False), 400
        run("UPDATE livery SET kode=?, nama=?, kategori=?, harga=?, deskripsi=?, badge=?, aktif=?, status=?, diubah=? WHERE id=?",
            (data["kode"], data["nama"], data["kategori"], data["harga"], data["deskripsi"], data["badge"], data["aktif"],
             data["status"], now_iso(), lid))
        # hapus foto yang dicentang
        for fid in request.form.getlist("hapus_foto"):
            if fid.isdigit():
                r = q_one("SELECT * FROM livery_foto WHERE id = ? AND livery_id = ?", (int(fid), lid))
                if r:
                    run("DELETE FROM livery_foto WHERE id = ?", (r["id"],))
                    _hapus_berkas(r["berkas"])
        # foto utama: pindahkan ke urutan pertama
        utama = request.form.get("utama_foto", "")
        if utama.isdigit() and q_one("SELECT 1 FROM livery_foto WHERE id = ? AND livery_id = ?", (int(utama), lid)):
            terkecil = q_one("SELECT COALESCE(MIN(urut),1) AS n FROM livery_foto WHERE livery_id = ?", (lid,))["n"]
            run("UPDATE livery_foto SET urut = ? WHERE id = ?", (terkecil - 1, int(utama)))
        ok, g_foto = _tambah_foto(lid)
        if g_foto:
            flash("Perubahan disimpan, tetapi: " + g_foto, "galat")
        else:
            flash("Perubahan disimpan.", "ok")
        return redirect(url_for("admin.livery_ubah", lid=lid))
    foto = q_all("SELECT * FROM livery_foto WHERE livery_id = ? ORDER BY urut, id", (lid,))
    return render_template("admin/livery_form.html", l=row, foto=foto, baru=False)


@bp.post("/livery/<int:lid>/aktif")
@admin_wajib
def livery_aktif(lid):
    row = q_one("SELECT aktif, nama FROM livery WHERE id = ?", (lid,))
    if row is None:
        abort(404)
    baru = 0 if row["aktif"] else 1
    run("UPDATE livery SET aktif = ?, diubah = ? WHERE id = ?", (baru, now_iso(), lid))
    flash(f"{row['nama']} {'ditampilkan' if baru else 'disembunyikan'}.", "ok")
    return redirect(url_for("admin.livery_daftar"))


@bp.post("/livery/<int:lid>/status")
@admin_wajib
def livery_status(lid):
    row = q_one("SELECT status, nama FROM livery WHERE id = ?", (lid,))
    if row is None:
        abort(404)
    baru = "tersedia" if row["status"] == "terjual" else "terjual"
    run("UPDATE livery SET status = ?, diubah = ? WHERE id = ?", (baru, now_iso(), lid))
    flash(f"{row['nama']} ditandai {C.STATUS_LIVERY[baru].lower()}.", "ok")
    return redirect(url_for("admin.livery_daftar"))


@bp.post("/livery/<int:lid>/hapus")
@admin_wajib
def livery_hapus(lid):
    row = q_one("SELECT nama FROM livery WHERE id = ?", (lid,))
    if row is None:
        abort(404)
    for r in q_all("SELECT berkas FROM livery_foto WHERE livery_id = ?", (lid,)):
        _hapus_berkas(r["berkas"])
    run("DELETE FROM livery WHERE id = ?", (lid,))   # foto ikut terhapus, pesanan tetap (nama tersimpan)
    flash(f"{row['nama']} dihapus.", "ok")
    return redirect(url_for("admin.livery_daftar"))


# ---------- pesanan ----------
@bp.get("/pesanan")
@admin_wajib
def pesanan_daftar():
    st = request.args.get("status", "")
    q = request.args.get("q", "").strip()[:60]
    where, args = [], []
    if st in C.STATUS:
        where.append("status = ?")
        args.append(st)
    if q:
        where.append("(nama LIKE ? ESCAPE '\\' OR kode LIKE ? ESCAPE '\\' OR livery_nama LIKE ? ESCAPE '\\' OR livery_kode LIKE ? ESCAPE '\\')")
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        args += [like, like, like, like]
    sql = "SELECT * FROM pesanan" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY id DESC LIMIT 300"
    hitung = {k: q_one("SELECT COUNT(*) AS n FROM pesanan WHERE status = ?", (k,))["n"] for k in C.STATUS}
    return render_template("admin/pesanan.html", items=q_all(sql, args), st=st, q=q, hitung=hitung)


@bp.post("/pesanan/<int:pid>")
@admin_wajib
def pesanan_ubah(pid):
    p = q_one("SELECT * FROM pesanan WHERE id = ?", (pid,))
    if p is None:
        abort(404)
    st = request.form.get("status", p["status"])
    if st not in C.STATUS:
        abort(400)
    run("UPDATE pesanan SET status = ?, catatan_admin = ?, diubah = ? WHERE id = ?",
        (st, request.form.get("catatan_admin", "").strip()[:500], now_iso(), pid))
    pesan = f"Pesanan {p['kode']} diperbarui."
    if st == "selesai" and p["status"] != "selesai" and p["livery_id"]:
        lv = q_one("SELECT id, nama, status FROM livery WHERE id = ?", (p["livery_id"],))
        if lv and lv["status"] != "terjual":
            run("UPDATE livery SET status = 'terjual', diubah = ? WHERE id = ?", (now_iso(), lv["id"]))
            pesan += f" {lv['nama']} otomatis ditandai terjual."
    flash(pesan, "ok")
    return redirect(url_for("admin.pesanan_daftar", status=request.form.get("kembali_status", "") or None))


@bp.post("/pesanan/<int:pid>/hapus")
@admin_wajib
def pesanan_hapus(pid):
    p = q_one("SELECT kode FROM pesanan WHERE id = ?", (pid,))
    if p is None:
        abort(404)
    run("DELETE FROM pesanan WHERE id = ?", (pid,))
    flash(f"Pesanan {p['kode']} dihapus.", "ok")
    return redirect(url_for("admin.pesanan_daftar"))


# ---------- cadangan ----------
def _berkas_unggahan():
    folder = Path(current_app.config["UPLOAD_DIR"])
    if not folder.is_dir():
        return []
    return [f for f in sorted(folder.iterdir()) if f.is_file() and not re.search(r"-w\d+\.jpg$", f.name)]   # thumbnail dibuat ulang otomatis


@bp.route("/cadangan", methods=["GET", "POST"])
@admin_wajib
def cadangan():
    berkas = _berkas_unggahan()
    if request.method == "POST":
        fd, zip_path = tempfile.mkstemp(suffix=".zip")
        os.close(fd)
        fd, db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            salinan = sqlite3.connect(db_path)
            get_db().backup(salinan)                       # salinan database yang konsisten
            salinan.close()
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
                z.write(db_path, "adf-concept.db")
                for f in berkas:
                    z.write(f, "uploads/" + f.name)
                z.writestr("BACA-SAYA.txt",
                           "Cadangan ADF CONCEPT\n\nIsi: adf-concept.db (database) dan folder uploads (foto livery).\n"
                           "Untuk memulihkan: salin adf-concept.db dan isi folder uploads ke folder instance/ proyek "
                           "(timpa yang lama), lalu Reload web app. File .env dan kunci rahasia sengaja tidak disertakan.\n")
        finally:
            os.unlink(db_path)
        nama = "cadangan-adf-concept-" + datetime.now().strftime("%Y%m%d-%H%M") + ".zip"
        resp = send_file(zip_path, mimetype="application/zip", as_attachment=True, download_name=nama)
        resp.call_on_close(lambda: os.path.exists(zip_path) and os.unlink(zip_path))
        return resp
    ukuran = sum(f.stat().st_size for f in berkas)
    return render_template("admin/cadangan.html", jumlah_foto=len(berkas), ukuran_mb=round(ukuran / 1048576, 1),
                           jumlah_livery=q_one("SELECT COUNT(*) AS n FROM livery")["n"],
                           jumlah_pesanan=q_one("SELECT COUNT(*) AS n FROM pesanan")["n"])


# ---------- halaman ----------
@bp.get("/halaman")
@admin_wajib
def halaman_daftar():
    return render_template("admin/halaman_daftar.html", tetap=C.HALAMAN_TETAP,
                           buatan=q_all("SELECT * FROM halaman ORDER BY urut, id"))


@bp.route("/konten/<nama>", methods=["GET", "POST"])
@admin_wajib
def konten(nama):
    h = C.HALAMAN_TETAP.get(nama)
    if h is None:
        abort(404)
    if request.method == "POST":
        for kunci, _label, jenis in h["kolom"]:
            nilai = request.form.get(kunci, "").strip()
            maks = 600 if jenis == "area" else 160
            set_setting(kunci, nilai[:maks])
        flash(f"Halaman {h['judul']} disimpan.", "ok")
        return redirect(url_for("admin.konten", nama=nama))
    return render_template("admin/konten.html", nama=nama, h=h, nilai=all_settings())


def _baca_halaman_form():
    f = request.form
    judul = " ".join(f.get("judul", "").split())[:80]
    isi = f.get("isi", "").strip()[:8000]
    galat = "Judul halaman minimal 2 huruf." if len(judul) < 2 else None
    return dict(judul=judul, isi=isi, di_menu=1 if f.get("di_menu") else 0, aktif=1 if f.get("aktif") else 0), galat


RESERVED = {"katalog", "cara-order", "kontak", "admin", "livery", "pesanan", "media", "static", "p"}


@bp.route("/halaman/baru", methods=["GET", "POST"])
@admin_wajib
def halaman_baru():
    if request.method == "POST":
        data, galat = _baca_halaman_form()
        if galat:
            flash(galat, "galat")
            return render_template("admin/halaman_form.html", h=data, baru=True), 400
        slug = unik_slug(slugify(data["judul"]), lambda s: q_one("SELECT 1 FROM halaman WHERE slug = ?", (s,)))
        urut = q_one("SELECT COALESCE(MAX(urut),0)+1 AS n FROM halaman")["n"]
        hid = run("INSERT INTO halaman (slug, judul, isi, di_menu, aktif, urut, dibuat) VALUES (?,?,?,?,?,?,?)",
                  (slug, data["judul"], data["isi"], data["di_menu"], data["aktif"], urut, now_iso()))
        flash("Halaman baru dibuat.", "ok")
        return redirect(url_for("admin.halaman_ubah", hid=hid))
    return render_template("admin/halaman_form.html", h=dict(judul="", isi="", di_menu=1, aktif=1), baru=True)


@bp.route("/halaman/<int:hid>/ubah", methods=["GET", "POST"])
@admin_wajib
def halaman_ubah(hid):
    row = q_one("SELECT * FROM halaman WHERE id = ?", (hid,))
    if row is None:
        abort(404)
    if request.method == "POST":
        data, galat = _baca_halaman_form()
        if galat:
            flash(galat, "galat")
            return render_template("admin/halaman_form.html", h=dict(data, id=hid, slug=row["slug"]), baru=False), 400
        run("UPDATE halaman SET judul=?, isi=?, di_menu=?, aktif=? WHERE id=?",
            (data["judul"], data["isi"], data["di_menu"], data["aktif"], hid))
        flash("Halaman disimpan.", "ok")
        return redirect(url_for("admin.halaman_ubah", hid=hid))
    return render_template("admin/halaman_form.html", h=row, baru=False)


@bp.post("/halaman/<int:hid>/hapus")
@admin_wajib
def halaman_hapus(hid):
    row = q_one("SELECT judul FROM halaman WHERE id = ?", (hid,))
    if row is None:
        abort(404)
    run("DELETE FROM halaman WHERE id = ?", (hid,))
    flash(f"Halaman {row['judul']} dihapus.", "ok")
    return redirect(url_for("admin.halaman_daftar"))


# ---------- lupa kata sandi ----------
RESET_PESAN = "Jika akun dengan email itu ada, kode verifikasi sudah dikirim. Periksa inbox dan folder Spam."


@bp.route("/lupa", methods=["GET", "POST"])
def lupa():
    if g.admin:
        return redirect(url_for("admin.akun"))
    if request.method == "POST":
        ident = request.form.get("ident", "").strip().lower()[:120]
        kunci_ip, kunci_id = "lupa-ip:" + client_ip(), "lupa-id:" + ident
        if rl_count(kunci_ip, 3600) >= 10 or rl_count(kunci_id, 3600) >= 3:
            flash("Terlalu sering meminta kode. Coba lagi dalam satu jam.", "galat")
            return render_template("admin/lupa.html"), 429
        rl_hit(kunci_ip)
        rl_hit(kunci_id)
        row = q_one("SELECT * FROM users WHERE (username = ? OR email = ?) AND email != ''", (ident, ident)) if ident else None
        if row:
            kode = f"{secrets.randbelow(10**6):06d}"
            run("INSERT INTO reset_sandi (user_id, kode_hash, kedaluwarsa, percobaan) VALUES (?,?,?,0) "
                "ON CONFLICT(user_id) DO UPDATE SET kode_hash = excluded.kode_hash, kedaluwarsa = excluded.kedaluwarsa, percobaan = 0",
                (row["id"], _hash_kode(kode), int(time.time()) + KODE_MASA))
            isi = (f"Halo,\n\nKode untuk mengatur ulang kata sandi admin ADF CONCEPT:\n\n    {kode}\n\n"
                   f"Kode berlaku {KODE_MASA // 60} menit. Jika Anda tidak merasa meminta ini, abaikan email ini.\n")
            ok, _ = kirim_email(row["email"], "Kode atur ulang kata sandi ADF CONCEPT", isi)
            if not ok:
                run("DELETE FROM reset_sandi WHERE user_id = ?", (row["id"],))
        session["reset_ident"] = ident            # selalu diset, supaya akun yang ada dan tidak ada terlihat sama
        flash(RESET_PESAN, "ok")
        return redirect(url_for("admin.lupa_kode"))
    return render_template("admin/lupa.html")


@bp.route("/lupa/kode", methods=["GET", "POST"])
def lupa_kode():
    ident = session.get("reset_ident")
    if not ident:
        return redirect(url_for("admin.lupa"))
    if request.method == "POST":
        kode = "".join(ch for ch in request.form.get("kode", "") if ch.isdigit())
        baru, ulang = request.form.get("baru", ""), request.form.get("ulang", "")
        kunci_ip = "lupa-kode-ip:" + client_ip()
        if rl_count(kunci_ip, 3600) >= 20:
            flash("Terlalu banyak percobaan. Coba lagi dalam satu jam.", "galat")
            return render_template("admin/lupa_kode.html"), 429
        rl_hit(kunci_ip)
        row = q_one("SELECT * FROM users WHERE (username = ? OR email = ?) AND email != ''", (ident, ident))
        r = q_one("SELECT * FROM reset_sandi WHERE user_id = ?", (row["id"],)) if row else None
        if baru != ulang:
            flash("Kata sandi baru dan pengulangannya tidak sama.", "galat")
        elif (msg := validate_password(baru)):
            flash(msg, "galat")
        elif r is None or r["kedaluwarsa"] < int(time.time()):
            if r is not None:
                run("DELETE FROM reset_sandi WHERE user_id = ?", (row["id"],))
            flash("Kode salah atau sudah kedaluwarsa.", "galat")
        elif not hmac.compare_digest(_hash_kode(kode), r["kode_hash"]):
            if r["percobaan"] + 1 >= KODE_MAKS_SALAH:
                run("DELETE FROM reset_sandi WHERE user_id = ?", (row["id"],))
                flash("Terlalu banyak kode salah. Minta kode baru.", "galat")
                session.pop("reset_ident", None)
                return redirect(url_for("admin.lupa"))
            run("UPDATE reset_sandi SET percobaan = percobaan + 1 WHERE user_id = ?", (row["id"],))
            flash("Kode salah atau sudah kedaluwarsa.", "galat")
        else:
            run("UPDATE users SET pw_hash = ?, session_version = ? WHERE id = ?",
                (hash_pw(baru), row["session_version"] + 1, row["id"]))
            run("DELETE FROM reset_sandi WHERE user_id = ?", (row["id"],))
            session.clear()
            flash("Kata sandi berhasil diatur ulang. Silakan masuk dengan kata sandi baru.", "ok")
            return redirect(url_for("admin.masuk"))
    return render_template("admin/lupa_kode.html")


# ---------- akun saya ----------
@bp.get("/akun")
@admin_wajib
def akun():
    return render_template("admin/akun.html")


@bp.post("/akun/profil")
@admin_wajib
def akun_profil():
    f = request.form
    username = f.get("username", "").strip().lower()
    email = f.get("email", "").strip().lower()
    galat = (validate_username(username) or validate_email(email)
             or (None if verify_pw(g.admin["pw_hash"], f.get("konfirmasi", "")) else "Kata sandi Anda salah."))
    if not galat and q_one("SELECT 1 FROM users WHERE username = ? AND id != ?", (username, g.admin["id"])):
        galat = "Username itu sudah dipakai admin lain."
    if not galat and q_one("SELECT 1 FROM users WHERE email = ? AND id != ?", (email, g.admin["id"])):
        galat = "Email itu sudah dipakai admin lain."
    if galat:
        flash(galat, "galat")
    else:
        run("UPDATE users SET username = ?, email = ? WHERE id = ?", (username, email, g.admin["id"]))
        flash("Profil diperbarui.", "ok")
    return redirect(url_for("admin.akun"))


KODE_MASA = 600          # kode berlaku 10 menit
KODE_MAKS_SALAH = 5


def _hash_kode(kode):
    return hmac.new(current_app.config["SECRET_KEY"].encode(), kode.encode(), hashlib.sha256).hexdigest()


def _kirim_kode(email, kode):
    isi = (f"Halo,\n\nKode verifikasi untuk mengganti kata sandi admin ADF CONCEPT Anda:\n\n"
           f"    {kode}\n\nKode berlaku {KODE_MASA // 60} menit. Jika Anda tidak merasa meminta ini, abaikan email ini "
           "dan segera ganti kata sandi Anda.\n")
    return kirim_email(email, "Kode verifikasi ganti kata sandi ADF CONCEPT", isi)


def _buat_kode(user, pw_hash_baru):
    """Simpan permintaan ganti sandi dan kirim kodenya. Mengembalikan (ok, mode)."""
    kode = f"{secrets.randbelow(10**6):06d}"
    run("INSERT INTO verifikasi (user_id, kode_hash, pw_hash_baru, kedaluwarsa, percobaan) VALUES (?,?,?,?,0) "
        "ON CONFLICT(user_id) DO UPDATE SET kode_hash = excluded.kode_hash, pw_hash_baru = excluded.pw_hash_baru, "
        "kedaluwarsa = excluded.kedaluwarsa, percobaan = 0",
        (user["id"], _hash_kode(kode), pw_hash_baru, int(time.time()) + KODE_MASA))
    ok, mode = _kirim_kode(user["email"], kode)
    if not ok:
        run("DELETE FROM verifikasi WHERE user_id = ?", (user["id"],))
    return ok, mode


@bp.post("/akun/sandi")
@admin_wajib
def akun_sandi():
    lama, baru, ulang = (request.form.get(k, "") for k in ("lama", "baru", "ulang"))
    if not g.admin["email"]:
        flash("Isi email Anda dulu di bagian Profil, karena kode verifikasi dikirim ke email.", "galat")
    elif not verify_pw(g.admin["pw_hash"], lama):
        flash("Kata sandi lama salah.", "galat")
    elif baru != ulang:
        flash("Kata sandi baru dan pengulangannya tidak sama.", "galat")
    elif (msg := validate_password(baru)):
        flash(msg, "galat")
    elif rl_count("kode:" + str(g.admin["id"]), 3600) >= 5:
        flash("Terlalu sering meminta kode. Coba lagi dalam satu jam.", "galat")
    else:
        rl_hit("kode:" + str(g.admin["id"]))
        ok, mode = _buat_kode(g.admin, hash_pw(baru))
        if not ok:
            flash("Email gagal dikirim. Periksa pengaturan SMTP di file .env, lalu coba lagi.", "galat")
        else:
            return redirect(url_for("admin.akun_verifikasi"))
    return redirect(url_for("admin.akun"))


@bp.route("/akun/verifikasi", methods=["GET", "POST"])
@admin_wajib
def akun_verifikasi():
    v = q_one("SELECT * FROM verifikasi WHERE user_id = ?", (g.admin["id"],))
    if v is None or v["kedaluwarsa"] < int(time.time()):
        if v is not None:
            run("DELETE FROM verifikasi WHERE user_id = ?", (g.admin["id"],))
        flash("Permintaan ganti kata sandi tidak ada atau sudah kedaluwarsa. Ulangi dari awal.", "galat")
        return redirect(url_for("admin.akun"))
    if request.method == "POST":
        kode = "".join(ch for ch in request.form.get("kode", "") if ch.isdigit())
        if hmac.compare_digest(_hash_kode(kode), v["kode_hash"]):
            sv = g.admin["session_version"] + 1
            run("UPDATE users SET pw_hash = ?, session_version = ? WHERE id = ?", (v["pw_hash_baru"], sv, g.admin["id"]))
            run("DELETE FROM verifikasi WHERE user_id = ?", (g.admin["id"],))
            session["sv"] = sv
            flash("Kata sandi berhasil diganti. Perangkat lain otomatis keluar.", "ok")
            return redirect(url_for("admin.akun"))
        sisa = KODE_MAKS_SALAH - v["percobaan"] - 1
        if sisa <= 0:
            run("DELETE FROM verifikasi WHERE user_id = ?", (g.admin["id"],))
            flash("Terlalu banyak kode salah. Permintaan dibatalkan, ulangi dari awal.", "galat")
            return redirect(url_for("admin.akun"))
        run("UPDATE verifikasi SET percobaan = percobaan + 1 WHERE user_id = ?", (g.admin["id"],))
        flash(f"Kode salah. Sisa percobaan: {sisa}.", "galat")
        return redirect(url_for("admin.akun_verifikasi"))
    email = g.admin["email"]
    samar = email[0] + "***" + email[email.index("@") - 1:] if "@" in email and email.index("@") > 1 else email
    return render_template("admin/verifikasi_sandi.html", email=samar, mode_smtp=smtp_aktif(),
                           sisa_menit=max(1, (v["kedaluwarsa"] - int(time.time())) // 60))


@bp.post("/akun/verifikasi/kirim-ulang")
@admin_wajib
def akun_verifikasi_ulang():
    v = q_one("SELECT * FROM verifikasi WHERE user_id = ?", (g.admin["id"],))
    if v is None:
        return redirect(url_for("admin.akun"))
    if rl_count("kode:" + str(g.admin["id"]), 3600) >= 5:
        flash("Terlalu sering meminta kode. Coba lagi dalam satu jam.", "galat")
        return redirect(url_for("admin.akun_verifikasi"))
    rl_hit("kode:" + str(g.admin["id"]))
    ok, _ = _buat_kode(g.admin, v["pw_hash_baru"])
    flash("Kode baru dikirim." if ok else "Email gagal dikirim.", "ok" if ok else "galat")
    return redirect(url_for("admin.akun_verifikasi") if ok else url_for("admin.akun"))


@bp.post("/akun/verifikasi/batal")
@admin_wajib
def akun_verifikasi_batal():
    run("DELETE FROM verifikasi WHERE user_id = ?", (g.admin["id"],))
    flash("Ganti kata sandi dibatalkan.", "ok")
    return redirect(url_for("admin.akun"))


# ---------- kelola admin ----------
@bp.get("/pengguna")
@admin_wajib
def pengguna():
    return render_template("admin/pengguna.html", daftar=q_all("SELECT id, username, email, dibuat FROM users ORDER BY id"),
                           f=dict(email="", username=""))


@bp.post("/pengguna/baru")
@admin_wajib
def pengguna_baru():
    f = request.form
    email = f.get("email", "").strip().lower()
    username = f.get("username", "").strip().lower()
    pw, ulang = f.get("password", ""), f.get("ulang", "")
    galat = (validate_email(email) or validate_username(username) or validate_password(pw)
             or (None if pw == ulang else "Kata sandi dan pengulangannya tidak sama.")
             or (None if verify_pw(g.admin["pw_hash"], f.get("konfirmasi", "")) else "Kata sandi Anda (konfirmasi) salah."))
    if not galat and q_one("SELECT 1 FROM users WHERE username = ?", (username,)):
        galat = "Username itu sudah dipakai."
    if not galat and q_one("SELECT 1 FROM users WHERE email = ?", (email,)):
        galat = "Email itu sudah dipakai."
    if galat:
        flash(galat, "galat")
        return render_template("admin/pengguna.html", f=dict(email=email, username=username),
                               daftar=q_all("SELECT id, username, email, dibuat FROM users ORDER BY id")), 400
    run("INSERT INTO users (username, email, pw_hash, dibuat) VALUES (?,?,?,?)", (username, email, hash_pw(pw), now_iso()))
    flash(f"Admin {username} ditambahkan.", "ok")
    return redirect(url_for("admin.pengguna"))


@bp.post("/pengguna/<int:uid>/hapus")
@admin_wajib
def pengguna_hapus(uid):
    row = q_one("SELECT username FROM users WHERE id = ?", (uid,))
    if row is None:
        abort(404)
    if uid == g.admin["id"]:
        flash("Anda tidak bisa menghapus akun yang sedang dipakai.", "galat")
    else:
        run("DELETE FROM users WHERE id = ?", (uid,))
        flash(f"Admin {row['username']} dihapus.", "ok")
    return redirect(url_for("admin.pengguna"))
