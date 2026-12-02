"""Fungsi bantu kecil: slug, format rupiah, tautan WhatsApp, simpan foto."""
import re
import secrets
import unicodedata
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageOps, UnidentifiedImageError


def slugify(teks):
    t = unicodedata.normalize("NFKD", teks).encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-zA-Z0-9]+", "-", t).strip("-").lower()
    return t or "item"


def unik_slug(dasar, ada):
    """ada(slug) -> True bila sudah dipakai."""
    slug, n = dasar, 2
    while ada(slug):
        slug = f"{dasar}-{n}"
        n += 1
    return slug


def rupiah(n):
    try:
        return "Rp" + f"{int(n):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "Rp0"


def normal_kode(teks):
    """'adf 001' -> 'ADF-001'. Hanya huruf, angka, titik, strip."""
    t = re.sub(r"\s+", "-", (teks or "").strip().upper())
    return t


def kode_valid(kode):
    return bool(re.fullmatch(r"[A-Z0-9][A-Z0-9._-]{1,19}", kode))


def angka(teks, default=0):
    """'45.000' / 'Rp 45000' -> 45000"""
    digits = re.sub(r"\D", "", teks or "")
    return int(digits) if digits else default


def nomor_wa(teks):
    d = re.sub(r"\D", "", teks or "")
    if d.startswith("0"):
        d = "62" + d[1:]
    return d


def tautan_wa(nomor, pesan):
    return f"https://wa.me/{nomor_wa(nomor)}?text={quote(pesan, safe='')}"


def kode_pesanan():
    alfabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "ADF-" + "".join(secrets.choice(alfabet) for _ in range(6))


def thumb_nama(folder, berkas, lebar=640):
    """Nama berkas versi kecil (dibuat sekali, saat pertama dibutuhkan). Jika gagal atau foto sudah kecil,
    mengembalikan berkas asli."""
    if not berkas:
        return berkas
    kecil = f"{Path(berkas).stem}-w{lebar}.jpg"
    tujuan = Path(folder) / kecil
    if tujuan.exists():
        return kecil
    try:
        with Image.open(Path(folder) / berkas) as im:
            if im.width <= lebar:
                return berkas
            im = im.convert("RGB").resize((lebar, max(1, round(im.height * lebar / im.width))), Image.LANCZOS)
        sementara = tujuan.with_name(f"{kecil}.{secrets.token_hex(4)}.tmp")
        im.save(sementara, "JPEG", quality=80, optimize=True, progressive=True)
        sementara.replace(tujuan)
        return kecil
    except Exception:
        return berkas


def simpan_foto(file_storage, folder):
    """Validasi dan simpan foto sebagai JPEG (maks 1400 px). Mengembalikan nama berkas."""
    try:
        img = Image.open(file_storage.stream)
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError("Berkas bukan gambar yang valid (pakai JPG, PNG, atau WEBP).")
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[-1])
        img = bg
    else:
        img = img.convert("RGB")
    img.thumbnail((1400, 1400))
    nama = f"livery-{secrets.token_hex(8)}.jpg"
    Path(folder).mkdir(parents=True, exist_ok=True)
    img.save(Path(folder) / nama, "JPEG", quality=84, optimize=True, progressive=True)
    return nama
