import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()  # baca file .env (hanya untuk lokal)

# Pilihan dropdown, dipakai oleh form dan API
DAFTAR_KATEGORI = ["Periferal", "Komponen PC", "Penyimpanan", "Jaringan", "Peralatan", "Aksesoris"]
DAFTAR_SATUAN = ["Unit", "Pcs", "Set", "Box", "Roll", "Meter"]

# Batas angka agar tidak melebihi kapasitas kolom integer database
BATAS_ANGKA = 1_000_000_000

# Vercel otomatis mengisi variabel VERCEL
DI_VERCEL = bool(os.environ.get("VERCEL"))

if DI_VERCEL and not os.environ.get("SECRET_KEY"):
    raise RuntimeError("SECRET_KEY belum diatur di Environment Variables Vercel.")


def ambil_database_url():
    url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")

    if not url:
        if DI_VERCEL:
            raise RuntimeError("DATABASE_URL belum diatur di Environment Variables Vercel.")
        url = "sqlite:///inventaris.db"  # database lokal untuk development

    # SQLAlchemy membutuhkan awalan postgresql://
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)

    return url


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "kunci-lokal-ganti-di-production")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", SECRET_KEY)
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1)

    SQLALCHEMY_DATABASE_URI = ambil_database_url()
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}  # cek koneksi sebelum dipakai

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = DI_VERCEL  # cookie hanya lewat HTTPS saat online

    WTF_CSRF_TIME_LIMIT = None  # token CSRF berlaku selama sesi login

    BATAS_STOK_MINIMUM = 20
