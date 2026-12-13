# Kebijakan Keamanan

## Versi yang Didukung

| Versi | Didukung |
|---|---|
| 1.x (terbaru) | ✅ Ya |
| < 1.0 | ❌ Tidak |

## Melaporkan Kerentanan

**Jangan membuka issue publik untuk kerentanan keamanan.**

Laporkan secara privat melalui GitHub Private Vulnerability Reporting pada
repository ini (tab **Security → Report a vulnerability**), atau hubungi
maintainer melalui profil GitHub bila opsi tersebut tidak tersedia.

Sertakan bila memungkinkan: deskripsi masalah, langkah reproduksi, dampak yang
diduga, dan saran perbaikan. Laporan akan ditriase sebaik mungkin; tidak ada
SLA waktu respons yang dijanjikan.

## Checklist Hardening untuk Produksi

- Set `SECRET_KEY` acak yang panjang (jangan pakai nilai default pengembang).
- Ganti semua password akun demo (`admin123`, `kasir123`, `akuntan123`) atau
  buat user sungguhan lewat menu admin.
- Akses lewat HTTPS dan set `COOKIE_SECURE=1`.
- Backup file database (`erp_umkm.db` atau database pada `DATABASE_URL`) secara
  berkala dan uji proses restore-nya.
- Perbarui dependensi secara berkala (`pip install -U -r requirements.txt`)
  dan perhatikan PR dari Dependabot.
- Jangan expose database langsung ke internet.
