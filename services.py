from datetime import datetime, time, timedelta

from sqlalchemy.orm import joinedload

from config import BATAS_ANGKA
from models import Barang, Pelanggan, Pemasok, Transaksi, db, waktu_sekarang


def catat_transaksi(jenis, barang_id, mitra_id, jumlah, harga_satuan,
                    tanggal=None, keterangan="", user_id=None):
    """Simpan transaksi dan ubah stok. Return (transaksi, pesan_error)."""
    masuk = jenis == "masuk"

    # Kunci baris barang agar stok tidak bentrok (diabaikan oleh SQLite)
    barang = db.session.get(Barang, barang_id, with_for_update=True)
    if barang is None:
        return None, "Barang tidak ditemukan."

    mitra = db.session.get(Pemasok if masuk else Pelanggan, mitra_id)
    if mitra is None:
        return None, "Pemasok tidak ditemukan." if masuk else "Pelanggan tidak ditemukan."

    if jumlah <= 0:
        return None, "Jumlah harus lebih dari 0."

    if harga_satuan < 0:
        return None, "Harga tidak boleh negatif."

    if jumlah > BATAS_ANGKA or harga_satuan > BATAS_ANGKA or barang.stok + jumlah > BATAS_ANGKA * 2:
        return None, "Angka terlalu besar."

    sekarang = waktu_sekarang()
    tanggal = tanggal or sekarang.date()

    if tanggal > sekarang.date():
        return None, "Tanggal tidak boleh melebihi hari ini."

    if not masuk and jumlah > barang.stok:
        return None, f"Stok {barang.nama} tidak mencukupi. Stok tersedia: {barang.stok}."

    barang.stok = barang.stok + jumlah if masuk else barang.stok - jumlah

    transaksi = Transaksi(
        jenis=jenis,
        barang_id=barang.id,
        pemasok_id=mitra.id if masuk else None,
        pelanggan_id=None if masuk else mitra.id,
        jumlah=jumlah,
        harga_satuan=harga_satuan,
        keterangan=keterangan,
        tanggal=datetime.combine(tanggal, sekarang.time()),
        user_id=user_id,
    )
    db.session.add(transaksi)
    db.session.commit()

    return transaksi, None


def ambil_riwayat(jenis=None, dari=None, sampai=None, batas=None):
    """Ambil transaksi terbaru, bisa difilter jenis dan tanggal."""
    stmt = (
        db.select(Transaksi)
        .options(
            joinedload(Transaksi.barang),
            joinedload(Transaksi.pemasok),
            joinedload(Transaksi.pelanggan),
            joinedload(Transaksi.user),
        )
        .order_by(Transaksi.tanggal.desc(), Transaksi.id.desc())
    )

    if jenis in ("masuk", "keluar"):
        stmt = stmt.where(Transaksi.jenis == jenis)

    if dari:
        stmt = stmt.where(Transaksi.tanggal >= datetime.combine(dari, time.min))

    if sampai:
        stmt = stmt.where(
            Transaksi.tanggal < datetime.combine(sampai + timedelta(days=1), time.min)
        )

    if batas:
        stmt = stmt.limit(batas)

    return db.session.scalars(stmt).unique().all()
