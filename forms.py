from flask_wtf import FlaskForm
from wtforms import DateField, IntegerField, PasswordField, SelectField, StringField, TextAreaField
from wtforms.validators import (
    DataRequired, Email, EqualTo, InputRequired, Length, NumberRange, Optional, ValidationError
)

from config import BATAS_ANGKA, DAFTAR_KATEGORI, DAFTAR_SATUAN
from models import Barang, User, db, waktu_sekarang

PESAN_ANGKA = "Isi angka 0 sampai 1.000.000.000."


def bersihkan(nilai):
    # Hapus spasi di awal dan akhir isian
    return nilai.strip() if isinstance(nilai, str) else nilai


def kode_besar(nilai):
    return nilai.strip().upper() if isinstance(nilai, str) else nilai


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email()], filters=[bersihkan])
    password = PasswordField("Password", validators=[DataRequired()])


class RegisterForm(FlaskForm):
    nama = StringField("Nama Lengkap", validators=[DataRequired(), Length(max=100)], filters=[bersihkan])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=120)], filters=[bersihkan])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=6, message="Password minimal 6 karakter.")])
    konfirmasi = PasswordField(
        "Ulangi Password",
        validators=[DataRequired(), EqualTo("password", message="Konfirmasi password tidak sama.")]
    )

    def validate_email(self, field):
        email = field.data.lower()

        if db.session.scalar(db.select(User).filter_by(email=email)):
            raise ValidationError("Email sudah terdaftar.")


class BarangForm(FlaskForm):
    kode = StringField("Kode Barang", validators=[DataRequired(), Length(max=20)], filters=[kode_besar])
    nama = StringField("Nama Barang", validators=[DataRequired(), Length(max=100)], filters=[bersihkan])
    kategori = SelectField("Kategori", choices=[(k, k) for k in DAFTAR_KATEGORI])
    satuan = SelectField("Satuan", choices=[(s, s) for s in DAFTAR_SATUAN])
    lokasi = StringField("Lokasi Gudang", validators=[DataRequired(), Length(max=100)], filters=[bersihkan])
    stok = IntegerField(
        "Jumlah Stok",
        validators=[InputRequired(), NumberRange(min=0, max=BATAS_ANGKA, message=PESAN_ANGKA)]
    )
    harga_beli = IntegerField(
        "Harga Beli (Rp)",
        validators=[InputRequired(), NumberRange(min=0, max=BATAS_ANGKA, message=PESAN_ANGKA)]
    )
    harga_jual = IntegerField(
        "Harga Jual (Rp)",
        validators=[InputRequired(), NumberRange(min=0, max=BATAS_ANGKA, message=PESAN_ANGKA)]
    )

    def __init__(self, *args, id_barang=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.id_barang = id_barang  # diisi saat edit, agar kode sendiri tidak dianggap duplikat

    def validate_kode(self, field):
        barang = db.session.scalar(db.select(Barang).filter_by(kode=field.data))

        if barang and barang.id != self.id_barang:
            raise ValidationError("Kode barang sudah digunakan.")


class PemasokForm(FlaskForm):
    nama = StringField("Nama Pemasok (Toko/Vendor)", validators=[DataRequired(), Length(max=100)], filters=[bersihkan])
    telepon = StringField("Telepon", validators=[Optional(), Length(max=30)], filters=[bersihkan])
    alamat = TextAreaField("Alamat", validators=[Optional(), Length(max=200)], filters=[bersihkan])
    harga = IntegerField(
        "Harga (Rp)",
        validators=[InputRequired(), NumberRange(min=0, max=BATAS_ANGKA, message=PESAN_ANGKA)]
    )


class PelangganForm(FlaskForm):
    nama = StringField("Nama Pelanggan (Toko/Reseller)", validators=[DataRequired(), Length(max=100)], filters=[bersihkan])
    telepon = StringField("Telepon", validators=[Optional(), Length(max=30)], filters=[bersihkan])
    alamat = TextAreaField("Alamat", validators=[Optional(), Length(max=200)], filters=[bersihkan])
    harga = IntegerField(
        "Harga (Rp)",
        validators=[InputRequired(), NumberRange(min=0, max=BATAS_ANGKA, message=PESAN_ANGKA)]
    )


def tanggal_hari_ini():
    return waktu_sekarang().date()


class TransaksiForm(FlaskForm):
    # Pilihan barang dan mitra diisi di route (dari database)
    barang_id = SelectField("Pilih Barang", coerce=int, validators=[NumberRange(min=1, message="Pilih barang.")])
    mitra_id = SelectField("Mitra", coerce=int, validators=[NumberRange(min=1, message="Pilih salah satu.")])
    jumlah = IntegerField(
        "Jumlah",
        validators=[InputRequired(), NumberRange(min=1, max=BATAS_ANGKA, message="Isi angka 1 sampai 1.000.000.000.")]
    )
    harga_satuan = IntegerField(
        "Harga Satuan (Rp)",
        validators=[InputRequired(), NumberRange(min=0, max=BATAS_ANGKA, message=PESAN_ANGKA)]
    )
    tanggal = DateField("Tanggal Transaksi", default=tanggal_hari_ini, validators=[DataRequired()])
    keterangan = StringField("Keterangan", validators=[Optional(), Length(max=200)], filters=[bersihkan])

    def validate_tanggal(self, field):
        if field.data > tanggal_hari_ini():
            raise ValidationError("Tanggal tidak boleh melebihi hari ini.")


class BarangMasukForm(TransaksiForm):
    mitra_id = SelectField("Pemasok", coerce=int, validators=[NumberRange(min=1, message="Pilih pemasok.")])


class BarangKeluarForm(TransaksiForm):
    mitra_id = SelectField("Pelanggan", coerce=int, validators=[NumberRange(min=1, message="Pilih pelanggan.")])
