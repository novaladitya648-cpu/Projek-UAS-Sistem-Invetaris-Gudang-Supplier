from datetime import datetime

from flask import Blueprint, jsonify, request
from flask_jwt_extended import JWTManager, create_access_token, get_jwt, get_jwt_identity, jwt_required

from config import BATAS_ANGKA, DAFTAR_KATEGORI, DAFTAR_SATUAN
from models import Barang, Pelanggan, Pemasok, User, db
from services import ambil_riwayat, catat_transaksi

api_bp = Blueprint("api", __name__, url_prefix="/api")
jwt = JWTManager()


def galat(status, kode, pesan):
    # Format error JSON yang seragam
    return jsonify({"error": kode, "message": pesan, "status": status}), status


@jwt.unauthorized_loader
def token_tidak_ada(pesan):
    return galat(401, "unauthorized", "Token tidak ditemukan. Login dulu di /api/login.")


@jwt.invalid_token_loader
def token_tidak_valid(pesan):
    return galat(401, "invalid_token", "Token tidak valid.")


@jwt.expired_token_loader
def token_kedaluwarsa(header, data):
    return galat(401, "token_expired", "Token sudah kedaluwarsa, silakan login ulang.")


def ambil_json():
    return request.get_json(silent=True) or {}


def hanya_admin():
    return get_jwt().get("role") == "admin"


def ke_int(nilai):
    # Terima angka bulat atau teks angka, tolak True/False dan desimal
    if isinstance(nilai, bool) or nilai is None:
        raise ValueError
    if isinstance(nilai, float) and not nilai.is_integer():
        raise ValueError
    return int(nilai)


def isi_data(objek, data, teks, angka, opsional=()):
    """Validasi data lalu isi kolom objek. Return pesan error atau None."""
    nilai = {}

    for kolom in teks:
        isian = data.get(kolom)
        isian = "" if isian is None else str(isian).strip()

        if not isian and kolom not in opsional:
            return f"Kolom '{kolom}' wajib diisi."

        nilai[kolom] = isian

    for kolom in angka:
        try:
            nilai[kolom] = ke_int(data.get(kolom))
        except (ValueError, TypeError):
            return f"Kolom '{kolom}' harus berupa bilangan bulat."

        if not 0 <= nilai[kolom] <= BATAS_ANGKA:
            return f"Kolom '{kolom}' harus antara 0 dan {BATAS_ANGKA}."

    for kolom, isi in nilai.items():
        setattr(objek, kolom, isi)

    return None


# LOGIN (menghasilkan token JWT)
@api_bp.route("/login", methods=["POST"])
def login():
    data = ambil_json()
    email = str(data.get("email") or "").strip().lower()

    user = db.session.scalar(db.select(User).filter_by(email=email))

    if user is None or not user.check_password(str(data.get("password") or "")):
        return galat(401, "invalid_credentials", "Email atau password salah.")

    token = create_access_token(identity=str(user.id), additional_claims={"role": user.role})

    return jsonify({"access_token": token, "token_type": "Bearer", "role": user.role}), 200


# BARANG
def cek_pilihan_barang(data):
    if data.get("kategori") not in DAFTAR_KATEGORI:
        return "Kategori harus salah satu dari: " + ", ".join(DAFTAR_KATEGORI) + "."
    if data.get("satuan") not in DAFTAR_SATUAN:
        return "Satuan harus salah satu dari: " + ", ".join(DAFTAR_SATUAN) + "."
    return None


@api_bp.route("/barang", methods=["GET"])
@jwt_required()
def daftar_barang():
    semua = db.session.scalars(db.select(Barang).order_by(Barang.kode)).all()
    return jsonify([barang.to_dict() for barang in semua])


@api_bp.route("/barang/<int:id>", methods=["GET"])
@jwt_required()
def detail_barang(id):
    barang = db.session.get(Barang, id)

    if barang is None:
        return galat(404, "not_found", "Barang tidak ditemukan.")

    return jsonify(barang.to_dict())


@api_bp.route("/barang", methods=["POST"])
@jwt_required()
def tambah_barang():
    data = ambil_json()

    pesan = cek_pilihan_barang(data)
    if pesan:
        return galat(400, "bad_request", pesan)

    barang = Barang()
    pesan = isi_data(barang, data, ["kode", "nama", "kategori", "satuan", "lokasi"],
                     ["stok", "harga_beli", "harga_jual"])
    if pesan:
        return galat(400, "bad_request", pesan)

    barang.kode = barang.kode.upper()

    if db.session.scalar(db.select(Barang).filter_by(kode=barang.kode)):
        return galat(409, "conflict", "Kode barang sudah digunakan.")

    db.session.add(barang)
    db.session.commit()

    return jsonify(barang.to_dict()), 201


@api_bp.route("/barang/<int:id>", methods=["PUT"])
@jwt_required()
def ubah_barang(id):
    barang = db.session.get(Barang, id)

    if barang is None:
        return galat(404, "not_found", "Barang tidak ditemukan.")

    data = ambil_json()

    pesan = cek_pilihan_barang(data)
    if pesan:
        return galat(400, "bad_request", pesan)

    # Kode barang tidak bisa diubah
    pesan = isi_data(barang, data, ["nama", "kategori", "satuan", "lokasi"],
                     ["stok", "harga_beli", "harga_jual"])
    if pesan:
        return galat(400, "bad_request", pesan)

    db.session.commit()

    return jsonify(barang.to_dict())


@api_bp.route("/barang/<int:id>", methods=["DELETE"])
@jwt_required()
def hapus_barang(id):
    if not hanya_admin():
        return galat(403, "forbidden", "Hanya admin yang boleh menghapus data.")

    barang = db.session.get(Barang, id)

    if barang is None:
        return galat(404, "not_found", "Barang tidak ditemukan.")

    if barang.daftar_transaksi:
        return galat(409, "conflict", "Barang sudah punya riwayat transaksi, tidak bisa dihapus.")

    db.session.delete(barang)
    db.session.commit()

    return "", 204


# Pemasok
@api_bp.route("/pemasok", methods=["GET"])
@jwt_required()
def daftar_pemasok():
    semua = db.session.scalars(db.select(Pemasok).order_by(Pemasok.nama)).all()
    return jsonify([item.to_dict() for item in semua])


@api_bp.route("/pemasok/<int:id>", methods=["GET"])
@jwt_required()
def detail_pemasok(id):
    item = db.session.get(Pemasok, id)

    if item is None:
        return galat(404, "not_found", "Pemasok tidak ditemukan.")

    return jsonify(item.to_dict())


@api_bp.route("/pemasok", methods=["POST"])
@jwt_required()
def tambah_pemasok():
    item = Pemasok()
    pesan = isi_data(item, ambil_json(), ["nama", "telepon", "alamat"], ["harga"],
                     opsional=("telepon", "alamat"))

    if pesan:
        return galat(400, "bad_request", pesan)

    db.session.add(item)
    db.session.commit()

    return jsonify(item.to_dict()), 201


@api_bp.route("/pemasok/<int:id>", methods=["PUT"])
@jwt_required()
def ubah_pemasok(id):
    item = db.session.get(Pemasok, id)

    if item is None:
        return galat(404, "not_found", "Pemasok tidak ditemukan.")

    pesan = isi_data(item, ambil_json(), ["nama", "telepon", "alamat"], ["harga"],
                     opsional=("telepon", "alamat"))

    if pesan:
        return galat(400, "bad_request", pesan)

    db.session.commit()

    return jsonify(item.to_dict())


@api_bp.route("/pemasok/<int:id>", methods=["DELETE"])
@jwt_required()
def hapus_pemasok(id):
    if not hanya_admin():
        return galat(403, "forbidden", "Hanya admin yang boleh menghapus data.")

    item = db.session.get(Pemasok, id)

    if item is None:
        return galat(404, "not_found", "Pemasok tidak ditemukan.")

    if item.daftar_transaksi:
        return galat(409, "conflict", "Pemasok sudah punya riwayat transaksi, tidak bisa dihapus.")

    db.session.delete(item)
    db.session.commit()

    return "", 204


# Pelanggan
@api_bp.route("/pelanggan", methods=["GET"])
@jwt_required()
def daftar_pelanggan():
    semua = db.session.scalars(db.select(Pelanggan).order_by(Pelanggan.nama)).all()
    return jsonify([item.to_dict() for item in semua])


@api_bp.route("/pelanggan/<int:id>", methods=["GET"])
@jwt_required()
def detail_pelanggan(id):
    item = db.session.get(Pelanggan, id)

    if item is None:
        return galat(404, "not_found", "Pelanggan tidak ditemukan.")

    return jsonify(item.to_dict())


@api_bp.route("/pelanggan", methods=["POST"])
@jwt_required()
def tambah_pelanggan():
    item = Pelanggan()
    pesan = isi_data(item, ambil_json(), ["nama", "telepon", "alamat"], ["harga"],
                     opsional=("telepon", "alamat"))

    if pesan:
        return galat(400, "bad_request", pesan)

    db.session.add(item)
    db.session.commit()

    return jsonify(item.to_dict()), 201


@api_bp.route("/pelanggan/<int:id>", methods=["PUT"])
@jwt_required()
def ubah_pelanggan(id):
    item = db.session.get(Pelanggan, id)

    if item is None:
        return galat(404, "not_found", "Pelanggan tidak ditemukan.")

    pesan = isi_data(item, ambil_json(), ["nama", "telepon", "alamat"], ["harga"],
                     opsional=("telepon", "alamat"))

    if pesan:
        return galat(400, "bad_request", pesan)

    db.session.commit()

    return jsonify(item.to_dict())


@api_bp.route("/pelanggan/<int:id>", methods=["DELETE"])
@jwt_required()
def hapus_pelanggan(id):
    if not hanya_admin():
        return galat(403, "forbidden", "Hanya admin yang boleh menghapus data.")

    item = db.session.get(Pelanggan, id)

    if item is None:
        return galat(404, "not_found", "Pelanggan tidak ditemukan.")

    if item.daftar_transaksi:
        return galat(409, "conflict", "Pelanggan sudah punya riwayat transaksi, tidak bisa dihapus.")

    db.session.delete(item)
    db.session.commit()

    return "", 204


# TRANSAKSI
@api_bp.route("/transaksi", methods=["GET"])
@jwt_required()
def daftar_transaksi():
    jenis = request.args.get("jenis")

    if jenis not in (None, "masuk", "keluar"):
        return galat(400, "bad_request", "Jenis harus 'masuk' atau 'keluar'.")

    return jsonify([transaksi.to_dict() for transaksi in ambil_riwayat(jenis)])


@api_bp.route("/transaksi", methods=["POST"])
@jwt_required()
def tambah_transaksi():
    data = ambil_json()
    jenis = data.get("jenis")

    if jenis not in ("masuk", "keluar"):
        return galat(400, "bad_request", "Jenis harus 'masuk' atau 'keluar'.")

    try:
        barang_id = ke_int(data.get("barang_id"))
        mitra_id = ke_int(data.get("mitra_id"))
        jumlah = ke_int(data.get("jumlah"))
        harga_satuan = ke_int(data.get("harga_satuan"))
    except (ValueError, TypeError):
        return galat(400, "bad_request", "barang_id, mitra_id, jumlah, dan harga_satuan harus bilangan bulat.")

    tanggal = None
    if data.get("tanggal"):
        try:
            tanggal = datetime.strptime(str(data["tanggal"]), "%Y-%m-%d").date()
        except ValueError:
            return galat(400, "bad_request", "Format tanggal harus YYYY-MM-DD.")

    transaksi, pesan = catat_transaksi(
        jenis, barang_id, mitra_id, jumlah, harga_satuan, tanggal,
        str(data.get("keterangan") or "").strip(), int(get_jwt_identity())
    )

    if pesan:
        return galat(400, "bad_request", pesan)

    return jsonify(transaksi.to_dict()), 201
