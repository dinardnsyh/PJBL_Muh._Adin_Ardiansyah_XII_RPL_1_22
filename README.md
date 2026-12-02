# ADF CONCEPT: Website Marketplace Livery

Flask + SQLite, struktur sama seperti proyek Data Keluarga Siswa. Pembeli melihat katalog dan mengisi form pesan,
lalu dilanjutkan ke WhatsApp. Admin mengelola livery, pesanan, dan teks halaman.

## Fitur
- **Pembeli**: Beranda, Katalog (filter Garis/Lengkung, cari, urutkan), Detail livery + form pesan (Nama dan Catatan), Cara Order, Kontak, halaman buatan admin.
- **Admin** (`/admin`): login, ringkasan, kelola livery (tambah/ubah/hapus/sembunyikan, upload sampai 6 foto), pesanan (ubah status + catatan), ubah teks halaman, tambah halaman baru, ganti kata sandi, ubah username dan email, serta tambah atau hapus admin lain (menu Kelola admin). Login bisa memakai username atau email. Semua dropdown di website memakai tampilan kustom.
- **Status stok**: tiap livery Tersedia atau Terjual. Livery terjual tetap tampil di katalog (urutan paling akhir), tetapi form pesan dikunci. Pesanan yang diubah ke **Selesai** otomatis menandai livery terjual. Katalog punya filter "Tersedia saja".
- **Pratinjau tautan** (Open Graph): saat link website atau livery dibagikan ke WhatsApp/IG/Facebook muncul judul, deskripsi, dan gambar (butuh HTTPS; `TRUST_PROXY=1` di PythonAnywhere; platform menyimpan pratinjau lama beberapa hari).
- **Foto kecil otomatis**: kartu katalog dan beranda memakai versi kecil (`-w640.jpg`) yang dibuat saat pertama dibuka, jadi halaman lebih ringan.
- **Cadangan**: Admin → Cadangan → Unduh (.zip berisi database dan foto; tanpa `.env` dan kunci rahasia).
- Saat admin login, tampil kotak kecil "ADMIN" di pojok halaman pembeli untuk mengubah halaman yang sedang dibuka.
- Keamanan: CSRF, kata sandi ter-hash, batas percobaan login, batas pesanan per perangkat, validasi dan konversi foto, CSP.

## Mencoba di laptop dan HP (sebelum deploy)
1. Pasang Python 3.10+ (centang "Add Python to PATH" di Windows), ekstrak zip.
2. **Windows**: klik dua kali `jalankan.bat`. **Mac/Linux**: `bash jalankan.sh`.
3. Laptop: buka http://127.0.0.1:5000. Admin: http://127.0.0.1:5000/admin (username `admin`, sandi `Demo12345`).
4. HP: sambungkan ke Wi-Fi yang sama dengan laptop, lalu buka `http://<IPv4 laptop>:5000` (alamatnya dicetak di jendela skrip). Jika tidak terbuka, izinkan Python di Windows Firewall (jaringan Private).
5. Tanpa HP: tekan F12 di browser lalu ikon HP (device toolbar) untuk melihat tampilan ponsel.

**Reset data uji:** klik `reset-data-uji.bat` (Mac/Linux: `bash reset-data-uji.sh`) untuk menghapus folder `instance/`. Livery, pesanan, foto upload, dan akun admin kembali ke awal.

**Penting:** akun `admin / Demo12345` hanya untuk uji coba. Sebelum deploy, hapus folder `instance/` agar akun dan data uji ikut hilang, lalu buat admin baru dengan sandi sendiri (lihat langkah deploy).

## Menjalankan manual
```bash
pip install -r requirements.txt
export FLASK_APP=app
flask create-admin        # buat akun admin (database dan 2 livery contoh dibuat otomatis)
flask run
```
Buka http://127.0.0.1:5000 dan http://127.0.0.1:5000/admin. Tes: `python -m unittest discover -s tests -t .`

## Deploy di PythonAnywhere (langkah demi langkah)
Ganti `USERNAME` dengan username PythonAnywhere Anda.

1. **Unggah**: tab **Files** → masuk folder `/home/USERNAME/` → **Upload a file** → pilih `adf-concept.zip`.
2. **Ekstrak**: tab **Consoles** → **Bash**, lalu:
   ```bash
   cd ~ && unzip adf-concept.zip
   ```
   Hasilnya folder `/home/USERNAME/adf-concept`.
3. **Pasang Pillow** (Flask sudah tersedia). Di console yang sama:
   ```bash
   pip install --user Pillow
   ```
   Jika Anda memakai virtualenv, aktifkan dulu lalu `pip install -r requirements.txt`.
4. **Buat web app**: tab **Web** → **Add a new web app** → **Manual configuration** → pilih Python (3.10 atau lebih baru; samakan dengan proyek Data Siswa Anda).
5. **File WSGI**: di tab Web klik tautan *WSGI configuration file*, hapus isinya, tempel isi `wsgi_pythonanywhere.py` (ganti USERNAME), simpan.
6. **Isi `.env` di server** (file ini tidak ikut di zip; salin dari `.env.example` lalu ubah):
   ```bash
   cd ~/adf-concept && cp .env.example .env && nano .env
   ```
   Wajib: `COOKIE_SECURE=1`, `TRUST_PROXY=1`. Isi `SMTP_*` bila ingin kode verifikasi lewat email (lihat bagian Email di bawah).
7. **Buat admin pertama** (console Bash):
   ```bash
   cd ~/adf-concept
   export FLASK_APP=app
   flask create-admin --username NAMAANDA --email email@anda.com
   ```
   Isi kata sandi (minimal 8 karakter, huruf dan angka) dan gunakan sandi yang kuat.
8. **Berkas statis (opsional, lebih cepat)**: di tab Web bagian *Static files*, tambah URL `/static/` → Directory `/home/USERNAME/adf-concept/adf_app/static`.
9. Klik **Reload** (tombol hijau) di tab Web. Buka `https://USERNAME.pythonanywhere.com`. Admin: `/admin`. Setiap kali `.env` diubah, Reload lagi.

### Setelah live
- Ganti foto dan harga di **Admin → Kelola livery**. Nama dan harga 2 livery contoh hanya awalan, silakan sesuaikan.
- Cadangkan folder `instance/` (database, foto upload, kunci rahasia) secara berkala: unduh lewat tab Files.
- Lupa sandi admin: `flask create-admin --username admin` (username sama = sandi diganti).
- Jika ada galat 500: tab Web → *Error log*.
- Akun gratis PythonAnywhere: situs hanya di alamat `USERNAME.pythonanywhere.com`, dan harus di-Reload/perpanjang berkala (tombol "Run until 3 months from today" di tab Web).

## Email untuk kode verifikasi ganti sandi
Ganti kata sandi admin memerlukan kode 6 angka (berlaku 10 menit, maksimal 5 kali salah) yang dikirim ke email admin.
- **Uji coba di laptop:** biarkan `SMTP_HOST` kosong di `.env`. Kode tidak dikirim, tetapi dicetak di jendela hitam server.
- **Email sungguhan (contoh Gmail):** aktifkan verifikasi 2 langkah di akun Google, buat *App password* (sandi aplikasi 16 karakter), lalu isi `.env`:
  `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USER=alamat@gmail.com`, `SMTP_PASSWORD=<sandi aplikasi>`, `SMTP_FROM=alamat@gmail.com`. Restart server.
- **PythonAnywhere:** akun gratis membatasi koneksi keluar ke daftar situs tertentu, SMTP biasanya diblokir. Pengecualian hanya untuk Gmail (port 587, STARTTLS) dan kadang terblokir sementara; uji dulu dengan fitur Lupa kata sandi. Cadangan: akun berbayar, atau layanan email berbasis HTTP (Mailgun/SendGrid). Info: https://www.pythonanywhere.com/wiki/SMTPForFreeUsers

## Kode livery dan kode pesanan
- **Kode livery** diisi sendiri oleh admin di form livery (contoh `ADF-003`, wajib dan unik). Tampil di kartu katalog, halaman detail, pesan WhatsApp, dan daftar pesanan.
- **Kode pesanan** (`ADF-XXXXXX`) dibuat otomatis oleh sistem untuk setiap pesanan yang masuk, sebagai nomor pesanan.

## Lupa kata sandi
Di halaman masuk admin ada tautan "Lupa kata sandi?". Masukkan email atau username, lalu kode 6 angka dikirim ke email admin (pakai pengaturan SMTP yang sama). Masukkan kode dan kata sandi baru. Kode berlaku 10 menit dan dibatalkan setelah 5 kali salah. Respons halaman sama untuk akun yang ada maupun tidak, supaya orang luar tidak bisa menebak email admin. Admin yang belum mengisi email tidak bisa memakai fitur ini; jalan keluarnya `flask create-admin --username <nama>`.

## Lupa semua kata sandi admin (tanpa email)
Di Bash console server: `cd ~/adf-concept && source venv/bin/activate && flask --app app reset-password` (tambah `--username <nama>` bila admin lebih dari satu). Sandi baru diminta lewat prompt; semua sesi login lama dikeluarkan.

## Struktur
```
app.py                 titik masuk (create_app)
adf_app/__init__.py    pengaturan, keamanan, template filter
adf_app/publik.py      halaman pembeli      adf_app/admin.py  halaman admin
adf_app/db.py          SQLite + data awal   adf_app/schema.sql tabel
adf_app/cli.py         flask create-admin   adf_app/templates, static
instance/              dibuat otomatis: database, uploads, secret_key
```
