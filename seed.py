"""Isi data awal: akun admin dan staf, contoh barang hardware komputer, pemasok, dan pelanggan.

Jalankan SETELAH migrasi:  python seed.py
Aman dijalankan berulang kali (data yang sudah ada tidak diduplikasi).
"""
import os
import sys

from sqlalchemy.exc import SQLAlchemyError

from app import app
from models import Barang, Pelanggan, Pemasok, User, db

BARANG_AWAL = [
    # kode, nama, kategori, satuan, lokasi, stok, harga_beli, harga_jual
    ("BRG-001", "Monitor LED 24 Inch Full HD", "Periferal", "Unit", "Rak A1", 35, 1250000, 1550000),
    ("BRG-002", "Keyboard USB Standar", "Periferal", "Unit", "Rak A1", 80, 85000, 115000),
    ("BRG-003", "Mouse Wireless 2.4GHz", "Periferal", "Unit", "Rak A2", 120, 55000, 79000),
    ("BRG-004", "Flashdisk 32GB USB 3.0", "Penyimpanan", "Pcs", "Rak B1", 150, 45000, 65000),
    ("BRG-005", "SSD SATA 256GB", "Penyimpanan", "Unit", "Rak B1", 40, 320000, 395000),
    ("BRG-006", "Hard Disk Eksternal 1TB", "Penyimpanan", "Unit", "Rak B2", 18, 780000, 920000),
    ("BRG-007", "RAM DDR4 8GB", "Komponen PC", "Unit", "Rak C1", 55, 340000, 420000),
    ("BRG-008", "Power Supply 450W", "Komponen PC", "Unit", "Rak C2", 25, 285000, 360000),
    ("BRG-009", "Kabel UTP Cat6 (305 Meter)", "Jaringan", "Roll", "Rak D1", 22, 1050000, 1300000),
    ("BRG-010", "Konektor RJ45 Cat6 (isi 100)", "Jaringan", "Box", "Rak D2", 45, 85000, 115000),
    ("BRG-011", "Switch Hub 8 Port Gigabit", "Jaringan", "Unit", "Rak D3", 14, 180000, 235000),
    ("BRG-012", "Tang Crimping RJ45", "Peralatan", "Pcs", "Rak E1", 30, 70000, 95000),
    ("BRG-013", "LAN Tester Kabel", "Peralatan", "Pcs", "Rak E1", 12, 45000, 65000),
    ("BRG-014", "Kabel HDMI 1,5 Meter", "Aksesoris", "Pcs", "Rak F1", 90, 22000, 35000),
    ("BRG-015", "Mousepad Standar", "Aksesoris", "Pcs", "Rak F1", 70, 12000, 20000),
]

PEMASOK_AWAL = [
    ("PT Mitra Komputer Nusantara", "031-5551001", "Jl. Kenjeran No. 10, Surabaya", 1250000),
    ("CV Jaringan Prima", "031-5551002", "Jl. Darmo No. 25, Surabaya", 1050000),
    ("Toko Storage Center", "031-5551003", "Jl. Embong Malang No. 7, Surabaya", 320000),
]

PELANGGAN_AWAL = [
    ("Warnet Net-Zone", "031-5552001", "Jl. Pemuda No. 5, Surabaya", 79000),
    ("CV Solusi IT Mandiri", "031-5552002", "Jl. Tunjungan No. 8, Surabaya", 1550000),
    ("SMK Teknologi Nusantara", "031-5552003", "Jl. Ahmad Yani No. 40, Surabaya", 1300000),
]


def buat_user(nama, email, password, role):
    user = db.session.scalar(db.select(User).filter_by(email=email))

    if user is None:
        user = User(nama=nama, email=email, role=role)
        user.set_password(password)
        db.session.add(user)
    else:
        user.nama = nama  # samakan nama akun awal dengan data seed


with app.app_context():
    try:
        db.session.scalar(db.select(db.func.count(User.id)))
    except SQLAlchemyError:
        print("Tabel belum ada. Jalankan dulu: flask db upgrade")
        sys.exit(1)

    buat_user("Admin Gudang", "admin@gudang.com", os.environ.get("ADMIN_PASSWORD", "admin123"), "admin")
    buat_user("Staf Gudang", "staf@gudang.com", os.environ.get("STAF_PASSWORD", "staf123"), "staf")

    for kode, nama, kategori, satuan, lokasi, stok, beli, jual in BARANG_AWAL:
        if not db.session.scalar(db.select(Barang).filter_by(kode=kode)):
            db.session.add(Barang(kode=kode, nama=nama, kategori=kategori, satuan=satuan,
                                  lokasi=lokasi, stok=stok, harga_beli=beli, harga_jual=jual))

    for nama, telepon, alamat, harga in PEMASOK_AWAL:
        if not db.session.scalar(db.select(Pemasok).filter_by(nama=nama)):
            db.session.add(Pemasok(nama=nama, telepon=telepon, alamat=alamat, harga=harga))

    for nama, telepon, alamat, harga in PELANGGAN_AWAL:
        if not db.session.scalar(db.select(Pelanggan).filter_by(nama=nama)):
            db.session.add(Pelanggan(nama=nama, telepon=telepon, alamat=alamat, harga=harga))

    db.session.commit()
    print("Seed selesai. Akun: admin@gudang.com / staf@gudang.com")
