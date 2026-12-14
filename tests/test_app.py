"""Tes otomatis. Jalankan dari folder proyek:  python -m unittest -v

Memakai database SQLite sementara, jadi data asli tidak tersentuh.
"""
import os
import tempfile
import unittest
from datetime import timedelta

# Wajib di-set SEBELUM mengimpor app (nilai ini lebih kuat daripada file .env)
_DB = os.path.join(tempfile.mkdtemp(), "uji.db")
os.environ["DATABASE_URL"] = "sqlite:///" + _DB.replace("\\", "/")
os.environ["SECRET_KEY"] = "kunci-uji"

from app import app  # noqa: E402
from models import Barang, Pelanggan, Pemasok, Transaksi, User, db, waktu_sekarang  # noqa: E402

app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)


def hari_ini():
    return waktu_sekarang().date()


class DasarTes(unittest.TestCase):
    def setUp(self):
        assert "uji.db" in app.config["SQLALCHEMY_DATABASE_URI"]  # pengaman
        self.client = app.test_client()

        with app.app_context():
            db.drop_all()
            db.create_all()

            for nama, email, password, role in [
                ("Admin Uji", "admin@uji.com", "admin123", "admin"),
                ("Staf Uji", "staf@uji.com", "staf123", "staf"),
            ]:
                user = User(nama=nama, email=email, role=role)
                user.set_password(password)
                db.session.add(user)

            db.session.add_all([
                Barang(kode="BRG-001", nama="Monitor", kategori="Periferal", satuan="Unit",
                       lokasi="Rak A1", stok=50, harga_beli=100, harga_jual=150),
                Barang(kode="BRG-002", nama="Kabel UTP", kategori="Jaringan", satuan="Roll",
                       lokasi="Rak D1", stok=10, harga_beli=10, harga_jual=15),
                Pemasok(nama="Toko Maju", telepon="031", alamat="Surabaya", harga=100),
                Pelanggan(nama="Toko Abadi", telepon="031", alamat="Surabaya", harga=150),
            ])
            db.session.commit()

    def login(self, email="admin@uji.com", password="admin123"):
        return self.client.post("/login", data={"email": email, "password": password})

    def login_staf(self):
        return self.login("staf@uji.com", "staf123")

    def stok(self, kode):
        with app.app_context():
            return db.session.scalar(db.select(Barang).filter_by(kode=kode)).stok

    def jumlah(self, model):
        with app.app_context():
            return db.session.scalar(db.select(db.func.count(model.id)))

    def data_transaksi(self, jenis, barang_id=1, mitra_id=1, jumlah=5, tanggal=None, harga=100):
        return {
            "barang_id": barang_id, "mitra_id": mitra_id, "jumlah": jumlah,
            "harga_satuan": harga, "tanggal": (tanggal or hari_ini()).strftime("%Y-%m-%d"),
            "keterangan": "uji",
        }


class TesAutentikasi(DasarTes):
    def test_halaman_butuh_login(self):
        for url in ["/", "/barang", "/pemasok", "/pelanggan", "/barang-masuk", "/barang-keluar", "/riwayat"]:
            respon = self.client.get(url)
            self.assertEqual(respon.status_code, 302, url)
            self.assertIn("/login", respon.headers["Location"])

    def test_login_benar_dan_salah(self):
        self.assertEqual(self.login().status_code, 302)
        self.assertEqual(self.client.get("/").status_code, 200)

        klien = app.test_client()
        respon = klien.post("/login", data={"email": "admin@uji.com", "password": "salah"})
        self.assertIn("Email atau password salah", respon.get_data(as_text=True))

    def test_logout(self):
        self.login()
        self.client.get("/logout")
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_register_menjadi_staf(self):
        respon = self.client.post("/register", data={
            "nama": "Budi", "email": "budi@uji.com", "password": "rahasia1", "konfirmasi": "rahasia1"})
        self.assertEqual(respon.status_code, 302)

        with app.app_context():
            user = db.session.scalar(db.select(User).filter_by(email="budi@uji.com"))
            self.assertEqual(user.role, "staf")
            self.assertNotEqual(user.password_hash, "rahasia1")  # tersimpan sebagai hash

    def test_register_ditolak(self):
        data = {"nama": "Budi", "email": "admin@uji.com", "password": "rahasia1", "konfirmasi": "rahasia1"}
        self.assertIn("sudah terdaftar", self.client.post("/register", data=data).get_data(as_text=True))

        data = {"nama": "Budi", "email": "baru@uji.com", "password": "abc", "konfirmasi": "abc"}
        self.assertIn("minimal 6", self.client.post("/register", data=data).get_data(as_text=True))

        data = {"nama": "Budi", "email": "baru@uji.com", "password": "rahasia1", "konfirmasi": "beda"}
        self.assertIn("tidak sama", self.client.post("/register", data=data).get_data(as_text=True))


class TesOtorisasi(DasarTes):
    def test_staf_tidak_bisa_hapus(self):
        self.login_staf()
        self.assertEqual(self.client.post("/barang/2/hapus").status_code, 403)
        self.assertEqual(self.client.post("/pemasok/1/hapus").status_code, 403)
        self.assertEqual(self.client.post("/pelanggan/1/hapus").status_code, 403)
        self.assertEqual(self.client.get("/riwayat/csv").status_code, 403)
        self.assertEqual(self.jumlah(Barang), 2)

    def test_tombol_hapus_hanya_untuk_admin(self):
        self.login_staf()
        self.assertNotIn("fa-trash", self.client.get("/barang").get_data(as_text=True))

        admin = app.test_client()
        admin.post("/login", data={"email": "admin@uji.com", "password": "admin123"})
        self.assertIn("fa-trash", admin.get("/barang").get_data(as_text=True))

    def test_admin_bisa_hapus(self):
        self.login()
        self.client.post("/barang/2/hapus")
        self.client.post("/pemasok/1/hapus")
        self.client.post("/pelanggan/1/hapus")
        self.assertEqual(self.jumlah(Barang), 1)
        self.assertEqual(self.jumlah(Pemasok), 0)
        self.assertEqual(self.jumlah(Pelanggan), 0)

    def test_hapus_ditolak_jika_punya_transaksi(self):
        self.login()
        self.client.post("/barang-masuk", data=self.data_transaksi("masuk"))
        self.client.post("/barang/1/hapus")
        self.client.post("/pemasok/1/hapus")
        self.assertEqual(self.jumlah(Barang), 2)
        self.assertEqual(self.jumlah(Pemasok), 1)

    def test_halaman_tidak_ada(self):
        self.login()
        self.assertEqual(self.client.get("/halaman-ngawur").status_code, 404)
        self.assertEqual(self.client.get("/barang/999/edit").status_code, 404)


class TesMasterData(DasarTes):
    def test_tambah_barang(self):
        self.login()
        data = {"kode": "brg-010", "nama": "Mouse", "kategori": "Periferal", "stok": "30",
                "satuan": "Pcs", "lokasi": "Rak A1", "harga_beli": "50", "harga_jual": "80"}
        self.assertEqual(self.client.post("/barang/tambah", data=data).status_code, 302)

        with app.app_context():
            barang = db.session.scalar(db.select(Barang).filter_by(kode="BRG-010"))  # otomatis huruf besar
            self.assertEqual(barang.stok, 30)
            self.assertEqual(barang.harga_jual, 80)

        # kode kembar ditolak
        respon = self.client.post("/barang/tambah", data=data)
        self.assertIn("sudah digunakan", respon.get_data(as_text=True))
        self.assertEqual(self.jumlah(Barang), 3)

    def test_tambah_barang_tidak_valid(self):
        self.login()
        data = {"kode": "BRG-011", "nama": "X", "kategori": "Periferal", "stok": "-5",
                "satuan": "Pcs", "lokasi": "A", "harga_beli": "1", "harga_jual": "1"}
        self.client.post("/barang/tambah", data=data)
        self.assertEqual(self.jumlah(Barang), 2)

    def test_edit_barang_kode_tidak_berubah(self):
        self.login()
        data = {"kode": "BRG-999", "nama": "Monitor Baru", "kategori": "Periferal", "stok": "7",
                "satuan": "Unit", "lokasi": "Rak Z9", "harga_beli": "1", "harga_jual": "2"}
        self.client.post("/barang/1/edit", data=data)

        with app.app_context():
            barang = db.session.get(Barang, 1)
            self.assertEqual(barang.kode, "BRG-001")
            self.assertEqual(barang.nama, "Monitor Baru")
            self.assertEqual(barang.stok, 7)

    def test_crud_pemasok_dan_pelanggan(self):
        self.login()
        for jalur, model in [("pemasok", Pemasok), ("pelanggan", Pelanggan)]:
            data = {"nama": "Baru", "telepon": "08123", "alamat": "Jl Uji", "harga": "250"}
            self.client.post(f"/{jalur}/tambah", data=data)
            self.assertEqual(self.jumlah(model), 2)

            data["nama"] = "Berubah"
            self.client.post(f"/{jalur}/2/edit", data=data)
            with app.app_context():
                self.assertEqual(db.session.get(model, 2).nama, "Berubah")

            self.client.post(f"/{jalur}/2/hapus")
            self.assertEqual(self.jumlah(model), 1)

    def test_staf_boleh_tambah_dan_edit(self):
        self.login_staf()
        data = {"nama": "Vendor Staf", "telepon": "", "alamat": "", "harga": "0"}
        self.client.post("/pemasok/tambah", data=data)
        self.assertEqual(self.jumlah(Pemasok), 2)


class TesTransaksi(DasarTes):
    def test_barang_masuk_menambah_stok(self):
        self.login()
        self.client.post("/barang-masuk", data=self.data_transaksi("masuk", jumlah=5))
        self.assertEqual(self.stok("BRG-001"), 55)

        with app.app_context():
            transaksi = db.session.scalar(db.select(Transaksi))
            self.assertEqual(transaksi.jenis, "masuk")
            self.assertEqual(transaksi.pemasok_id, 1)
            self.assertEqual(transaksi.total, 500)
            self.assertEqual(transaksi.user.email, "admin@uji.com")

    def test_barang_keluar_mengurangi_stok(self):
        self.login()
        self.client.post("/barang-keluar", data=self.data_transaksi("keluar", jumlah=8, harga=150))
        self.assertEqual(self.stok("BRG-001"), 42)

    def test_stok_tidak_cukup_ditolak(self):
        self.login()
        respon = self.client.post("/barang-keluar", data=self.data_transaksi("keluar", jumlah=999))
        self.assertIn("tidak mencukupi", respon.get_data(as_text=True))
        self.assertEqual(self.stok("BRG-001"), 50)
        self.assertEqual(self.jumlah(Transaksi), 0)

    def test_tanggal_masa_depan_ditolak(self):
        self.login()
        besok = hari_ini() + timedelta(days=1)
        self.client.post("/barang-masuk", data=self.data_transaksi("masuk", tanggal=besok))
        self.assertEqual(self.jumlah(Transaksi), 0)
        self.assertEqual(self.stok("BRG-001"), 50)

    def test_tanggal_mundur_diterima(self):
        self.login()
        kemarin = hari_ini() - timedelta(days=30)
        self.client.post("/barang-masuk", data=self.data_transaksi("masuk", tanggal=kemarin))
        with app.app_context():
            self.assertEqual(db.session.scalar(db.select(Transaksi)).tanggal.date(), kemarin)

    def test_input_tidak_valid_ditolak(self):
        self.login()
        for ubah in [{"jumlah": 0}, {"jumlah": -3}, {"barang_id": 0}, {"mitra_id": 0}, {"harga": -1}]:
            data = self.data_transaksi("masuk")
            data.update({"harga_satuan": ubah.pop("harga")} if "harga" in ubah else ubah)
            self.client.post("/barang-masuk", data=data)
        self.assertEqual(self.jumlah(Transaksi), 0)
        self.assertEqual(self.stok("BRG-001"), 50)

    def test_staf_boleh_catat_transaksi(self):
        self.login_staf()
        self.client.post("/barang-masuk", data=self.data_transaksi("masuk"))
        self.assertEqual(self.jumlah(Transaksi), 1)


class TesTampilan(DasarTes):
    def test_dashboard_stok_menipis_merah(self):
        self.login()
        halaman = self.client.get("/").get_data(as_text=True)
        self.assertIn("Barang Masuk Terbaru", halaman)
        self.assertIn("Barang Keluar Terbaru", halaman)
        self.assertIn("Stok Barang", halaman)
        self.assertEqual(halaman.count('badge-danger">Menipis'), 1)  # hanya Kabel UTP (stok 10)
        self.assertNotIn("canvas", halaman)  # tidak ada grafik

    def test_data_barang_stok_merah(self):
        self.login()
        self.assertEqual(self.client.get("/barang").get_data(as_text=True).count('badge-danger">Menipis'), 1)

    def test_riwayat_filter_dan_csv(self):
        self.login()
        self.client.post("/barang-masuk", data=self.data_transaksi("masuk", jumlah=3))
        self.client.post("/barang-keluar", data=self.data_transaksi("keluar", jumlah=2, harga=150))

        label_masuk = 'badge-success">Masuk</span>'
        label_keluar = 'badge-danger">Keluar</span>'

        semua = self.client.get("/riwayat").get_data(as_text=True)
        self.assertIn(label_masuk, semua)
        self.assertIn(label_keluar, semua)

        hanya_masuk = self.client.get("/riwayat?jenis=masuk").get_data(as_text=True)
        self.assertIn(label_masuk, hanya_masuk)
        self.assertNotIn(label_keluar, hanya_masuk)

        kosong = self.client.get("/riwayat?dari=2000-01-01&sampai=2000-01-02").get_data(as_text=True)
        self.assertNotIn(label_masuk, kosong)
        self.assertNotIn(label_keluar, kosong)

        respon = self.client.get("/riwayat/csv")
        self.assertEqual(respon.status_code, 200)
        self.assertIn("text/csv", respon.headers["Content-Type"])
        self.assertIn("Monitor", respon.get_data(as_text=True))

    def test_menu_pengguna_dan_tanpa_lonceng(self):
        self.login_staf()
        halaman = self.client.get("/").get_data(as_text=True)
        self.assertIn("Staf Uji", halaman)
        self.assertIn("/logout", halaman)
        self.assertNotIn("alertsDropdown", halaman)
        self.assertNotIn("messagesDropdown", halaman)
        self.assertNotIn("Kelola Pengguna", halaman)


class TesApi(DasarTes):
    def token(self, email="admin@uji.com", password="admin123"):
        respon = self.client.post("/api/login", json={"email": email, "password": password})
        return {"Authorization": "Bearer " + respon.get_json()["access_token"]}

    def test_login_api(self):
        respon = self.client.post("/api/login", json={"email": "admin@uji.com", "password": "admin123"})
        self.assertEqual(respon.status_code, 200)
        self.assertEqual(respon.get_json()["role"], "admin")

        respon = self.client.post("/api/login", json={"email": "admin@uji.com", "password": "salah"})
        self.assertEqual(respon.status_code, 401)
        self.assertEqual(respon.get_json()["status"], 401)

    def test_tanpa_token_ditolak(self):
        for url in ["/api/barang", "/api/pemasok", "/api/pelanggan", "/api/transaksi"]:
            respon = self.client.get(url)
            self.assertEqual(respon.status_code, 401, url)
            self.assertIn("error", respon.get_json())

        respon = self.client.get("/api/barang", headers={"Authorization": "Bearer ngawur"})
        self.assertEqual(respon.status_code, 401)

    def test_crud_barang(self):
        header = self.token()
        self.assertEqual(len(self.client.get("/api/barang", headers=header).get_json()), 2)

        data = {"kode": "api-01", "nama": "Mouse", "kategori": "Periferal", "satuan": "Pcs",
                "lokasi": "A", "stok": 5, "harga_beli": 10, "harga_jual": 20}
        respon = self.client.post("/api/barang", json=data, headers=header)
        self.assertEqual(respon.status_code, 201)
        self.assertEqual(respon.get_json()["kode"], "API-01")
        id_baru = respon.get_json()["id"]

        self.assertEqual(self.client.post("/api/barang", json=data, headers=header).status_code, 409)
        self.assertEqual(self.client.post("/api/barang", json={"kode": "X"}, headers=header).status_code, 400)

        data["nama"] = "Mouse Pro"
        data["stok"] = 0
        respon = self.client.put(f"/api/barang/{id_baru}", json=data, headers=header)
        self.assertEqual(respon.status_code, 200)
        self.assertEqual(respon.get_json()["stok"], 0)

        self.assertEqual(self.client.get(f"/api/barang/{id_baru}", headers=header).status_code, 200)
        self.assertEqual(self.client.get("/api/barang/999", headers=header).status_code, 404)
        self.assertEqual(self.client.delete(f"/api/barang/{id_baru}", headers=header).status_code, 204)
        self.assertEqual(self.client.get(f"/api/barang/{id_baru}", headers=header).status_code, 404)

    def test_staf_tidak_bisa_hapus_lewat_api(self):
        header = self.token("staf@uji.com", "staf123")
        self.assertEqual(self.client.get("/api/barang", headers=header).status_code, 200)
        respon = self.client.delete("/api/barang/2", headers=header)
        self.assertEqual(respon.status_code, 403)
        self.assertEqual(self.jumlah(Barang), 2)

    def test_pemasok_dan_pelanggan_api(self):
        header = self.token()
        for jalur in ("pemasok", "pelanggan"):
            respon = self.client.post(f"/api/{jalur}", json={"nama": "Baru", "harga": 99}, headers=header)
            self.assertEqual(respon.status_code, 201)
            id_baru = respon.get_json()["id"]
            respon = self.client.put(f"/api/{jalur}/{id_baru}", json={"nama": "Ubah", "harga": 1}, headers=header)
            self.assertEqual(respon.get_json()["nama"], "Ubah")
            self.assertEqual(self.client.delete(f"/api/{jalur}/{id_baru}", headers=header).status_code, 204)
            self.assertEqual(self.client.post(f"/api/{jalur}", json={"harga": 1}, headers=header).status_code, 400)

    def test_transaksi_api(self):
        header = self.token()
        data = {"jenis": "masuk", "barang_id": 1, "mitra_id": 1, "jumlah": 4, "harga_satuan": 100}
        respon = self.client.post("/api/transaksi", json=data, headers=header)
        self.assertEqual(respon.status_code, 201)
        self.assertEqual(self.stok("BRG-001"), 54)

        data = {"jenis": "keluar", "barang_id": 1, "mitra_id": 1, "jumlah": 999, "harga_satuan": 100}
        self.assertEqual(self.client.post("/api/transaksi", json=data, headers=header).status_code, 400)
        self.assertEqual(self.client.post("/api/transaksi", json={"jenis": "lain"}, headers=header).status_code, 400)

        respon = self.client.get("/api/transaksi?jenis=masuk", headers=header)
        self.assertEqual(len(respon.get_json()), 1)
        self.assertEqual(self.client.get("/api/transaksi?jenis=x", headers=header).status_code, 400)

    def test_error_api_berformat_json(self):
        respon = self.client.get("/api/tidak-ada")
        self.assertEqual(respon.status_code, 404)
        self.assertEqual(respon.get_json()["error"], "not_found")


if __name__ == "__main__":
    unittest.main()
