"""Logika bisnis: jurnal akuntansi otomatis, pembelian, penjualan, laporan.

Prinsip: setiap transaksi uang SELALU membuat jurnal yang balance
(total debit == total kredit). Ini di-enforce di add_journal().
Semua nilai INTEGER rupiah. PPN dihitung per baris (11% dari DPP produk
yang ppn_applicable), dibulatkan half-up ke rupiah terdekat.
"""
from datetime import datetime

from sqlalchemy import func

from .models import Journal, JournalLine, Product, Purchase, PurchaseItem, Sale, SaleItem

PPN_RATE = 0.11

# Chart of Accounts (kode standar sederhana untuk UMKM)
CHART = {
    "101": "Kas",
    "102": "Persediaan Barang Dagang",
    "103": "PPN Masukan",
    "201": "Utang Dagang",
    "202": "PPN Keluaran",
    "301": "Modal Pemilik",
    "401": "Penjualan",
    "501": "Harga Pokok Penjualan",
    "502": "Beban Operasional",
}


def ppn_of(amount_dpp: int) -> int:
    """PPN 11% dibulatkan half-up."""
    return int(amount_dpp * PPN_RATE + 0.5)


def add_journal(db, date, description, source_type, source_id, lines, user_id=None):
    """lines: list of (account_code, debit, credit). Nama akun dari CHART.

    Melempar ValueError bila debit != kredit (jurnal tidak balance).
    """
    total_debit = sum(d for _, d, _ in lines)
    total_credit = sum(c for _, _, c in lines)
    if total_debit != total_credit:
        raise ValueError(
            f"Jurnal tidak balance: debit {total_debit} != kredit {total_credit}"
        )
    if total_debit == 0:
        raise ValueError("Jurnal kosong")
    journal = Journal(
        date=date or datetime.utcnow(), description=description,
        source_type=source_type, source_id=source_id, user_id=user_id,
    )
    db.add(journal)
    db.flush()
    for code, debit, credit in lines:
        db.add(JournalLine(
            journal_id=journal.id, account_code=code,
            account_name=CHART.get(code, code), debit=int(debit), credit=int(credit),
        ))
    db.flush()
    return journal


def opening_balance(db, date, cash: int, inventory_value: int, user_id=None):
    """Saldo awal: Dr Kas + Dr Persediaan, Cr Modal."""
    lines = []
    if cash:
        lines.append(("101", cash, 0))
    if inventory_value:
        lines.append(("102", inventory_value, 0))
    lines.append(("301", 0, cash + inventory_value))
    return add_journal(db, date, "Saldo awal modal pemilik", "opening", None, lines, user_id)


def record_purchase(db, date, supplier_id, items, user_id=None):
    """items: [{product_id, qty, buy_price?}] — buy_price boleh tidak diisi
    (pakai harga beli terakhir produk). Meng-update stok & membuat jurnal:
    Dr Persediaan (DPP), Dr PPN Masukan, Cr Kas (total)."""
    if not items:
        raise ValueError("Pembelian harus punya minimal 1 barang")
    purchase = Purchase(date=date or datetime.utcnow(), supplier_id=supplier_id,
                        subtotal=0, ppn_amount=0, total=0, user_id=user_id)
    db.add(purchase)
    db.flush()

    subtotal = ppn_total = 0
    for it in items:
        product = db.get(Product, it["product_id"])
        if product is None:
            raise ValueError(f"Produk id {it['product_id']} tidak ditemukan")
        qty = int(it["qty"])
        if qty <= 0:
            raise ValueError("Qty pembelian harus > 0")
        buy_price = int(it.get("buy_price") if it.get("buy_price") is not None
                        else product.buy_price)
        if buy_price < 0:
            raise ValueError("Harga beli tidak boleh negatif")
        line_dpp = qty * buy_price
        line_ppn = ppn_of(line_dpp) if product.ppn_applicable else 0
        subtotal += line_dpp
        ppn_total += line_ppn
        product.stock += qty
        if it.get("buy_price") is not None:
            product.buy_price = buy_price
        db.add(PurchaseItem(purchase_id=purchase.id, product_id=product.id,
                            qty=qty, buy_price=buy_price))
    purchase.subtotal = subtotal
    purchase.ppn_amount = ppn_total
    purchase.total = subtotal + ppn_total
    db.flush()

    lines = [("102", subtotal, 0)]
    if ppn_total:
        lines.append(("103", ppn_total, 0))
    lines.append(("101", 0, purchase.total))
    add_journal(db, purchase.date, f"Pembelian #{purchase.id}", "purchase",
                purchase.id, lines, user_id)
    return purchase


def _next_invoice_no(db, date) -> str:
    stamp = (date or datetime.utcnow()).strftime("%Y%m%d")
    count = db.query(func.count(Sale.id)).filter(
        func.strftime("%Y%m%d", Sale.date) == stamp
    ).scalar() if db.bind.dialect.name == "sqlite" else \
        db.query(func.count(Sale.id)).scalar()
    return f"INV-{stamp}-{int(count) + 1:04d}"


def record_sale(db, date, customer_id, items, user_id=None):
    """items: [{product_id, qty}].

    Jurnal penjualan (tunai) sekaligus HPP:
      Dr Kas (total), Dr HPP
      Cr Penjualan (DPP), Cr PPN Keluaran, Cr Persediaan (HPP)
    Menolak bila stok tidak cukup.
    """
    if not items:
        raise ValueError("Penjualan harus punya minimal 1 barang")
    date = date or datetime.utcnow()
    # Validasi stok dulu untuk semua baris sebelum mengubah apa pun.
    prepared = []
    needed = {}
    for it in items:
        product = db.get(Product, it["product_id"])
        if product is None or not product.is_active:
            raise ValueError(f"Produk id {it['product_id']} tidak ditemukan/tidak aktif")
        qty = int(it["qty"])
        if qty <= 0:
            raise ValueError("Qty penjualan harus > 0")
        needed[product.id] = needed.get(product.id, 0) + qty
        prepared.append((product, qty))
    for pid, qty in needed.items():
        product = db.get(Product, pid)
        if product.stock < qty:
            raise ValueError(
                f"Stok {product.name} tidak cukup: tersedia {product.stock}, diminta {qty}"
            )

    sale = Sale(invoice_no=_next_invoice_no(db, date), customer_id=customer_id,
                date=date, subtotal=0, ppn_amount=0, total=0, user_id=user_id)
    db.add(sale)
    db.flush()

    subtotal = ppn_total = hpp_total = 0
    for product, qty in prepared:
        line_dpp = qty * product.sell_price
        line_ppn = ppn_of(line_dpp) if product.ppn_applicable else 0
        line_hpp = qty * product.buy_price
        subtotal += line_dpp
        ppn_total += line_ppn
        hpp_total += line_hpp
        product.stock -= qty
        db.add(SaleItem(sale_id=sale.id, product_id=product.id, qty=qty,
                        sell_price=product.sell_price, buy_price=product.buy_price,
                        ppn_amount=line_ppn))
    sale.subtotal = subtotal
    sale.ppn_amount = ppn_total
    sale.total = subtotal + ppn_total
    db.flush()

    lines = [("101", sale.total, 0), ("501", hpp_total, 0),
             ("401", 0, subtotal), ("102", 0, hpp_total)]
    if ppn_total:
        lines.append(("202", 0, ppn_total))
    add_journal(db, sale.date, f"Penjualan {sale.invoice_no}", "sale",
                sale.id, lines, user_id)
    return sale


def account_balances(db):
    """Saldo per akun: {code: {name, debit, credit, balance(debit-credit)}}"""
    rows = (db.query(JournalLine.account_code,
                     func.sum(JournalLine.debit), func.sum(JournalLine.credit))
            .group_by(JournalLine.account_code).all())
    out = {}
    for code, debit, credit in rows:
        debit = int(debit or 0)
        credit = int(credit or 0)
        out[code] = {"name": CHART.get(code, code), "debit": debit,
                     "credit": credit, "balance": debit - credit}
    return out


def _bal(balances, code):
    return balances.get(code, {"balance": 0})["balance"]


def report_laba_rugi(db):
    b = account_balances(db)
    pendapatan = -_bal(b, "401")            # kredit -> positif
    hpp = _bal(b, "501")                    # debit -> positif
    beban = sum(v["balance"] for code, v in b.items()
                if code.startswith("5") and code != "501")
    laba_bruto = pendapatan - hpp
    return {
        "pendapatan": pendapatan, "hpp": hpp,
        "laba_bruto": laba_bruto, "beban_operasional": beban,
        "laba_bersih": laba_bruto - beban,
    }


def report_neraca(db):
    b = account_balances(db)
    lr = report_laba_rugi(db)
    kas = _bal(b, "101")
    persediaan = _bal(b, "102")
    ppn_masukan = _bal(b, "103")
    total_aset = kas + persediaan + ppn_masukan
    ppn_keluaran = -_bal(b, "202")          # kewajiban: kredit -> positif
    modal = -_bal(b, "301") + lr["laba_bersih"]
    total_liabilitas_ekuitas = ppn_keluaran + modal
    return {
        "kas": kas, "persediaan": persediaan, "ppn_masukan": ppn_masukan,
        "total_aset": total_aset,
        "ppn_keluaran": ppn_keluaran, "modal": modal,
        "total_liabilitas_ekuitas": total_liabilitas_ekuitas,
        "balanced": total_aset == total_liabilitas_ekuitas,
        "difference": total_aset - total_liabilitas_ekuitas,
    }


def report_ppn(db):
    b = account_balances(db)
    masukan = _bal(b, "103")
    keluaran = -_bal(b, "202")
    return {"ppn_masukan": masukan, "ppn_keluaran": keluaran,
            "kurang_bayar": keluaran - masukan}
