# Sistem Inventaris Gudang Supplier

Aplikasi web untuk mengelola inventaris satu gudang supplier hardware komputer (satu cabang): data barang, pemasok, pelanggan, transaksi barang masuk dan keluar, serta riwayat transaksi. Dibangun dengan Flask dan template SB Admin 2.

## Fitur
- Login, register, dan logout dengan session (password disimpan sebagai hash)
- 2 peran: **Admin** dan **Staf**
- Dashboard berisi 3 tabel: Barang Masuk, Barang Keluar, Stok Barang
- Master data: Data Barang, Data Pemasok, Data Pelanggan (tambah, edit, hapus, kolom harga)
- Stok di bawah 20 ditandai merah
- Transaksi: Barang Masuk (dari pemasok) dan Barang Keluar (ke pelanggan), stok berubah otomatis
- Laporan: Riwayat Transaksi dengan filter jenis dan tanggal, ekspor CSV (Admin)
- REST API dengan token JWT

## Hak akses

| Aksi | Admin | Staf |
|---|---|---|
| Lihat semua halaman | ✔ | ✔ |
| Tambah dan edit barang, pemasok, pelanggan | ✔ | ✔ |
| Catat barang masuk dan keluar | ✔ | ✔ |
| Hapus barang, pemasok, pelanggan | ✔ | ✘ |
| Ekspor CSV | ✔ | ✘ |

Akun baru dari halaman `/register` otomatis menjadi Staf. Data yang sudah punya riwayat transaksi tidak bisa dihapus.

## Akun awal (dibuat oleh `seed.py`)
| Peran | Email | Password |
|---|---|---|
| Admin | admin@gudang.com | admin123 |
| Staf | staf@gudang.com | staf123 |

## Menjalankan di komputer lokal

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
flask --app app db init
flask --app app db migrate -m "tabel awal"
flask --app app db upgrade
python seed.py
python app.py
```

Buka `http://127.0.0.1:5000`. (Mac/Linux: aktifkan venv dengan `source venv/bin/activate` dan salin env dengan `cp .env.example .env`.)

Tanpa `DATABASE_URL`, aplikasi memakai SQLite lokal (folder `instance/`). Setelah `flask db init`, folder `migrations/` ikut di-commit ke GitHub.

## Menjalankan tes
```
python -m unittest -v
```
Tes memakai database SQLite sementara, data asli tidak tersentuh.

## Struktur folder
```
app.py          Pembuatan app, route halaman, login/logout, CSV, halaman error
config.py       Konfigurasi dari environment variable
models.py       Tabel database (User, Barang, Pemasok, Pelanggan, Transaksi)
forms.py        Form Flask-WTF dan validasi
services.py     Logika transaksi (ubah stok) dan query riwayat
api.py          REST API (Blueprint /api, token JWT)
seed.py         Data awal (akun, contoh barang, pemasok, pelanggan)
templates/      base.html + halaman (semua extends base.html)
public/static/  CSS, JS, gambar, dan vendor template SB Admin 2
tests/          Tes otomatis
```

Folder static berada di `public/static` karena Vercel hanya melayani file statis dari folder `public`.

## REST API
Semua endpoint selain login memakai header `Authorization: Bearer <token>`.

1. Ambil token:
```
curl -X POST http://127.0.0.1:5000/api/login -H "Content-Type: application/json" -d "{\"email\":\"admin@gudang.com\",\"password\":\"admin123\"}"
```
2. Pakai token:
```
curl http://127.0.0.1:5000/api/barang -H "Authorization: Bearer TOKEN_ANDA"
```

| Method | Endpoint | Fungsi | Role |
|---|---|---|---|
| POST | `/api/login` | Login, hasilkan token | Publik |
| GET | `/api/barang` | Daftar barang | Admin, Staf |
| GET | `/api/barang/<id>` | Detail barang | Admin, Staf |
| POST | `/api/barang` | Tambah barang | Admin, Staf |
| PUT | `/api/barang/<id>` | Ubah barang | Admin, Staf |
| DELETE | `/api/barang/<id>` | Hapus barang | Admin |
| GET, POST | `/api/pemasok` | Daftar dan tambah pemasok | Admin, Staf |
| GET, PUT, DELETE | `/api/pemasok/<id>` | Detail, ubah, hapus (hapus hanya Admin) | Admin, Staf |
| GET, POST | `/api/pelanggan` | Daftar dan tambah pelanggan | Admin, Staf |
| GET, PUT, DELETE | `/api/pelanggan/<id>` | Detail, ubah, hapus (hapus hanya Admin) | Admin, Staf |
| GET | `/api/transaksi?jenis=masuk` | Riwayat transaksi (filter opsional) | Admin, Staf |
| POST | `/api/transaksi` | Catat transaksi | Admin, Staf |

Contoh body `POST /api/transaksi`:
```
{"jenis": "masuk", "barang_id": 1, "mitra_id": 1, "jumlah": 5, "harga_satuan": 100000, "tanggal": "2026-12-10"}
```
(`mitra_id` = id pemasok untuk barang masuk, id pelanggan untuk barang keluar; `tanggal` opsional.)

Kode status: 200, 201, 204, 400 (data salah), 401 (token salah/kosong), 403 (bukan admin), 404, 409 (konflik). Error selalu berformat `{"error", "message", "status"}`.

## Deploy ke Vercel

1. Push proyek ke GitHub (pastikan `.env` dan `*.db` tidak ikut; sudah ada di `.gitignore`).
2. Di Vercel: **Add New > Project**, pilih repository. Framework Flask terdeteksi otomatis.
3. Tambahkan database PostgreSQL: buka project di Vercel, menu **Storage** atau **Marketplace**, pilih **Neon**, lalu hubungkan ke project. Variabel `DATABASE_URL` terisi otomatis.
4. Di **Settings > Environment Variables**, tambahkan `SECRET_KEY` dan `JWT_SECRET_KEY` (teks acak). Contoh membuat teks acak:
   ```
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
5. Buat tabel dan akun awal di database Neon dari komputer lokal: salin nilai `DATABASE_URL` ke file `.env` lokal, lalu jalankan
   ```
   flask --app app db upgrade
   python seed.py
   ```
   Setelah selesai, kosongkan lagi `DATABASE_URL` di `.env` agar lokal kembali memakai SQLite.
6. **Redeploy** project, lalu buka URL Vercel dan coba login.

## Jika ada masalah

| Gejala | Penyebab dan solusi |
|---|---|
| Tampilan tanpa CSS | Folder `public/static` tidak ikut ter-push |
| Error "SECRET_KEY/DATABASE_URL belum diatur" | Isi Environment Variables di Vercel, lalu Redeploy |
| Error tabel tidak ada | Jalankan `flask --app app db upgrade` ke database Neon (langkah 5) |
| Login berhasil lalu kembali ke login | `SECRET_KEY` belum diatur atau berubah-ubah |
| Error 500 di Vercel | Buka **Logs** di dashboard Vercel untuk melihat pesan aslinya |
| Halaman pertama lambat | Normal (cold start serverless) |
