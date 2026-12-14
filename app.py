import csv
import io
from datetime import datetime
from functools import wraps

from flask import (
    Flask, Response, abort, flash, g, jsonify, redirect,
    render_template, request, session, url_for
)
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFError, CSRFProtect

from api import api_bp, jwt
from config import Config
from forms import (
    BarangForm, BarangKeluarForm, BarangMasukForm, LoginForm,
    PelangganForm, PemasokForm, RegisterForm
)
from models import Barang, Pelanggan, Pemasok, User, db
from services import ambil_riwayat, catat_transaksi

# Folder static ada di public/static agar bisa dilayani oleh Vercel
app = Flask(__name__, static_folder="public/static")
app.config.from_object(Config)

db.init_app(app)
migrate = Migrate(app, db)
jwt.init_app(app)
csrf = CSRFProtect(app)

app.register_blueprint(api_bp)
csrf.exempt(api_bp)  # API memakai token JWT, bukan CSRF


@app.template_filter("rupiah")
def format_rupiah(angka):
    return "Rp " + f"{angka or 0:,}".replace(",", ".")


# AUTENTIKASI DAN OTORISASI
@app.before_request
def muat_user():
    # Ambil user yang sedang login dari session
    g.user = None

    if request.endpoint == "static":
        return

    user_id = session.get("user_id")
    if user_id is not None:
        g.user = db.session.get(User, user_id)


@app.context_processor
def kirim_data_template():
    # Tersedia di semua template
    return {
        "user_login": g.get("user"),
        "batas_stok_minimum": app.config["BATAS_STOK_MINIMUM"],
    }


def login_required(fungsi):
    @wraps(fungsi)
    def pembungkus(*args, **kwargs):
        if g.user is None:
            flash("Silakan login terlebih dahulu.", "warning")
            return redirect(url_for("login"))
        return fungsi(*args, **kwargs)
    return pembungkus


def role_required(*roles):
    def dekorator(fungsi):
        @wraps(fungsi)
        def pembungkus(*args, **kwargs):
            if g.user is None:
                flash("Silakan login terlebih dahulu.", "warning")
                return redirect(url_for("login"))
            if g.user.role not in roles:
                abort(403)  # login benar tapi tidak punya hak akses
            return fungsi(*args, **kwargs)
        return pembungkus
    return dekorator


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("home"))

    form = LoginForm()

    if form.validate_on_submit():
        user = db.session.scalar(db.select(User).filter_by(email=form.email.data.lower()))

        if user is None or not user.check_password(form.password.data):
            flash("Email atau password salah.", "danger")
        else:
            session.clear()
            session["user_id"] = user.id
            return redirect(url_for("home"))

    return render_template("login.html", form=form)


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("home"))

    form = RegisterForm()

    if form.validate_on_submit():
        user = User(nama=form.nama.data, email=form.email.data.lower(), role="staf")  # akun baru = staf
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()

        flash("Akun berhasil dibuat. Silakan login.", "success")
        return redirect(url_for("login"))

    return render_template("register.html", form=form)


@app.route("/logout")
def logout():
    session.clear()
    flash("Anda sudah keluar.", "success")
    return redirect(url_for("login"))


# DASHBOARD
@app.route("/")
@login_required
def home():
    daftar_barang = db.session.scalars(db.select(Barang).order_by(Barang.kode)).all()

    return render_template(
        "index.html",
        daftar_barang=daftar_barang,
        masuk_terbaru=ambil_riwayat("masuk", batas=5),
        keluar_terbaru=ambil_riwayat("keluar", batas=5),
    )


# DATA BARANG
@app.route("/barang")
@login_required
def data_barang():
    daftar_barang = db.session.scalars(db.select(Barang).order_by(Barang.kode)).all()
    return render_template("barang.html", daftar_barang=daftar_barang)


@app.route("/barang/tambah", methods=["GET", "POST"])
@login_required
def tambah_barang():
    form = BarangForm()

    if form.validate_on_submit():
        barang = Barang()
        form.populate_obj(barang)
        db.session.add(barang)
        db.session.commit()

        flash("Barang berhasil ditambahkan.", "success")
        return redirect(url_for("data_barang"))

    return render_template("barang_form.html", form=form, judul="Tambah Barang", edit=False)


@app.route("/barang/<int:id>/edit", methods=["GET", "POST"])
@login_required
def edit_barang(id):
    barang = db.get_or_404(Barang, id)
    form = BarangForm(obj=barang, id_barang=barang.id)

    if form.validate_on_submit():
        kode_lama = barang.kode
        form.populate_obj(barang)
        barang.kode = kode_lama  # kode barang tidak bisa diubah
        db.session.commit()

        flash("Data barang berhasil diperbarui.", "success")
        return redirect(url_for("data_barang"))

    return render_template("barang_form.html", form=form, judul="Edit Barang", edit=True)


@app.route("/barang/<int:id>/hapus", methods=["POST"])
@role_required("admin")
def hapus_barang(id):
    barang = db.get_or_404(Barang, id)

    if barang.daftar_transaksi:
        flash("Barang sudah punya riwayat transaksi, tidak bisa dihapus.", "danger")
    else:
        db.session.delete(barang)
        db.session.commit()
        flash("Barang berhasil dihapus.", "success")

    return redirect(url_for("data_barang"))


# DATA PEMASOK
@app.route("/pemasok")
@login_required
def data_pemasok():
    daftar = db.session.scalars(db.select(Pemasok).order_by(Pemasok.nama)).all()
    return render_template("mitra_list.html", daftar=daftar, jenis="pemasok", judul="Data Pemasok")


@app.route("/pemasok/tambah", methods=["GET", "POST"])
@login_required
def tambah_pemasok():
    form = PemasokForm()

    if form.validate_on_submit():
        item = Pemasok()
        form.populate_obj(item)
        db.session.add(item)
        db.session.commit()

        flash("Pemasok berhasil ditambahkan.", "success")
        return redirect(url_for("data_pemasok"))

    return render_template("mitra_form.html", form=form, jenis="pemasok", judul="Tambah Pemasok")


@app.route("/pemasok/<int:id>/edit", methods=["GET", "POST"])
@login_required
def edit_pemasok(id):
    item = db.get_or_404(Pemasok, id)
    form = PemasokForm(obj=item)

    if form.validate_on_submit():
        form.populate_obj(item)
        db.session.commit()

        flash("Data pemasok berhasil diperbarui.", "success")
        return redirect(url_for("data_pemasok"))

    return render_template("mitra_form.html", form=form, jenis="pemasok", judul="Edit Pemasok")


@app.route("/pemasok/<int:id>/hapus", methods=["POST"])
@role_required("admin")
def hapus_pemasok(id):
    item = db.get_or_404(Pemasok, id)

    if item.daftar_transaksi:
        flash("Pemasok sudah punya riwayat transaksi, tidak bisa dihapus.", "danger")
    else:
        db.session.delete(item)
        db.session.commit()
        flash("Pemasok berhasil dihapus.", "success")

    return redirect(url_for("data_pemasok"))


# DATA PELANGGAN
@app.route("/pelanggan")
@login_required
def data_pelanggan():
    daftar = db.session.scalars(db.select(Pelanggan).order_by(Pelanggan.nama)).all()
    return render_template("mitra_list.html", daftar=daftar, jenis="pelanggan", judul="Data Pelanggan")


@app.route("/pelanggan/tambah", methods=["GET", "POST"])
@login_required
def tambah_pelanggan():
    form = PelangganForm()

    if form.validate_on_submit():
        item = Pelanggan()
        form.populate_obj(item)
        db.session.add(item)
        db.session.commit()

        flash("Pelanggan berhasil ditambahkan.", "success")
        return redirect(url_for("data_pelanggan"))

    return render_template("mitra_form.html", form=form, jenis="pelanggan", judul="Tambah Pelanggan")


@app.route("/pelanggan/<int:id>/edit", methods=["GET", "POST"])
@login_required
def edit_pelanggan(id):
    item = db.get_or_404(Pelanggan, id)
    form = PelangganForm(obj=item)

    if form.validate_on_submit():
        form.populate_obj(item)
        db.session.commit()

        flash("Data pelanggan berhasil diperbarui.", "success")
        return redirect(url_for("data_pelanggan"))

    return render_template("mitra_form.html", form=form, jenis="pelanggan", judul="Edit Pelanggan")


@app.route("/pelanggan/<int:id>/hapus", methods=["POST"])
@role_required("admin")
def hapus_pelanggan(id):
    item = db.get_or_404(Pelanggan, id)

    if item.daftar_transaksi:
        flash("Pelanggan sudah punya riwayat transaksi, tidak bisa dihapus.", "danger")
    else:
        db.session.delete(item)
        db.session.commit()
        flash("Pelanggan berhasil dihapus.", "success")

    return redirect(url_for("data_pelanggan"))


# TRANSAKSI (BARANG MASUK DAN KELUAR)
def proses_transaksi(jenis):
    masuk = jenis == "masuk"
    form = BarangMasukForm() if masuk else BarangKeluarForm()

    # Isi pilihan dropdown dari database
    daftar_barang = db.session.scalars(db.select(Barang).order_by(Barang.kode)).all()
    daftar_mitra = db.session.scalars(
        db.select(Pemasok if masuk else Pelanggan).order_by(Pemasok.nama if masuk else Pelanggan.nama)
    ).all()

    form.barang_id.choices = [(0, "-- Pilih Barang --")] + [
        (b.id, f"{b.kode} - {b.nama} (Stok: {b.stok} {b.satuan})") for b in daftar_barang
    ]
    form.mitra_id.choices = [(0, "-- Pilih Pemasok --" if masuk else "-- Pilih Pelanggan --")] + [
        (m.id, m.nama) for m in daftar_mitra
    ]

    if form.validate_on_submit():
        transaksi, galat = catat_transaksi(
            jenis, form.barang_id.data, form.mitra_id.data, form.jumlah.data,
            form.harga_satuan.data, form.tanggal.data, form.keterangan.data or "", g.user.id
        )

        if galat:
            flash(galat, "danger")
        else:
            flash(f"Barang {jenis} berhasil dicatat. Stok {transaksi.barang.nama} sekarang {transaksi.barang.stok} {transaksi.barang.satuan}.", "success")
            return redirect(url_for("barang_masuk" if masuk else "barang_keluar"))

    return render_template(
        "transaksi.html",
        form=form,
        jenis=jenis,
        riwayat=ambil_riwayat(jenis, batas=10),
        ada_mitra=bool(daftar_mitra),
    )


@app.route("/barang-masuk", methods=["GET", "POST"])
@login_required
def barang_masuk():
    return proses_transaksi("masuk")


@app.route("/barang-keluar", methods=["GET", "POST"])
@login_required
def barang_keluar():
    return proses_transaksi("keluar")


# LAPORAN: RIWAYAT TRANSAKSI
def baca_tanggal(teks):
    try:
        return datetime.strptime(teks, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def ambil_filter():
    jenis = request.args.get("jenis", "")
    dari = request.args.get("dari", "")
    sampai = request.args.get("sampai", "")
    return jenis, dari, sampai, ambil_riwayat(jenis, baca_tanggal(dari), baca_tanggal(sampai))


@app.route("/riwayat")
@login_required
def riwayat():
    jenis, dari, sampai, daftar = ambil_filter()

    return render_template("riwayat.html", daftar=daftar, jenis=jenis, dari=dari, sampai=sampai)


@app.route("/riwayat/csv")
@role_required("admin")
def riwayat_csv():
    daftar = ambil_filter()[3]

    isi = io.StringIO()
    penulis = csv.writer(isi)
    penulis.writerow(["Tanggal", "Jenis", "Kode", "Barang", "Mitra", "Jumlah", "Harga Satuan", "Total", "Petugas", "Keterangan"])

    for t in daftar:
        penulis.writerow([
            t.tanggal.strftime("%Y-%m-%d %H:%M"), t.jenis, t.barang.kode, t.barang.nama,
            t.mitra.nama if t.mitra else "", t.jumlah, t.harga_satuan, t.total,
            t.user.nama if t.user else "", t.keterangan or "",
        ])

    return Response(
        "\ufeff" + isi.getvalue(),  # BOM agar terbaca benar di Excel
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=riwayat-transaksi.csv"},
    )


# HALAMAN ERROR
def respon_error(status, kode, pesan):
    if request.path.startswith("/api/"):
        return jsonify({"error": kode, "message": pesan, "status": status}), status
    return render_template(f"{status}.html"), status


@app.errorhandler(403)
def error_403(error):
    return respon_error(403, "forbidden", "Anda tidak punya akses ke halaman ini.")


@app.errorhandler(404)
def error_404(error):
    return respon_error(404, "not_found", "Halaman atau data tidak ditemukan.")


@app.errorhandler(405)
def error_405(error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "method_not_allowed", "message": "Metode HTTP tidak diizinkan.", "status": 405}), 405
    return error


@app.errorhandler(500)
def error_500(error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "server_error", "message": "Terjadi kesalahan pada server.", "status": 500}), 500
    return error


@app.errorhandler(CSRFError)
def error_csrf(error):
    flash("Sesi form tidak valid atau kedaluwarsa. Silakan ulangi.", "danger")
    return redirect(request.referrer or url_for("login"))


if __name__ == "__main__":
    app.run(debug=True)
