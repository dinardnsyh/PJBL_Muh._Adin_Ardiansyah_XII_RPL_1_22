"""Pengiriman email lewat SMTP (misalnya Gmail). Jika SMTP belum diisi, kode dicetak di log server."""
import smtplib
import ssl
import sys
from email.message import EmailMessage

from flask import current_app


def smtp_aktif():
    return bool(current_app.config.get("SMTP_HOST"))


def kirim_email(tujuan, subjek, isi):
    """Mengembalikan (berhasil, mode). mode: 'smtp' atau 'konsol'."""
    c = current_app.config
    if not c.get("SMTP_HOST"):
        print(f"\n[EMAIL UJI COBA, SMTP belum diatur] Kepada: {tujuan}\nSubjek: {subjek}\n{isi}\n", file=sys.stderr, flush=True)
        return True, "konsol"
    msg = EmailMessage()
    msg["From"] = c.get("SMTP_FROM") or c.get("SMTP_USER")
    msg["To"] = tujuan
    msg["Subject"] = subjek
    msg.set_content(isi)
    try:
        if c.get("SMTP_SECURITY") == "ssl":
            srv = smtplib.SMTP_SSL(c["SMTP_HOST"], c["SMTP_PORT"], timeout=15, context=ssl.create_default_context())
        else:
            srv = smtplib.SMTP(c["SMTP_HOST"], c["SMTP_PORT"], timeout=15)
            srv.starttls(context=ssl.create_default_context())
        with srv:
            if c.get("SMTP_USER"):
                srv.login(c["SMTP_USER"], c.get("SMTP_PASSWORD", ""))
            srv.send_message(msg)
        return True, "smtp"
    except (OSError, smtplib.SMTPException) as e:
        current_app.logger.error("Gagal kirim email: %s", e)
        return False, "smtp"
