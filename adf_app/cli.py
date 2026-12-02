"""Perintah terminal: flask init-db, flask create-admin, flask reset-password."""
import getpass

import click

from .db import init_db, now_iso, q_all, q_one, run
from .security import hash_pw, validate_password


def register(app):
    @app.cli.command("init-db")
    def init_db_cmd():
        """Buat tabel dan isi livery contoh bila masih kosong."""
        init_db()
        click.echo("Database siap.")

    @app.cli.command("create-admin")
    @click.option("--username", prompt="Username admin")
    @click.option("--password", default=None, help="Jika kosong, akan ditanyakan.")
    @click.option("--email", default="", help="Email admin (opsional di terminal, bisa diisi nanti lewat halaman Akun).")
    @click.option("--hanya-jika-kosong", is_flag=True, help="Lewati bila sudah ada akun admin.")
    def create_admin(username, password, email, hanya_jika_kosong):
        """Buat akun admin (atau ganti kata sandinya bila username sudah ada)."""
        if hanya_jika_kosong and q_one("SELECT 1 FROM users LIMIT 1"):
            click.echo("Akun admin sudah ada, dilewati.")
            return
        username = username.strip().lower()
        if len(username) < 3:
            raise click.ClickException("Username minimal 3 karakter.")
        if password is None:
            password = getpass.getpass("Kata sandi: ")
            if password != getpass.getpass("Ulangi kata sandi: "):
                raise click.ClickException("Kedua kata sandi tidak sama.")
        msg = validate_password(password)
        if msg:
            raise click.ClickException(msg)
        row = q_one("SELECT id, session_version FROM users WHERE username = ?", (username,))
        if row:
            run("UPDATE users SET pw_hash = ?, session_version = ? WHERE id = ?",
                (hash_pw(password), row["session_version"] + 1, row["id"]))
            click.echo(f"Kata sandi {username} diganti.")
        else:
            run("INSERT INTO users (username, email, pw_hash, dibuat) VALUES (?,?,?,?)",
                (username, email.strip().lower(), hash_pw(password), now_iso()))
            click.echo(f"Admin {username} dibuat.")

    @app.cli.command("reset-password")
    @click.option("--username", default=None, help="Username atau email admin. Boleh dikosongkan jika hanya ada satu admin.")
    @click.option("--password", default=None, help="Jika kosong, akan ditanyakan.")
    def reset_password(username, password):
        """Atur ulang kata sandi admin tanpa email (cadangan jika kode email tidak sampai)."""
        admins = q_all("SELECT id, username, email, session_version FROM users ORDER BY id")
        if not admins:
            raise click.ClickException("Belum ada admin. Buat dengan: flask create-admin --username NAMA --email EMAIL")
        if username:
            kunci = username.strip().lower()
            cocok = [a for a in admins if kunci in (a["username"], a["email"])]
            if not cocok:
                raise click.ClickException("Admin tidak ditemukan. Admin yang ada: " + ", ".join(a["username"] for a in admins))
        elif len(admins) == 1:
            cocok = admins
        else:
            raise click.ClickException("Ada beberapa admin (" + ", ".join(a["username"] for a in admins) + "). Tambahkan --username NAMA.")
        akun = cocok[0]
        if password is None:
            password = getpass.getpass(f"Kata sandi baru untuk {akun['username']}: ")
            if password != getpass.getpass("Ulangi kata sandi: "):
                raise click.ClickException("Kedua kata sandi tidak sama.")
        msg = validate_password(password)
        if msg:
            raise click.ClickException(msg)
        run("UPDATE users SET pw_hash = ?, session_version = ? WHERE id = ?", (hash_pw(password), akun["session_version"] + 1, akun["id"]))
        run("DELETE FROM verifikasi WHERE user_id = ?", (akun["id"],))
        run("DELETE FROM reset_sandi WHERE user_id = ?", (akun["id"],))
        run("DELETE FROM rate_hits WHERE key LIKE 'login-%'")        # buka blokir percobaan login
        click.echo(f"Kata sandi {akun['username']} diganti. Semua sesi lama otomatis keluar. Silakan login lagi.")
