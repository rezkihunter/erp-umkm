"""Model database. Semua uang disimpan sebagai INTEGER rupiah (tanpa float)
agar tidak ada error pembulatan pada jurnal akuntansi."""
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from .database import Base


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="kasir")  # admin|kasir|akuntan
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)

    def to_dict(self):
        return {"id": self.id, "username": self.username, "role": self.role}


class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)

    def to_dict(self):
        return {"id": self.id, "name": self.name}


class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True)
    sku = Column(String(50), unique=True, nullable=False)
    name = Column(String(200), nullable=False)
    category_id = Column(Integer, ForeignKey("categories.id"))
    buy_price = Column(Integer, nullable=False, default=0)   # DPP (di luar PPN)
    sell_price = Column(Integer, nullable=False, default=0)  # DPP (di luar PPN)
    stock = Column(Integer, nullable=False, default=0)
    min_stock = Column(Integer, nullable=False, default=5)
    unit = Column(String(20), nullable=False, default="pcs")
    ppn_applicable = Column(Boolean, nullable=False, default=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)

    def to_dict(self):
        cat = None
        if self.category_id and self.category:
            cat = self.category.name
        return {
            "id": self.id, "sku": self.sku, "name": self.name,
            "category_id": self.category_id, "category": cat,
            "buy_price": self.buy_price, "sell_price": self.sell_price,
            "stock": self.stock, "min_stock": self.min_stock,
            "unit": self.unit, "ppn_applicable": bool(self.ppn_applicable),
            "low_stock": self.stock <= self.min_stock,
        }

    category = relationship("Category")


class Supplier(Base):
    __tablename__ = "suppliers"
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    phone = Column(String(30), default="")

    def to_dict(self):
        return {"id": self.id, "name": self.name, "phone": self.phone or ""}


class Customer(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    phone = Column(String(30), default="")

    def to_dict(self):
        return {"id": self.id, "name": self.name, "phone": self.phone or ""}


class Purchase(Base):
    __tablename__ = "purchases"
    id = Column(Integer, primary_key=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"))
    date = Column(DateTime, default=utcnow)
    subtotal = Column(Integer, nullable=False, default=0)  # DPP
    ppn_amount = Column(Integer, nullable=False, default=0)
    total = Column(Integer, nullable=False, default=0)
    user_id = Column(Integer, ForeignKey("users.id"))
    items = relationship("PurchaseItem", backref="purchase", cascade="all, delete-orphan")

    def to_dict(self, with_items=False):
        d = {
            "id": self.id, "supplier_id": self.supplier_id,
            "supplier": self.supplier.name if self.supplier else None,
            "date": self.date.isoformat() if self.date else None,
            "subtotal": self.subtotal, "ppn_amount": self.ppn_amount,
            "total": self.total,
            "items": [i.to_dict() for i in self.items] if with_items else [],
        }
        return d

    supplier = relationship("Supplier")


class PurchaseItem(Base):
    __tablename__ = "purchase_items"
    id = Column(Integer, primary_key=True)
    purchase_id = Column(Integer, ForeignKey("purchases.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    qty = Column(Integer, nullable=False)
    buy_price = Column(Integer, nullable=False)

    def to_dict(self):
        return {"product_id": self.product_id, "qty": self.qty,
                "buy_price": self.buy_price, "subtotal": self.qty * self.buy_price}


class Sale(Base):
    __tablename__ = "sales"
    id = Column(Integer, primary_key=True)
    invoice_no = Column(String(30), unique=True, nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id"))
    date = Column(DateTime, default=utcnow)
    subtotal = Column(Integer, nullable=False, default=0)  # DPP
    ppn_amount = Column(Integer, nullable=False, default=0)
    total = Column(Integer, nullable=False, default=0)
    user_id = Column(Integer, ForeignKey("users.id"))
    items = relationship("SaleItem", backref="sale", cascade="all, delete-orphan")

    def to_dict(self, with_items=False):
        return {
            "id": self.id, "invoice_no": self.invoice_no,
            "customer_id": self.customer_id,
            "customer": self.customer.name if self.customer else "Umum",
            "date": self.date.isoformat() if self.date else None,
            "subtotal": self.subtotal, "ppn_amount": self.ppn_amount,
            "total": self.total,
            "items": [i.to_dict() for i in self.items] if with_items else [],
        }

    customer = relationship("Customer")


class SaleItem(Base):
    __tablename__ = "sale_items"
    id = Column(Integer, primary_key=True)
    sale_id = Column(Integer, ForeignKey("sales.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    qty = Column(Integer, nullable=False)
    sell_price = Column(Integer, nullable=False)  # snapshot saat transaksi
    buy_price = Column(Integer, nullable=False)   # snapshot untuk HPP
    ppn_amount = Column(Integer, nullable=False, default=0)

    def to_dict(self):
        return {"product_id": self.product_id, "qty": self.qty,
                "sell_price": self.sell_price, "buy_price": self.buy_price,
                "subtotal": self.qty * self.sell_price,
                "ppn_amount": self.ppn_amount}


class Journal(Base):
    __tablename__ = "journals"
    id = Column(Integer, primary_key=True)
    date = Column(DateTime, default=utcnow)
    description = Column(String(300), nullable=False)
    source_type = Column(String(30), nullable=False, default="manual")  # sale|purchase|opening|manual
    source_id = Column(Integer)
    user_id = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=utcnow)
    lines = relationship("JournalLine", backref="journal", cascade="all, delete-orphan",
                         order_by="JournalLine.id")

    def to_dict(self):
        return {
            "id": self.id,
            "date": self.date.isoformat() if self.date else None,
            "description": self.description,
            "source_type": self.source_type, "source_id": self.source_id,
            "total_debit": sum(l.debit for l in self.lines),
            "total_credit": sum(l.credit for l in self.lines),
            "balanced": sum(l.debit for l in self.lines) == sum(l.credit for l in self.lines),
            "lines": [l.to_dict() for l in self.lines],
        }


class JournalLine(Base):
    __tablename__ = "journal_lines"
    id = Column(Integer, primary_key=True)
    journal_id = Column(Integer, ForeignKey("journals.id"), nullable=False)
    account_code = Column(String(10), nullable=False)
    account_name = Column(String(100), nullable=False)
    debit = Column(Integer, nullable=False, default=0)
    credit = Column(Integer, nullable=False, default=0)

    def to_dict(self):
        return {"account_code": self.account_code, "account_name": self.account_name,
                "debit": self.debit, "credit": self.credit}
