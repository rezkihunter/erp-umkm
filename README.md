# ERP UMKM Indonesia

![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)
[![CI](https://github.com/rezkihunter/erp-umkm/actions/workflows/ci.yml/badge.svg)](https://github.com/rezkihunter/erp-umkm/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/rezkihunter/erp-umkm)](https://github.com/rezkihunter/erp-umkm/releases)

Aplikasi web **stok, penjualan (kasir), pembelian, akuntansi, dan PPN** untuk UMKM —
satu aplikasi, jalan di HP dan laptop, tanpa server database terpisah.

Semua transaksi uang membuat **jurnal akuntansi otomatis yang selalu balance**
(debit = kredit, di-enforce di kode). Setiap penjualan langsung mengurangi stok
dan mencatat HPP; setiap pembelian menambah stok dan mencatat PPN Masukan.

## Tentang Repository

| | |
|---|---|
| **Nama** | `erp-umkm` |
| **Deskripsi** | ERP untuk UMKM Indonesia: stok, kasir/penjualan, pembelian, jurnal akuntansi otomatis, laporan laba-rugi/neraca, dan rekap PPN Coretax-ready — mobile-first, siap pakai. |
| **Lisensi** | [Apache License 2.0](LICENSE) — bebas dipakai, dimodifikasi, dan disebarluaskan, termasuk untuk komersial, dengan atribusi. Lihat [`LICENSE`](LICENSE). |
| **Bahasa & stack** | Python (Flask, SQLAlchemy, Waitress), JavaScript vanilla, HTML/CSS — database SQLite secara default, bisa PostgreSQL/MySQL lewat `DATABASE_URL`. |
| **Status** | Final / siap pakai — 18 test integrasi lulus (`pytest`), data demo tersedia langsung setelah dijalankan. |
| **Menjalankan** | Laptop/komputer, VPS, atau Docker. Lihat bagian "Cara Menjalankan" di bawah. |
| **Repository** | https://github.com/rezkihunter/erp-umkm |
| **Versi** | [v1.0.0](https://github.com/rezkihunter/erp-umkm/releases/tag/v1.0.0) — lihat [`CHANGELOG.md`](CHANGELOG.md) |

## Arsitektur

```mermaid
flowchart LR
    U[Pengguna<br/>browser HP / laptop] -->|REST JSON + cookie sesi| API[Flask API<br/>app/api.py]
    API --> SVC[Layer Bisnis<br/>app/services.py]
    SVC --> ORM[SQLAlchemy<br/>app/models.py]
    ORM --> DB[(SQLite default<br/>atau PostgreSQL/MySQL)]
    SVC -->|jurnal otomatis<br/>debit = kredit| JRN[Jurnal Umum<br/>Journal + JournalLine]
    API -->|halaman statis| UI[SPA Vanilla JS<br/>app/static/]
```

Prinsip inti: **tidak ada transaksi uang tanpa jurnal**, dan jurnal tidak bisa
tersimpan bila tidak balance — invarian ini dijaga di `app/services.py`
(`add_journal`) dan dibuktikan oleh test otomatis.

```mermaid
erDiagram
    CATEGORY ||--o{ PRODUCT : memiliki
    SUPPLIER ||--o{ PURCHASE : menerbitkan
    PURCHASE ||--|{ PURCHASE_ITEM : berisi
    PRODUCT ||--o{ PURCHASE_ITEM : dibeli
    PRODUCT ||--o{ SALE_ITEM : dijual
    CUSTOMER ||--o{ SALE : melakukan
    SALE ||--|{ SALE_ITEM : berisi
    USER ||--o{ SALE : mencatat
    USER ||--o{ PURCHASE : mencatat
    JOURNAL ||--|{ JOURNAL_LINE : berisi
    SALE ||--o{ JOURNAL : "jurnal (source)"
    PURCHASE ||--o{ JOURNAL : "jurnal (source)"
```

Semua nominal harga disimpan sebagai **integer rupiah** (DPP, di luar PPN)
dengan snapshot harga beli/jual per baris transaksi, sehingga laporan lama
tetap benar meskipun harga produk berubah kemudian hari.

## Fitur

| Modul | Isi |
|---|---|
| Login & role | 3 role: **Admin** (semua), **Kasir** (jualan saja), **Akuntan** (laporan, jurnal, pembelian). Ganti password & admin membuat user baru dari Beranda. |
| Dashboard | Penjualan hari ini/bulan ini, kas, nilai persediaan, grafik 7 hari, peringatan stok menipis, penjualan terakhir. |
| Kasir / Penjualan | Ketuk produk → keranjang (tombol +/− besar) → bayar. Stok tidak bisa minus. Invoice bisa dicetak. PPN 11% per barang yang kena PPN. |
| Produk | Tambah/edit produk (SKU, kategori, harga beli/jual di luar PPN, satuan, stok minimum, kena PPN atau tidak), pencarian. |
| Pembelian | Catat pembelian dari supplier → stok bertambah, harga beli terbarui, jurnal Persediaan + PPN Masukan lawan Kas. |
| Akuntansi | Chart of accounts UMKM (Kas, Persediaan, PPN Masukan/Keluaran, Modal, Penjualan, HPP, Beban). Saldo awal, jurnal manual beban, daftar jurnal umum. |
| Laporan | Laba Rugi, Neraca (dengan indikator balance), Rekap PPN (kurang bayar). |
| Export | CSV transaksi (Coretax-ready) dan CSV rekap PPN — lihat catatan di bawah. |

Desain UI **mobile-first**: navigasi bawah jempol-friendly di HP, target sentuh
≥48px, input font 16px (tidak zoom otomatis di iOS), sidebar di desktop,
tampilan cetak khusus invoice.

## Cara Menjalankan

Butuh Python 3.11+ terpasang di sistemmu.

```bash
git clone https://github.com/rezkihunter/erp-umkm.git
cd erp-umkm        # lewati baris ini bila sudah berada di folder project
python3 -m venv .venv
source .venv/bin/activate                  # Linux/macOS
pip install -r requirements.txt
python3 run.py                             # server jalan, data demo dibuat otomatis
```

Buka **http://localhost:8000** di browser.
Port bisa diganti: `PORT=8080 python3 run.py`.

> Catatan: bila port 8000 sudah dipakai aplikasi lain di mesinmu, pakai port lain
> seperti di atas, lalu buka `http://localhost:<port-mu>`.

## Akun Demo (WAJIB DIGANTI untuk pemakaian nyata)

| Username | Password | Role |
|---|---|---|
| `admin` | `admin123` | Admin |
| `kasir` | `kasir123` | Kasir |
| `akuntan` | `akuntan123` | Akuntan |

Login sebagai admin, lalu ganti password di bagian **Beranda → Ganti Password**,
dan buat user sungguhan lewat **Beranda → Buat User Baru (Admin)**.

## Menjalankan di VPS (produksi)

```bash
# di server: set SECRET_KEY acak yang panjang, lalu jalankan di belakang HTTPS
export SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
export COOKIE_SECURE=1        # bila diakses lewat HTTPS
export HOST=127.0.0.1 PORT=8000
python3 run.py                # Waitress (production WSGI server)
```

Untuk akses dari luar, taruh di belakang reverse proxy HTTPS (mis. Caddy/Nginx)
atau jalankan dengan Docker:

```bash
docker build -t erp-umkm .
docker run -p 8000:8000 -e SECRET_KEY="ganti-dengan-string-acak-panjang" erp-umkm
```

Atau dengan Docker Compose (database persisten dalam volume `erp-data`,
healthcheck ke `/api/health`):

```bash
export SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
docker compose up -d --build
docker compose logs -f        # hentikan: docker compose down
```

Database default SQLite (`erp_umkm.db`, file lokal — sudah di-gitignore).
Untuk skala lebih besar, set `DATABASE_URL` ke PostgreSQL/MySQL
(lihat `.env.example`). Selalu backup file database secara berkala.

## Struktur Project

```
erp-umkm/
├── run.py                  # entry point server (Waitress)
├── requirements.txt
├── Dockerfile / docker-compose.yml
├── .env.example            # contoh konfigurasi (tanpa nilai asli)
├── CONTRIBUTING.md         # panduan kontribusi & menjalankan test
├── SECURITY.md             # kebijakan keamanan & checklist hardening
├── CODE_OF_CONDUCT.md
├── CHANGELOG.md
├── LICENSE                 # Apache License 2.0
├── .github/
│   ├── workflows/ci.yml    # CI: pytest di Python 3.11 & 3.12
│   ├── ISSUE_TEMPLATE/     # template laporan bug & usulan fitur
│   └── PULL_REQUEST_TEMPLATE.md
├── app/
│   ├── __init__.py         # factory aplikasi Flask
│   ├── database.py         # engine & session SQLAlchemy
│   ├── models.py           # User, Product, Sale, Purchase, Journal, ...
│   ├── auth.py             # hash password PBKDF2 + decorator role
│   ├── services.py         # jurnal otomatis, penjualan, pembelian, laporan
│   ├── api.py              # REST API JSON (/api/...)
│   ├── seed.py             # data demo (user, produk, saldo awal, transaksi)
│   └── static/             # frontend SPA (index.html, style.css, app.js)
└── tests/                  # pytest: alur jual, stok, PPN, balance, RBAC
```

## API Ringkas

Base path `/api`, format JSON, autentikasi cookie sesi (kecuali login & health).
Kode di `[]` = role yang diizinkan.

| Method & path | Fungsi | Role |
|---|---|---|
| `POST /api/login` · `POST /api/logout` · `GET /api/me` | Sesi login | publik / semua |
| `POST /api/change-password` | Ganti password sendiri | semua |
| `POST /api/users` | Buat user baru | admin |
| `GET /api/health` | Healthcheck | publik |
| `GET /api/dashboard` | Ringkasan + grafik 7 hari | semua |
| `GET/POST /api/categories` | Kategori produk | baca: semua · buat: admin |
| `GET /api/products` · `POST /api/products` · `PUT /api/products/{id}` | Master produk (query `?q=` untuk cari) | baca: semua · tulis: admin, akuntan |
| `GET/POST /api/suppliers` · `GET/POST /api/customers` | Supplier & pelanggan | baca: semua |
| `POST/GET /api/purchases` | Pembelian stok | admin, akuntan |
| `POST/GET /api/sales` · `GET /api/sales/{id}` | Penjualan & detail invoice | semua |
| `GET /api/reports/laba-rugi` · `/neraca` · `/ppn` | Laporan keuangan | admin, akuntan |
| `GET /api/journals` · `POST /api/journals/manual` | Jurnal umum & jurnal manual | admin, akuntan |
| `GET /api/export/transactions.csv` · `/export/ppn.csv` | Export Coretax-ready | admin, akuntan |

Respons error konsisten: `{"error": "..."}` dengan status `400/401/403/404/409`.

## Test

```bash
source .venv/bin/activate
python3 -m pytest tests -q
```

Test mencakup: login & hak akses per role, penjualan mengurangi stok dan
menolak stok kurang, hitung PPN 11% (termasuk produk non-PPN), pembelian
menambah stok, semua jurnal balance, neraca balance, jurnal manual tidak
balance ditolak, export CSV, ganti password, dan pembuatan user oleh admin.

## Catatan Penting

- **Export Coretax:** tombol export menghasilkan CSV rekap DPP/PPN yang siap
  diolah/diimpor dan disesuaikan dengan format Coretax. Aplikasi ini **tidak**
  submit langsung ke DJP — submit resmi tetap lewat Coretax perusahaan.
- **Harga di luar PPN:** harga beli/jual produk disimpan sebagai DPP.
  PPN 11% dihitung per baris barang yang ditandai kena PPN, dibulatkan half-up.
- **Stok awal produk baru:** isi stok lewat menu Pembelian (bukan lewat form
  produk) agar jurnal persediaan dan stok fisik selalu sinkron.
- Penjualan dicatat **tunai** (langsung masuk Kas). Piutang/tempo belum termasuk.
- Semua uang disimpan sebagai integer rupiah (tanpa float) agar jurnal aman
  dari error pembulatan.

## Troubleshooting

- **`Address already in use` / port 8000 sudah terpakai** — jalankan dengan port
  lain: `PORT=8080 python3 run.py`, lalu buka `http://localhost:8080`.
- **`ModuleNotFoundError: No module named 'flask'`** — virtual environment belum
  aktif atau dependensi belum terinstall. Aktifkan `.venv` lalu jalankan
  `pip install -r requirements.txt` (di Windows: `.venv\Scripts\activate`).
- **Lupa password semua admin** — reset manual oleh pemilik server/database:

  ```bash
  python3 - <<'EOF'
  from app import create_app
  from app.database import get_db
  from app.auth import hash_password
  from app.models import User

  create_app()  # inisialisasi engine database
  db = get_db()
  user = db.query(User).filter_by(username="admin").first()
  user.password_hash = hash_password("password-baru-123")  # ganti dengan password pilihanmu
  db.commit()
  print("Password admin berhasil direset")
  EOF
  ```
- **Perubahan kode tidak muncul** — restart server (`python3 run.py`); muat ulang
  browser dengan hard-refresh bila aset lama masih ter-cache.

## Roadmap / Belum Termasuk

- Piutang & penjualan tempo, retur/refund, diskon dan ongkir.
- Penyesuaian stok opname dengan jurnal penyesuaian.
- Filter laporan per periode dan paginasi daftar transaksi.
- Submit langsung ke Coretax (saat ini export CSV Coretax-ready).
- Aplikasi mobile native (saat ini web responsif yang berjalan di browser HP).

## Konfigurasi (environment variable)

| Variabel | Default | Fungsi |
|---|---|---|
| `SECRET_KEY` | nilai dev (tidak aman) | Kunci sesi login. **Wajib diganti di produksi.** |
| `DATABASE_URL` | SQLite lokal | URL database, mis. PostgreSQL. |
| `COOKIE_SECURE` | `0` | `1` bila di belakang HTTPS. |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | Alamat server. |
| `FLASK_DEBUG` | `0` | `1` untuk mode debug Flask (jangan di produksi). |

## Lisensi

Copyright 2026 rezkihunter

Dilensikan di bawah **Apache License, Version 2.0** ("Lisensi"). Kamu boleh
menggunakan, menyalin, memodifikasi, dan/atau mendistribusikan perangkat lunak
ini — termasuk untuk tujuan komersial — selama mematuhi ketentuan dalam
[`LICENSE`](LICENSE) (antara lain menyertakan salinan lisensi dan pemberitahuan
atribusi pada distribusi). Perangkat lunak disediakan apa adanya, tanpa jaminan
apa pun, sebagaimana dinyatakan dalam lisensi tersebut.
