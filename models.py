from datetime import datetime, timedelta, timezone

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


def waktu_sekarang():
    # Waktu WIB (UTC+7), karena server Vercel memakai UTC
    return datetime.now(timezone(timedelta(hours=7))).replace(tzinfo=None, microsecond=0)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    nama = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), nullable=False, default="staf")  # admin / staf

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Barang(db.Model):
    __tablename__ = "barang"

    id = db.Column(db.Integer, primary_key=True)
    kode = db.Column(db.String(20), unique=True, nullable=False)
    nama = db.Column(db.String(100), nullable=False)
    kategori = db.Column(db.String(30), nullable=False)
    satuan = db.Column(db.String(20), nullable=False)
    lokasi = db.Column(db.String(100), nullable=False)
    stok = db.Column(db.Integer, nullable=False, default=0)
    harga_beli = db.Column(db.Integer, nullable=False, default=0)
    harga_jual = db.Column(db.Integer, nullable=False, default=0)

    def to_dict(self):
        return {
            "id": self.id,
            "kode": self.kode,
            "nama": self.nama,
            "kategori": self.kategori,
            "satuan": self.satuan,
            "lokasi": self.lokasi,
            "stok": self.stok,
            "harga_beli": self.harga_beli,
            "harga_jual": self.harga_jual,
        }


class Pemasok(db.Model):
    __tablename__ = "pemasok"

    id = db.Column(db.Integer, primary_key=True)
    nama = db.Column(db.String(100), nullable=False)
    telepon = db.Column(db.String(30))
    alamat = db.Column(db.String(200))
    harga = db.Column(db.Integer, nullable=False, default=0)

    def to_dict(self):
        return {
            "id": self.id,
            "nama": self.nama,
            "telepon": self.telepon,
            "alamat": self.alamat,
            "harga": self.harga,
        }


class Pelanggan(db.Model):
    __tablename__ = "pelanggan"

    id = db.Column(db.Integer, primary_key=True)
    nama = db.Column(db.String(100), nullable=False)
    telepon = db.Column(db.String(30))
    alamat = db.Column(db.String(200))
    harga = db.Column(db.Integer, nullable=False, default=0)

    def to_dict(self):
        return {
            "id": self.id,
            "nama": self.nama,
            "telepon": self.telepon,
            "alamat": self.alamat,
            "harga": self.harga,
        }


class Transaksi(db.Model):
    __tablename__ = "transaksi"

    id = db.Column(db.Integer, primary_key=True)
    jenis = db.Column(db.String(10), nullable=False)  # masuk / keluar
    barang_id = db.Column(db.Integer, db.ForeignKey("barang.id"), nullable=False)
    pemasok_id = db.Column(db.Integer, db.ForeignKey("pemasok.id"))  # untuk barang masuk
    pelanggan_id = db.Column(db.Integer, db.ForeignKey("pelanggan.id"))  # untuk barang keluar
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    jumlah = db.Column(db.Integer, nullable=False)
    harga_satuan = db.Column(db.Integer, nullable=False, default=0)
    keterangan = db.Column(db.String(200))
    tanggal = db.Column(db.DateTime, nullable=False, default=waktu_sekarang)

    # Relasi 1:N, satu barang/pemasok/pelanggan/user punya banyak transaksi
    barang = db.relationship("Barang", backref="daftar_transaksi")
    pemasok = db.relationship("Pemasok", backref="daftar_transaksi")
    pelanggan = db.relationship("Pelanggan", backref="daftar_transaksi")
    user = db.relationship("User", backref="daftar_transaksi")

    @property
    def mitra(self):
        # Pemasok untuk barang masuk, pelanggan untuk barang keluar
        return self.pemasok if self.jenis == "masuk" else self.pelanggan

    @property
    def total(self):
        return self.jumlah * self.harga_satuan

    def to_dict(self):
        return {
            "id": self.id,
            "jenis": self.jenis,
            "barang_id": self.barang_id,
            "barang": self.barang.nama if self.barang else None,
            "mitra": self.mitra.nama if self.mitra else None,
            "jumlah": self.jumlah,
            "harga_satuan": self.harga_satuan,
            "total": self.total,
            "keterangan": self.keterangan,
            "tanggal": self.tanggal.strftime("%Y-%m-%d %H:%M:%S"),
            "petugas": self.user.nama if self.user else None,
        }
