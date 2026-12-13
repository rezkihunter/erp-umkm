"""Data demo: buat user, kategori, produk, supplier, pelanggan, saldo awal,
dan beberapa transaksi contoh. Aman dijalankan ulang (skip bila sudah ada).

Jalankan:  python3 -m app.seed
"""
from datetime import datetime, timedelta

from .auth import hash_password
from .database import get_db, init_db
from .models import Base, Category, Customer, Product, Supplier, User
from .services import opening_balance, record_purchase, record_sale

DEMO_USERS = [
    ("admin", "admin123", "admin"),
    ("kasir", "kasir123", "kasir"),
    ("akuntan", "akuntan123", "akuntan"),
]

PRODUCTS = [
    # sku, nama, kategori, harga_beli, harga_jual, stok_awal, stok_min, ppn?
    ("SMB-001", "Beras Premium 5kg", "Sembako", 62000, 75000, 40, 5, True),
    ("SMB-002", "Minyak Goreng 2L", "Sembako", 38000, 46000, 35, 5, True),
    ("SMB-003", "Gula Pasir 1kg", "Sembako", 14500, 18000, 50, 10, True),
    ("MIN-001", "Air Mineral 600ml (karton)", "Minuman", 52000, 65000, 25, 5, True),
    ("MIN-002", "Teh Botol 450ml", "Minuman", 3400, 5000, 120, 24, True),
    ("SNK-001", "Mie Instan Goreng", "Makanan Ringan", 2800, 3500, 200, 20, True),
    ("SNK-002", "Biskuit Kaleng", "Makanan Ringan", 18500, 24000, 15, 3, False),
    ("RTG-001", "Deterjen Bubuk 800g", "Kebutuhan Rumah", 16500, 21000, 30, 5, True),
]


def seed_data(db, with_demo_transactions=True):
    created = []

    for username, password, role in DEMO_USERS:
        if not db.query(User).filter_by(username=username).first():
            db.add(User(username=username, password_hash=hash_password(password), role=role))
            created.append(f"user:{username}")

    categories = {}
    for name in sorted({p[2] for p in PRODUCTS}):
        cat = db.query(Category).filter_by(name=name).first()
        if not cat:
            cat = Category(name=name)
            db.add(cat)
            db.flush()
            created.append(f"kategori:{name}")
        categories[name] = cat

    existing_products = db.query(Product).count()
    if existing_products == 0:
        inventory_value = 0
        for sku, name, cat_name, buy, sell, stock, min_stock, ppn in PRODUCTS:
            db.add(Product(sku=sku, name=name, category_id=categories[cat_name].id,
                           buy_price=buy, sell_price=sell, stock=stock,
                           min_stock=min_stock, ppn_applicable=ppn))
            inventory_value += stock * buy
        db.flush()
        # Saldo awal: kas Rp10jt + nilai persediaan awal, lawan modal pemilik.
        opening_balance(db, datetime.utcnow(), cash=10_000_000,
                        inventory_value=inventory_value)
        created.append("saldo_awal")
    db.commit()

    if db.query(Supplier).count() == 0:
        for name, phone in [("PT Sumber Pangan", "0812000111"),
                            ("UD Berkah Distributor", "0812000222")]:
            db.add(Supplier(name=name, phone=phone))
        created.append("supplier")
    if db.query(Customer).count() == 0:
        for name, phone in [("Bu Ratna", "0813000111"), ("Warung Pak Dedi", "0813000222")]:
            db.add(Customer(name=name, phone=phone))
        created.append("pelanggan")
    db.commit()

    if with_demo_transactions and db.query(Product).count() and \
            db.query(Supplier).first() and not _has_demo_sales(db):
        supplier = db.query(Supplier).first()
        customer = db.query(Customer).first()
        admin = db.query(User).filter_by(username="admin").first()
        kasir = db.query(User).filter_by(username="kasir").first()
        tea = db.query(Product).filter_by(sku="MIN-002").first()
        noodle = db.query(Product).filter_by(sku="SNK-001").first()
        now = datetime.utcnow()
        try:
            record_purchase(db, now - timedelta(days=1), supplier.id,
                            [{"product_id": tea.id, "qty": 48}], user_id=admin.id)
            record_sale(db, now - timedelta(days=1), customer.id if customer else None,
                        [{"product_id": noodle.id, "qty": 10},
                         {"product_id": tea.id, "qty": 6}], user_id=kasir.id if kasir else None)
            record_sale(db, now, None,
                        [{"product_id": noodle.id, "qty": 5}], user_id=kasir.id if kasir else None)
            db.commit()
            created.append("transaksi_demo")
        except ValueError:
            db.rollback()
    return created


def _has_demo_sales(db):
    from .models import Sale
    return db.query(Sale).count() > 0


def main():
    engine = init_db()
    Base.metadata.create_all(bind=engine)
    db = get_db()
    result = seed_data(db)
    print("Seed selesai:", ", ".join(result) if result else "tidak ada data baru (sudah ada)")
    print("Login demo -> admin/admin123 | kasir/kasir123 | akuntan/akuntan123")
    from . import database as _db
    _db.SessionLocal.remove()


if __name__ == "__main__":
    main()
