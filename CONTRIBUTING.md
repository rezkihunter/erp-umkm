# Panduan Kontribusi

Terima kasih sudah mau berkontribusi. Panduan ini berlaku untuk laporan bug,
usulan fitur, dan pull request.

## Menyiapkan Lingkungan Development

Persyaratan: Python 3.11+.

```bash
git clone https://github.com/rezkihunter/erp-umkm.git
cd erp-umkm
python3 -m venv .venv
source .venv/bin/activate        # Linux/macOS (Windows: .venv\Scripts\activate)
pip install -r requirements.txt
python3 run.py                   # aplikasi demo di http://localhost:8000
```

## Menjalankan Test

```bash
python3 -m pytest tests -q
```

Semua test **wajib lulus** sebelum pull request diajukan. Test yang relevan
misal: perubahan akuntansi harus punya test bahwa jurnal tetap balance;
perubahan penjualan harus memeriksa stok.

## Alur Kontribusi

1. Buat issue terlebih dahulu untuk fitur/perubahan besar, agar arahnya jelas.
2. Buat branch dari `main`:
   - `fitur/<deskripsi-singkat>`
   - `fix/<deskripsi-singkat>`
   - `docs/<deskripsi-singkat>`
3. Kerjakan perubahan sekecil mungkin dan fokus pada satu maksud.
4. Jalankan test, lalu commit dengan pesan yang jelas, misalnya:
   - `feat: tambah filter tanggal di laporan`
   - `fix: stok tidak berkurang saat penjualan gagal`
   - `docs: perbaiki instruksi docker compose`
5. Buka pull request menggunakan template yang tersedia, jelaskan alasan
   perubahan dan cara menguji.

## Aturan Keamanan

- **Jangan pernah** meng-commit secret asli: token, password produksi,
  `.env`, atau file database. Gunakan `.env.example` sebagai contoh konfigurasi.
- Akun demo di `app/seed.py` hanya untuk development lokal.
- Jangan melemahkan validasi/otorisasi tanpa test yang membuktikan keamanannya.

## Gaya Kode

- Python mengikuti struktur yang sudah ada: `routes` (API di `app/api.py`) →
  `services` (logika bisnis di `app/services.py`) → `models` (SQLAlchemy).
- Uang selalu integer rupiah; jurnal wajib balance.
- Frontend adalah SPA vanilla JS di `app/static/` — jaga target sentuh besar
  dan perilaku mobile-first.
- Tambahkan test untuk perilaku baru atau bug yang diperbaiki.
