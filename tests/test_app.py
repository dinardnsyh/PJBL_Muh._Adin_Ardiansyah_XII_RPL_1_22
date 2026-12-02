import io, os, re, tempfile, unittest
from PIL import Image
from adf_app import create_app
from adf_app.db import init_db
from adf_app.security import hash_pw
from adf_app.db import run, now_iso


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.app = create_app({"DATABASE": os.path.join(self.tmp, "t.db"), "UPLOAD_DIR": os.path.join(self.tmp, "up"), "TESTING": True})
        with self.app.app_context():
            init_db()
            run("INSERT INTO users (username,pw_hash,dibuat) VALUES (?,?,?)", ("admin", hash_pw("rahasia123"), now_iso()))
        self.c = self.app.test_client()

    def tok(self, path="/"):
        r = self.c.get(path)
        return re.search(r'name="_csrf" value="([^"]+)"', r.get_data(as_text=True)).group(1)

    def login(self):
        t = self.tok("/admin/masuk")
        return self.c.post("/admin/masuk", data={"_csrf": t, "username": "admin", "password": "rahasia123"})

    def test_publik(self):
        for p in ["/", "/katalog", "/katalog?kategori=garis&q=navy&urut=termurah", "/cara-order", "/cara-request", "/jenis-pelayanan", "/metode-pembayaran", "/kontak"]:
            self.assertEqual(self.c.get(p).status_code, 200, p)
        h = self.c.get("/").get_data(as_text=True); self.assertIn("Rp35.000", h); self.assertIn("hero-slider", h); self.assertNotIn("Terlaris", h); self.assertNotIn("promo", h)
        self.assertEqual(self.c.get("/livery/tidak-ada").status_code, 404)

    def test_bersihkan_contoh_lama(self):
        from adf_app.db import q_all, get_db
        with self.app.app_context():
            t = now_iso()
            for k in ("g1", "l1"):
                lid = run("INSERT INTO livery (slug,nama,kategori,harga,deskripsi,badge,aktif,dibuat,diubah) VALUES (?,?,?,?,?,?,1,?,?)",
                          (f"lama-{k}", f"Lama {k}", "garis", 45000, "", "Terlaris", t, t))
                run("INSERT INTO livery_foto (livery_id,berkas,urut) VALUES (?,?,1)", (lid, f"contoh-{k}-1.jpg"))
            run("UPDATE livery SET badge='Terlaris' WHERE slug='livery-garis-hijau-putih'")
            get_db().execute("PRAGMA user_version = 0")
            init_db()
            slugs = [r["slug"] for r in q_all("SELECT slug FROM livery")]
            self.assertEqual(sorted(slugs), ["livery-garis-hijau-putih", "livery-lengkung-krem-emas"])
            self.assertEqual(q_all("SELECT 1 FROM livery WHERE badge='Terlaris'"), [])

    def test_pesan(self):
        path = "/livery/livery-lengkung-krem-emas"
        self.assertEqual(self.c.get(path).status_code, 200)
        t = self.tok(path)
        r = self.c.post(path + "/pesan", data={"_csrf": t, "nama": "Budi", "catatan": "warna merah"})
        self.assertEqual(r.status_code, 302)
        r2 = self.c.get(r.headers["Location"])
        self.assertIn("wa.me/6285755929107", r2.get_data(as_text=True)); self.assertIn("ADF-001", r2.get_data(as_text=True).replace("%20"," ") + __import__("urllib.parse").parse.unquote(r2.get_data(as_text=True)))
        self.assertEqual(self.c.post(path + "/pesan", data={"nama": "x"}).status_code, 400)  # tanpa CSRF

    def test_admin_wajib(self):
        self.assertEqual(self.c.get("/admin/livery").status_code, 302)
        self.assertEqual(self.c.post("/admin/masuk", data={}).status_code, 400)

    def test_login_salah(self):
        t = self.tok("/admin/masuk")
        r = self.c.post("/admin/masuk", data={"_csrf": t, "username": "admin", "password": "salah"})
        self.assertIn("salah", r.get_data(as_text=True))

    def test_crud_livery(self):
        self.assertEqual(self.login().status_code, 302)
        for p in ["/admin/", "/admin/livery", "/admin/livery/baru", "/admin/pesanan", "/admin/halaman", "/admin/akun", "/admin/pengguna",
                  "/admin/konten/beranda", "/admin/konten/kontak", "/admin/konten/cara-order", "/admin/konten/cara-request", "/admin/konten/jenis-pelayanan", "/admin/konten/metode-pembayaran", "/admin/halaman/baru"]:
            self.assertEqual(self.c.get(p).status_code, 200, p)
        t = self.tok("/admin/livery/baru")
        buf = io.BytesIO(); Image.new("RGB", (800, 500), "red").save(buf, "PNG"); buf.seek(0)
        r = self.c.post("/admin/livery/baru", data={"_csrf": t, "kode": "adf 777", "nama": "Livery Uji", "kategori": "lengkung", "harga": "27.500",
                        "deskripsi": "x", "aktif": "1", "foto": (buf, "a.png")}, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 302)
        page = self.c.get("/livery/livery-uji").get_data(as_text=True)
        self.assertIn("Rp27.500", page); self.assertIn("/media/livery-", page); self.assertIn("ADF-777", page)
        # kode wajib dan unik
        r = self.c.post("/admin/livery/baru", data={"_csrf": t, "kode": "", "nama": "Tanpa Kode", "kategori": "garis", "harga": "30000"})
        self.assertEqual(r.status_code, 400); self.assertIn("Kode livery wajib", r.get_data(as_text=True))
        r = self.c.post("/admin/livery/baru", data={"_csrf": t, "kode": "adf-777", "nama": "Kembar", "kategori": "garis", "harga": "30000"})
        self.assertEqual(r.status_code, 400); self.assertIn("sudah dipakai", r.get_data(as_text=True))
        # harga salah ditolak
        r = self.c.post("/admin/livery/baru", data={"_csrf": t, "kode": "ADF-778", "nama": "Murah", "kategori": "garis", "harga": "5"})
        self.assertEqual(r.status_code, 400)
        # file bukan gambar
        r = self.c.post("/admin/livery/baru", data={"_csrf": t, "kode": "ADF-779", "nama": "Bukan Gambar", "kategori": "garis", "harga": "30000",
                        "foto": (io.BytesIO(b"bukan gambar"), "a.png")}, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 302)
        # sembunyikan lalu pembeli 404
        with self.app.app_context():
            from adf_app.db import q_one
            lid = q_one("SELECT id FROM livery WHERE slug='livery-uji'")["id"]
        self.c.post(f"/admin/livery/{lid}/aktif", data={"_csrf": t})
        anon = self.app.test_client()
        self.assertEqual(anon.get("/livery/livery-uji").status_code, 404)
        self.c.post(f"/admin/livery/{lid}/hapus", data={"_csrf": t})
        self.assertEqual(self.c.get("/livery/livery-uji").status_code, 404)

    def _foto(self, w, h, warna="red"):
        buf = io.BytesIO(); Image.new("RGB", (w, h), warna).save(buf, "PNG"); buf.seek(0); return buf

    def test_status_terjual(self):
        self.login()
        path = "/livery/livery-lengkung-krem-emas"
        # tersedia: ada label, form aktif
        h = self.c.get(path).get_data(as_text=True)
        self.assertIn("tag stok tersedia", h); self.assertNotIn("<fieldset disabled", h); self.assertIn("Kirim pesanan via WhatsApp", h)
        with self.app.app_context():
            from adf_app.db import q_one
            lid = q_one("SELECT id FROM livery WHERE slug='livery-lengkung-krem-emas'")["id"]
        t = self.tok("/admin/livery")
        # tandai terjual lewat tombol cepat
        self.assertEqual(self.c.post(f"/admin/livery/{lid}/status", data={"_csrf": t}).status_code, 302)
        anon = self.app.test_client()
        h = anon.get(path).get_data(as_text=True)
        self.assertIn("tag stok terjual", h); self.assertIn("<fieldset disabled", h); self.assertIn("Sudah terjual", h)
        self.assertIn("sudah terjual", anon.get("/katalog").get_data(as_text=True).lower())
        self.assertIn("stok-kartu terjual", anon.get("/katalog").get_data(as_text=True))   # tetap tampil di katalog
        # server menolak pesanan walau form dipaksa kirim
        ta = re.search(r'name="_csrf" value="([^"]+)"', h).group(1)
        r = anon.post(path + "/pesan", data={"_csrf": ta, "nama": "Budi"})
        self.assertEqual(r.status_code, 302); self.assertNotIn("/pesanan/", r.headers["Location"])
        with self.app.app_context():
            self.assertEqual(q_one("SELECT COUNT(*) AS n FROM pesanan")["n"], 0)
        # kembali tersedia
        self.c.post(f"/admin/livery/{lid}/status", data={"_csrf": t})
        self.assertEqual(anon.post(path + "/pesan", data={"_csrf": ta, "nama": "Budi"}).status_code, 302)
        with self.app.app_context():
            self.assertEqual(q_one("SELECT COUNT(*) AS n FROM pesanan")["n"], 1)
        # dropdown di form admin menyimpan status
        r = self.c.post("/admin/livery/baru", data={"_csrf": t, "kode": "ADF-900", "nama": "Livery Habis", "kategori": "garis", "harga": "30000", "status": "terjual", "aktif": "1"})
        self.assertEqual(r.status_code, 302)
        with self.app.app_context():
            self.assertEqual(q_one("SELECT status FROM livery WHERE kode='ADF-900'")["status"], "terjual")

    def test_slider_foto_detail(self):
        self.login()
        t = self.tok("/admin/livery/baru")
        r = self.c.post("/admin/livery/baru", data={"_csrf": t, "kode": "ADF-901", "nama": "Livery Tiga Foto", "kategori": "garis", "harga": "30000", "aktif": "1",
                        "foto": [(self._foto(800, 800), "a.png"), (self._foto(1000, 480), "b.png"), (self._foto(1000, 480), "c.png")]},
                        content_type="multipart/form-data")
        self.assertEqual(r.status_code, 302)
        h = self.c.get("/livery/livery-tiga-foto").get_data(as_text=True)
        self.assertIn("foto-slider", h); self.assertEqual(h.count('class="slide '), 3)
        self.assertEqual(h.count("slide kotak"), 1); self.assertEqual(h.count("slide lebar"), 2)   # utama kotak, lainnya 2:1
        self.assertIn("slider-panah kanan", h); self.assertEqual(h.count('role="tab"'), 3)
        # kartu katalog memakai foto utama (pertama, kotak)
        berkas = re.findall(r'<img src="(/media/[^"]+)"', h.split("foto-slider")[1])[:3]
        kat = self.c.get("/katalog").get_data(as_text=True)
        stem = lambda b: os.path.splitext(os.path.basename(b))[0]
        self.assertIn(stem(berkas[0]), kat)
        # kartu memakai thumbnail kecil yang dibuat otomatis (bukan foto asli 1000 px)
        thumb = re.search(r'/media/(%s-w640\.jpg)' % re.escape(stem(berkas[0])), kat)
        self.assertIsNotNone(thumb)
        pth = os.path.join(self.tmp, "up", thumb.group(1))
        self.assertTrue(os.path.exists(pth))
        with Image.open(pth) as im:
            self.assertLessEqual(im.width, 640)
        # menghapus livery ikut menghapus thumbnail
        with self.app.app_context():
            from adf_app.db import q_one
            lid = q_one("SELECT id FROM livery WHERE slug='livery-tiga-foto'")["id"]
        t = self.tok("/admin/livery")
        self.c.post(f"/admin/livery/{lid}/hapus", data={"_csrf": t})
        self.assertFalse(os.path.exists(pth))

    def test_migrasi_status(self):
        import sqlite3
        db = os.path.join(self.tmp, "lama.db")
        c = sqlite3.connect(db)
        c.executescript("CREATE TABLE livery (id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT NOT NULL UNIQUE, nama TEXT NOT NULL, kategori TEXT NOT NULL, harga INTEGER NOT NULL DEFAULT 0, deskripsi TEXT NOT NULL DEFAULT '', badge TEXT NOT NULL DEFAULT '', aktif INTEGER NOT NULL DEFAULT 1, dibuat TEXT NOT NULL, diubah TEXT NOT NULL);"
                        "INSERT INTO livery (slug,nama,kategori,harga,dibuat,diubah) VALUES ('x','X','garis',30000,'t','t');")
        c.commit(); c.close()
        app = create_app({"DATABASE": db, "UPLOAD_DIR": os.path.join(self.tmp, "up2"), "TESTING": True})
        with app.app_context():
            init_db(seed=False); init_db(seed=False)   # aman dijalankan berulang
            from adf_app.db import q_one
            self.assertEqual(q_one("SELECT status FROM livery WHERE slug='x'")["status"], "tersedia")

    def test_selesai_menandai_terjual_dan_filter(self):
        path = "/livery/livery-lengkung-krem-emas"
        self.c.post(path + "/pesan", data={"_csrf": self.tok(path), "nama": "Siti"})
        self.login(); t = self.tok("/admin/pesanan")
        with self.app.app_context():
            from adf_app.db import q_one
            pid = q_one("SELECT id FROM pesanan")["id"]
        r = self.c.post(f"/admin/pesanan/{pid}", data={"_csrf": t, "status": "selesai"}, follow_redirects=True)
        self.assertIn("otomatis ditandai terjual", r.get_data(as_text=True))
        with self.app.app_context():
            self.assertEqual(q_one("SELECT status FROM livery WHERE slug='livery-lengkung-krem-emas'")["status"], "terjual")
        anon = self.app.test_client()
        semua = anon.get("/katalog").get_data(as_text=True)
        self.assertIn("Livery Lengkung Krem Emas", semua)
        self.assertLess(semua.index("Livery Garis Hijau Putih"), semua.index("Livery Lengkung Krem Emas"))   # terjual di bawah
        tersedia = anon.get("/katalog?stok=tersedia").get_data(as_text=True)
        self.assertNotIn("Livery Lengkung Krem Emas", tersedia); self.assertIn("Livery Garis Hijau Putih", tersedia)
        self.assertIn("stok=tersedia", anon.get("/katalog?stok=tersedia&kategori=garis").get_data(as_text=True))
        terjual = anon.get("/katalog?stok=terjual").get_data(as_text=True)
        self.assertIn("Livery Lengkung Krem Emas", terjual); self.assertNotIn("Livery Garis Hijau Putih", terjual)
        self.assertIn("stok=terjual", anon.get("/katalog?stok=terjual&kategori=lengkung").get_data(as_text=True))
        self.assertIn("Livery Garis Hijau Putih", anon.get("/katalog?stok=ngawur").get_data(as_text=True))

    def test_cadangan(self):
        import zipfile, sqlite3
        self.assertEqual(self.c.get("/admin/cadangan").status_code, 302)          # wajib login
        self.login()
        self.assertEqual(self.c.get("/admin/cadangan").status_code, 200)
        r = self.c.post("/admin/cadangan", data={"_csrf": self.tok("/admin/cadangan")})
        self.assertEqual(r.status_code, 200); self.assertEqual(r.mimetype, "application/zip")
        z = zipfile.ZipFile(io.BytesIO(r.data)); nama = z.namelist()
        self.assertIn("adf-concept.db", nama); self.assertTrue(any(n.startswith("uploads/") for n in nama))
        self.assertFalse(any(".env" in n or "secret" in n for n in nama))
        self.assertFalse(any("-w640" in n for n in nama))
        db = os.path.join(self.tmp, "pulih.db")
        with open(db, "wb") as f:
            f.write(z.read("adf-concept.db"))
        con = sqlite3.connect(db)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM livery").fetchone()[0], 2); con.close()

    def test_reset_password_cli(self):
        runner = self.app.test_cli_runner()
        r = runner.invoke(args=["reset-password", "--password", "baru12345"])
        self.assertEqual(r.exit_code, 0, r.output); self.assertIn("diganti", r.output)
        self.assertEqual(self.login().status_code, 200)                             # sandi lama tidak berlaku
        t = self.tok("/admin/masuk")
        self.assertEqual(self.c.post("/admin/masuk", data={"_csrf": t, "username": "admin", "password": "baru12345"}).status_code, 302)
        self.assertNotEqual(runner.invoke(args=["reset-password", "--username", "tidakada", "--password", "baru12345"]).exit_code, 0)
        self.assertNotEqual(runner.invoke(args=["reset-password", "--password", "pendek"]).exit_code, 0)
        with self.app.app_context():
            run("INSERT INTO users (username,pw_hash,dibuat) VALUES (?,?,?)", ("admin2", hash_pw("rahasia123"), now_iso()))
        self.assertIn("beberapa admin", runner.invoke(args=["reset-password", "--password", "baru12345"]).output)

    def test_pratinjau_tautan(self):
        h = self.c.get("/").get_data(as_text=True)
        self.assertIn('property="og:image" content="http://localhost/static/img/og.jpg"', h)
        self.assertIn('property="og:title" content="Livery Bus Simulator Indonesia', h); self.assertIn("summary_large_image", h)
        d = self.c.get("/livery/livery-lengkung-krem-emas").get_data(as_text=True)
        self.assertRegex(d, r'property="og:image" content="http://localhost/media/contoh-tam-1-w960\.jpg"')
        self.assertIn("Livery Lengkung Krem Emas", re.search(r'og:title" content="([^"]+)"', d).group(1))

    def test_halaman_dan_konten(self):
        self.login(); t = self.tok("/admin/halaman/baru")
        r = self.c.post("/admin/halaman/baru", data={"_csrf": t, "judul": "FAQ Penting", "isi": "<b>halo</b>\n\nSatu", "di_menu": "1", "aktif": "1"})
        self.assertEqual(r.status_code, 302)
        h = self.c.get("/p/faq-penting").get_data(as_text=True)
        self.assertIn("&lt;b&gt;halo", h); self.assertIn("FAQ Penting", h)
        self.c.post("/admin/konten/beranda", data={"_csrf": t, "hero_judul": "Judul Baru Uji"})
        self.assertIn("Judul Baru Uji", self.c.get("/").get_data(as_text=True))

    def test_pesanan_status(self):
        path = "/livery/livery-lengkung-krem-emas"; t = self.tok(path)
        self.c.post(path + "/pesan", data={"_csrf": t, "nama": "Siti"})
        self.login(); t = self.tok("/admin/pesanan")
        self.assertIn("Siti", self.c.get("/admin/pesanan").get_data(as_text=True))
        with self.app.app_context():
            from adf_app.db import q_one
            pid = q_one("SELECT id FROM pesanan")["id"]
        self.c.post(f"/admin/pesanan/{pid}", data={"_csrf": t, "status": "selesai", "catatan_admin": "lunas"})
        with self.app.app_context():
            self.assertEqual(q_one("SELECT status FROM pesanan")["status"], "selesai")

    def _tok(self, client, path):
        return re.search(r'name="_csrf" value="([^"]+)"', client.get(path).get_data(as_text=True)).group(1)

    def test_ganti_sandi_verifikasi_email(self):
        from unittest import mock
        from adf_app.db import q_one
        self.login(); t = self.tok("/admin/akun")
        # tanpa email: ditolak
        r = self.c.post("/admin/akun/sandi", data={"_csrf": t, "lama": "rahasia123", "baru": "barubaru99", "ulang": "barubaru99"}, follow_redirects=True)
        self.assertIn("Isi email Anda dulu", r.get_data(as_text=True))
        self.c.post("/admin/akun/profil", data={"_csrf": t, "username": "admin", "email": "own@mail.com", "konfirmasi": "rahasia123"})
        kirim = {}
        with mock.patch("adf_app.admin.kirim_email", lambda to, sub, isi: (kirim.update(to=to, isi=isi) or (True, "smtp"))):
            r = self.c.post("/admin/akun/sandi", data={"_csrf": t, "lama": "salah", "baru": "barubaru99", "ulang": "barubaru99"}, follow_redirects=True)
            self.assertIn("lama salah", r.get_data(as_text=True)); self.assertEqual(kirim, {})
            r = self.c.post("/admin/akun/sandi", data={"_csrf": t, "lama": "rahasia123", "baru": "barubaru99", "ulang": "barubaru99"})
            self.assertEqual(r.status_code, 302); self.assertIn("/akun/verifikasi", r.headers["Location"])
        self.assertEqual(kirim["to"], "own@mail.com")
        kode = re.search(r"\b(\d{6})\b", kirim["isi"]).group(1)
        # sandi BELUM berubah sebelum kode benar
        with self.app.app_context():
            from adf_app.security import verify_pw
            self.assertTrue(verify_pw(q_one("SELECT pw_hash FROM users WHERE id=1")["pw_hash"], "rahasia123"))
        t = self.tok("/admin/akun/verifikasi")
        salah = "000000" if kode != "000000" else "111111"
        r = self.c.post("/admin/akun/verifikasi", data={"_csrf": t, "kode": salah}, follow_redirects=True)
        self.assertIn("Kode salah", r.get_data(as_text=True))
        r = self.c.post("/admin/akun/verifikasi", data={"_csrf": t, "kode": kode}); self.assertEqual(r.status_code, 302)
        with self.app.app_context():
            self.assertTrue(verify_pw(q_one("SELECT pw_hash FROM users WHERE id=1")["pw_hash"], "barubaru99"))
            self.assertIsNone(q_one("SELECT 1 FROM verifikasi"))
        self.assertEqual(self.c.get("/admin/livery").status_code, 200)

    def test_verifikasi_dibatasi_percobaan(self):
        from unittest import mock
        from adf_app.db import q_one
        self.login(); t = self.tok("/admin/akun")
        self.c.post("/admin/akun/profil", data={"_csrf": t, "username": "admin", "email": "own@mail.com", "konfirmasi": "rahasia123"})
        with mock.patch("adf_app.admin.kirim_email", lambda *a: (True, "smtp")):
            self.c.post("/admin/akun/sandi", data={"_csrf": t, "lama": "rahasia123", "baru": "barubaru99", "ulang": "barubaru99"})
        t = self.tok("/admin/akun/verifikasi")
        for _ in range(5):
            self.c.post("/admin/akun/verifikasi", data={"_csrf": t, "kode": "abc"})
        with self.app.app_context(): self.assertIsNone(q_one("SELECT 1 FROM verifikasi"))   # dibatalkan setelah 5 kali salah

    def test_lupa_kata_sandi(self):
        from unittest import mock
        from adf_app.db import q_one
        from adf_app.security import verify_pw
        self.login(); t = self.tok("/admin/akun")
        self.c.post("/admin/akun/profil", data={"_csrf": t, "username": "admin", "email": "own@mail.com", "konfirmasi": "rahasia123"})
        c2 = self.app.test_client()
        self.assertIn("Lupa kata sandi?", c2.get("/admin/masuk").get_data(as_text=True))
        kirim = []
        with mock.patch("adf_app.admin.kirim_email", lambda to, sub, isi: (kirim.append((to, isi)) or (True, "smtp"))):
            t2 = self._tok(c2, "/admin/lupa")
            # email tidak terdaftar: respons sama, tidak ada email terkirim
            r = c2.post("/admin/lupa", data={"_csrf": t2, "ident": "tidakada@x.co"}, follow_redirects=True)
            self.assertIn("Jika akun dengan email itu ada", r.get_data(as_text=True)); self.assertEqual(kirim, [])
            r = c2.post("/admin/lupa", data={"_csrf": t2, "ident": "OWN@mail.com"}, follow_redirects=True)
            self.assertIn("Jika akun dengan email itu ada", r.get_data(as_text=True))
        self.assertEqual(kirim[0][0], "own@mail.com")
        kode = re.search(r"\b(\d{6})\b", kirim[0][1]).group(1)
        t2 = self._tok(c2, "/admin/lupa/kode")
        salah = "000000" if kode != "000000" else "111111"
        r = c2.post("/admin/lupa/kode", data={"_csrf": t2, "kode": salah, "baru": "Baru12345", "ulang": "Baru12345"}, follow_redirects=True)
        self.assertIn("Kode salah", r.get_data(as_text=True))
        r = c2.post("/admin/lupa/kode", data={"_csrf": t2, "kode": kode, "baru": "lemah", "ulang": "lemah"}, follow_redirects=True)
        self.assertIn("minimal 8", r.get_data(as_text=True))
        with self.app.app_context(): self.assertTrue(verify_pw(q_one("SELECT pw_hash FROM users WHERE id=1")["pw_hash"], "rahasia123"))
        r = c2.post("/admin/lupa/kode", data={"_csrf": t2, "kode": kode, "baru": "Baru12345", "ulang": "Baru12345"})
        self.assertEqual(r.status_code, 302)
        with self.app.app_context():
            self.assertTrue(verify_pw(q_one("SELECT pw_hash FROM users WHERE id=1")["pw_hash"], "Baru12345"))
            self.assertIsNone(q_one("SELECT 1 FROM reset_sandi"))
        # sesi lama ikut keluar, kode tidak bisa dipakai dua kali
        self.assertEqual(self.c.get("/admin/livery").status_code, 302)
        r = c2.post("/admin/lupa/kode", data={"_csrf": t2, "kode": kode, "baru": "Lagi12345", "ulang": "Lagi12345"}, follow_redirects=True)
        self.assertEqual(c2.get("/admin/lupa/kode").status_code, 302)   # session reset_ident sudah bersih

    def test_lupa_dibatasi(self):
        from unittest import mock
        from adf_app.db import q_one
        self.login(); t = self.tok("/admin/akun")
        self.c.post("/admin/akun/profil", data={"_csrf": t, "username": "admin", "email": "own@mail.com", "konfirmasi": "rahasia123"})
        c2 = self.app.test_client()
        with mock.patch("adf_app.admin.kirim_email", lambda *a: (True, "smtp")):
            t2 = self._tok(c2, "/admin/lupa")
            c2.post("/admin/lupa", data={"_csrf": t2, "ident": "own@mail.com"})
            t2 = self._tok(c2, "/admin/lupa/kode")
            for _ in range(5):
                c2.post("/admin/lupa/kode", data={"_csrf": t2, "kode": "abc", "baru": "Baru12345", "ulang": "Baru12345"})
        with self.app.app_context(): self.assertIsNone(q_one("SELECT 1 FROM reset_sandi"))

    def test_profil_dan_kelola_admin(self):
        from adf_app.db import q_one
        self.login(); t = self.tok("/admin/akun")
        self.c.post("/admin/akun/profil", data={"_csrf": t, "username": "pemilik", "email": "Pemilik@Mail.com", "konfirmasi": "rahasia123"})
        with self.app.app_context():
            u = q_one("SELECT username,email FROM users WHERE id=1"); self.assertEqual((u["username"], u["email"]), ("pemilik", "pemilik@mail.com"))
        r = self.c.post("/admin/akun/profil", data={"_csrf": t, "username": "hacker", "email": "a@b.co", "konfirmasi": "salah"}, follow_redirects=True)
        self.assertIn("Kata sandi Anda salah", r.get_data(as_text=True))
        t = self.tok("/admin/pengguna")
        base = {"_csrf": t, "email": "dua@y.co", "username": "admin2", "password": "abc12345", "ulang": "abc12345", "konfirmasi": "rahasia123"}
        for ubah, kata in [({"email": "bukan-email"}, "Format email"), ({"username": "a"}, "Username 3-30"), ({"username": "pemilik"}, "Username itu sudah dipakai"),
                           ({"password": "pendek", "ulang": "pendek"}, "minimal 8"), ({"ulang": "beda12345"}, "tidak sama"), ({"konfirmasi": "x"}, "konfirmasi")]:
            r = self.c.post("/admin/pengguna/baru", data={**base, **ubah})
            self.assertEqual(r.status_code, 400, ubah); self.assertIn(kata, r.get_data(as_text=True), ubah)
        self.assertEqual(self.c.post("/admin/pengguna/baru", data=base).status_code, 302)
        r = self.c.post("/admin/pengguna/baru", data={**base, "username": "admin3"})
        self.assertIn("Email itu sudah dipakai", r.get_data(as_text=True))
        c2 = self.app.test_client()
        r = c2.post("/admin/masuk", data={"_csrf": self._tok(c2, "/admin/masuk"), "username": "dua@y.co", "password": "abc12345"})
        self.assertEqual(r.status_code, 302); self.assertEqual(c2.get("/admin/livery").status_code, 200)
        r = self.c.post("/admin/pengguna/1/hapus", data={"_csrf": t}, follow_redirects=True)
        self.assertIn("tidak bisa menghapus akun yang sedang dipakai", r.get_data(as_text=True))
        with self.app.app_context(): uid = q_one("SELECT id FROM users WHERE username='admin2'")["id"]
        self.c.post(f"/admin/pengguna/{uid}/hapus", data={"_csrf": t})
        self.assertEqual(c2.get("/admin/livery").status_code, 302)      # sesi admin yang dihapus ikut keluar


if __name__ == "__main__":
    unittest.main()
