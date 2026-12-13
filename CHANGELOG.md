# Changelog

Semua perubahan penting pada project ini dicatat di file ini, mengikuti format
[Keep a Changelog](https://keepachangelog.com/id/1.1.0/) dan versi mengikuti
[Semantic Versioning](https://semver.org/lang/id/).

## [Unreleased]

Belum ada perubahan.

## [1.0.0] - 2026-12-13

### Added

- Aplikasi ERP UMKM: dashboard penjualan, kasir/penjualan dengan cetak invoice,
  master produk, pembelian dari supplier, dan peringatan stok menipis.
- Akuntansi otomatis: jurnal double-entry untuk setiap penjualan (termasuk HPP)
  dan pembelian (termasuk PPN Masukan), saldo awal modal, jurnal manual beban
  operasional, serta daftar Jurnal Umum.
- Laporan Laba Rugi, Neraca (dengan indikator balance), dan Rekap PPN,
  lengkap dengan export CSV transaksi Coretax-ready dan CSV rekap PPN.
- Autentikasi berbasis role (Admin, Kasir, Akuntan), ganti password, dan
  pembuatan user baru oleh admin.
- UI mobile-first: navigasi bawah di HP, sidebar di desktop, target sentuh besar.
- Data demo otomatis (akun, produk, saldo awal, transaksi contoh) dan 18 test
  integrasi (`pytest`).
- Deployment lokal, VPS (Waitress), Docker, dan Docker Compose.
- Lisensi Apache-2.0, template issue/PR, CI GitHub Actions, dan Dependabot.

[Unreleased]: https://github.com/rezkihunter/erp-umkm/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/rezkihunter/erp-umkm/releases/tag/v1.0.0
