"""REST API JSON. Semua endpoint bisnis di /api/...

Aturan akses:
  admin   : semua
  kasir   : dashboard, produk (baca), buat penjualan
  akuntan : dashboard, produk, pembelian, penjualan, laporan, jurnal, export
"""
import csv
import io
from datetime import datetime, timedelta

from flask import Blueprint, Response, jsonify, request, session
from sqlalchemy import func

from .auth import current_user, hash_password, require_roles, verify_password
from .database import get_db
from .models import (Category, Customer, Journal, Product, Purchase, Sale,
                     Supplier, User)
from .services import (CHART, add_journal, record_purchase, record_sale,
                       report_laba_rugi, report_neraca, report_ppn)

api = Blueprint("api", __name__, url_prefix="/api")

ADMIN = ("admin",)
ADMIN_AKUNTAN = ("admin", "akuntan")
ALL_ROLES = ("admin", "kasir", "akuntan")


def err(message, status=400):
    return jsonify({"error": message}), status


def body():
    return request.get_json(silent=True) or {}


def parse_date(value, fallback=None):
    if not value:
        return fallback or datetime.utcnow()
    try:
        return datetime.fromisoformat(str(value).replace("Z", ""))
    except ValueError:
        return fallback or datetime.utcnow()


# ---------- Auth ----------

@api.post("/login")
def login():
    data = body()
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    db = get_db()
    user = db.query(User).filter_by(username=username).first()
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        return err("Username atau password salah", 401)
    session.clear()
    session["user_id"] = user.id
    return jsonify({"user": user.to_dict(), "message": "Login berhasil"})


@api.post("/logout")
def logout():
    session.clear()
    return jsonify({"message": "Logout berhasil"})


@api.get("/me")
def me():
    user = current_user()
    if user is None:
        return err("Belum login", 401)
    return jsonify({"user": user.to_dict()})


@api.post("/change-password")
@require_roles(*ALL_ROLES)
def change_password():
    data = body()
    user = current_user()
    if not verify_password(data.get("current_password") or "", user.password_hash):
        return err("Password saat ini salah", 401)
    new_password = data.get("new_password") or ""
    if len(new_password) < 8:
        return err("Password baru minimal 8 karakter")
    db = get_db()
    user.password_hash = hash_password(new_password)
    db.commit()
    return jsonify({"message": "Password berhasil diganti"})


@api.post("/users")
@require_roles(*ADMIN)
def create_user():
    data = body()
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    role = (data.get("role") or "kasir").strip()
    if not username:
        return err("Username wajib diisi")
    if role not in ALL_ROLES:
        return err("Role harus salah satu: admin, kasir, akuntan")
    if len(password) < 8:
        return err("Password minimal 8 karakter")
    db = get_db()
    if db.query(User).filter_by(username=username).first():
        return err("Username sudah dipakai", 409)
    user = User(username=username, password_hash=hash_password(password), role=role)
    db.add(user)
    db.commit()
    return jsonify({"user": user.to_dict()}), 201


@api.get("/health")
def health():
    return jsonify({"status": "ok", "app": "erp-umkm"})


# ---------- Dashboard ----------

@api.get("/dashboard")
@require_roles(*ALL_ROLES)
def dashboard():
    db = get_db()
    today = datetime.utcnow().date()
    sales_today = db.query(func.coalesce(func.sum(Sale.total), 0)).filter(
        func.date(Sale.date) == today.isoformat()).scalar()
    month_start = today.replace(day=1).isoformat()
    sales_month = db.query(func.coalesce(func.sum(Sale.total), 0)).filter(
        func.date(Sale.date) >= month_start).scalar()
    from .services import account_balances
    balances = account_balances(db)
    kas = balances.get("101", {"balance": 0})["balance"]
    products = db.query(Product).filter_by(is_active=True).all()
    low_stock = [p.to_dict() for p in products if p.stock <= p.min_stock]
    inventory_value = sum(p.stock * p.buy_price for p in products)
    recent = db.query(Sale).order_by(Sale.id.desc()).limit(8).all()

    chart = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        total = db.query(func.coalesce(func.sum(Sale.total), 0)).filter(
            func.date(Sale.date) == day.isoformat()).scalar()
        chart.append({"date": day.isoformat(), "total": int(total or 0)})

    return jsonify({
        "sales_today": int(sales_today or 0),
        "sales_month": int(sales_month or 0),
        "kas": kas, "inventory_value": inventory_value,
        "product_count": len(products), "low_stock": low_stock,
        "recent_sales": [s.to_dict() for s in recent],
        "chart_7d": chart,
    })


# ---------- Master data ----------

@api.get("/categories")
@require_roles(*ALL_ROLES)
def list_categories():
    db = get_db()
    return jsonify({"items": [c.to_dict() for c in db.query(Category).order_by(Category.name).all()]})


@api.post("/categories")
@require_roles(*ADMIN)
def create_category():
    name = (body().get("name") or "").strip()
    if not name:
        return err("Nama kategori wajib diisi")
    db = get_db()
    if db.query(Category).filter_by(name=name).first():
        return err("Kategori sudah ada", 409)
    cat = Category(name=name)
    db.add(cat)
    db.commit()
    return jsonify({"item": cat.to_dict()}), 201


@api.get("/products")
@require_roles(*ALL_ROLES)
def list_products():
    db = get_db()
    q = request.args.get("q", "").strip()
    query = db.query(Product).filter_by(is_active=True)
    if q:
        query = query.filter(Product.name.ilike(f"%{q}%") | Product.sku.ilike(f"%{q}%"))
    items = query.order_by(Product.name).all()
    return jsonify({"items": [p.to_dict() for p in items]})


@api.post("/products")
@require_roles(*ADMIN_AKUNTAN)
def create_product():
    data = body()
    db = get_db()
    sku = (data.get("sku") or "").strip()
    name = (data.get("name") or "").strip()
    if not sku or not name:
        return err("SKU dan nama produk wajib diisi")
    if db.query(Product).filter_by(sku=sku).first():
        return err("SKU sudah dipakai", 409)
    try:
        product = Product(
            sku=sku, name=name,
            category_id=data.get("category_id") or None,
            buy_price=int(data.get("buy_price") or 0),
            sell_price=int(data.get("sell_price") or 0),
            stock=int(data.get("stock") or 0),
            min_stock=int(data.get("min_stock") if data.get("min_stock") is not None else 5),
            unit=(data.get("unit") or "pcs"),
            ppn_applicable=bool(data.get("ppn_applicable", True)),
        )
    except (TypeError, ValueError):
        return err("Harga/stok harus angka bulat (rupiah)")
    if product.buy_price < 0 or product.sell_price < 0 or product.stock < 0:
        return err("Harga dan stok tidak boleh negatif")
    db.add(product)
    db.commit()
    return jsonify({"item": product.to_dict()}), 201


@api.put("/products/<int:pid>")
@require_roles(*ADMIN_AKUNTAN)
def update_product(pid):
    db = get_db()
    product = db.get(Product, pid)
    if product is None:
        return err("Produk tidak ditemukan", 404)
    data = body()
    for field in ("name", "unit"):
        if data.get(field):
            setattr(product, field, str(data[field]).strip())
    if "category_id" in data:
        product.category_id = data["category_id"] or None
    for field in ("buy_price", "sell_price", "min_stock"):
        if data.get(field) is not None:
            try:
                setattr(product, field, int(data[field]))
            except (TypeError, ValueError):
                return err(f"{field} harus angka bulat")
    if "ppn_applicable" in data:
        product.ppn_applicable = bool(data["ppn_applicable"])
    db.commit()
    return jsonify({"item": product.to_dict()})


def _list_simple(model):
    db = get_db()
    return jsonify({"items": [r.to_dict() for r in db.query(model).order_by(model.name).all()]})


def _create_simple(model):
    name = (body().get("name") or "").strip()
    if not name:
        return err("Nama wajib diisi")
    db = get_db()
    row = model(name=name, phone=(body().get("phone") or "").strip())
    db.add(row)
    db.commit()
    return jsonify({"item": row.to_dict()}), 201


@api.get("/suppliers")
@require_roles(*ALL_ROLES)
def list_suppliers():
    return _list_simple(Supplier)


@api.post("/suppliers")
@require_roles(*ADMIN_AKUNTAN)
def create_supplier():
    return _create_simple(Supplier)


@api.get("/customers")
@require_roles(*ALL_ROLES)
def list_customers():
    return _list_simple(Customer)


@api.post("/customers")
@require_roles(*ALL_ROLES)
def create_customer():
    return _create_simple(Customer)


# ---------- Transaksi ----------

@api.post("/purchases")
@require_roles(*ADMIN_AKUNTAN)
def create_purchase():
    data = body()
    db = get_db()
    try:
        purchase = record_purchase(
            db, parse_date(data.get("date")), data.get("supplier_id"),
            data.get("items") or [], user_id=current_user().id)
        db.commit()
    except ValueError as exc:
        db.rollback()
        return err(str(exc))
    return jsonify({"item": purchase.to_dict(with_items=True)}), 201


@api.get("/purchases")
@require_roles(*ADMIN_AKUNTAN)
def list_purchases():
    db = get_db()
    items = db.query(Purchase).order_by(Purchase.id.desc()).limit(50).all()
    return jsonify({"items": [p.to_dict() for p in items]})


@api.post("/sales")
@require_roles(*ALL_ROLES)
def create_sale():
    data = body()
    db = get_db()
    try:
        sale = record_sale(db, parse_date(data.get("date")), data.get("customer_id"),
                           data.get("items") or [], user_id=current_user().id)
        db.commit()
    except ValueError as exc:
        db.rollback()
        return err(str(exc))
    return jsonify({"item": sale.to_dict(with_items=True)}), 201


@api.get("/sales")
@require_roles(*ALL_ROLES)
def list_sales():
    db = get_db()
    items = db.query(Sale).order_by(Sale.id.desc()).limit(50).all()
    return jsonify({"items": [s.to_dict() for s in items]})


@api.get("/sales/<int:sid>")
@require_roles(*ALL_ROLES)
def get_sale(sid):
    db = get_db()
    sale = db.get(Sale, sid)
    if sale is None:
        return err("Penjualan tidak ditemukan", 404)
    return jsonify({"item": sale.to_dict(with_items=True)})


# ---------- Laporan & jurnal ----------

@api.get("/reports/laba-rugi")
@require_roles(*ADMIN_AKUNTAN)
def lr():
    return jsonify({"report": report_laba_rugi(get_db())})


@api.get("/reports/neraca")
@require_roles(*ADMIN_AKUNTAN)
def neraca():
    return jsonify({"report": report_neraca(get_db())})


@api.get("/reports/ppn")
@require_roles(*ADMIN_AKUNTAN)
def ppn():
    return jsonify({"report": report_ppn(get_db())})


@api.get("/journals")
@require_roles(*ADMIN_AKUNTAN)
def list_journals():
    db = get_db()
    items = db.query(Journal).order_by(Journal.id.desc()).limit(50).all()
    return jsonify({"items": [j.to_dict() for j in items]})


@api.post("/journals/manual")
@require_roles(*ADMIN_AKUNTAN)
def create_manual_journal():
    """Jurnal manual, mis. beban operasional. Body:
    {date, description, lines:[{account_code, debit, credit}]}"""
    data = body()
    lines_in = data.get("lines") or []
    lines = []
    for line in lines_in:
        code = str(line.get("account_code") or "").strip()
        if code not in CHART:
            return err(f"Kode akun {code} tidak dikenal. Pilihan: {', '.join(CHART)}")
        try:
            debit = int(line.get("debit") or 0)
            credit = int(line.get("credit") or 0)
        except (TypeError, ValueError):
            return err("Debit/kredit harus angka bulat")
        if debit < 0 or credit < 0 or (debit and credit):
            return err("Satu baris jurnal hanya boleh debit ATAU kredit (>= 0)")
        lines.append((code, debit, credit))
    if not lines:
        return err("Jurnal harus punya minimal 1 baris")
    db = get_db()
    try:
        journal = add_journal(db, parse_date(data.get("date")),
                              (data.get("description") or "Jurnal manual").strip(),
                              "manual", None, lines, user_id=current_user().id)
        db.commit()
    except ValueError as exc:
        db.rollback()
        return err(str(exc))
    return jsonify({"item": journal.to_dict()}), 201


# ---------- Export Coretax-ready (CSV) ----------

def _csv_response(filename, header, rows):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    writer.writerows(rows)
    return Response(buf.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


@api.get("/export/transactions.csv")
@require_roles(*ADMIN_AKUNTAN)
def export_transactions():
    """Rekap DPP/PPN penjualan & pembelian — format siap impor/olah untuk Coretax.
    Catatan: ini export CSV, bukan submit langsung ke DJP."""
    db = get_db()
    rows = []
    for s in db.query(Sale).order_by(Sale.invoice_no).all():
        rows.append([s.invoice_no, s.date.strftime("%Y-%m-%d") if s.date else "",
                     s.customer.name if s.customer else "Umum",
                     "Penjualan (PPN Keluaran)", s.subtotal, s.ppn_amount, s.total])
    for p in db.query(Purchase).order_by(Purchase.id).all():
        rows.append([f"PUR-{p.id:04d}", p.date.strftime("%Y-%m-%d") if p.date else "",
                     p.supplier.name if p.supplier else "",
                     "Pembelian (PPN Masukan)", p.subtotal, p.ppn_amount, p.total])
    return _csv_response("transaksi_coretax_ready.csv",
                         ["Nomor Dokumen", "Tanggal", "Nama Lawan Transaksi",
                          "Jenis", "DPP (Rp)", "PPN (Rp)", "Total (Rp)"], rows)


@api.get("/export/ppn.csv")
@require_roles(*ADMIN_AKUNTAN)
def export_ppn():
    r = report_ppn(get_db())
    return _csv_response("rekap_ppn.csv", ["Keterangan", "Jumlah (Rp)"], [
        ["PPN Masukan (kredit pajak)", r["ppn_masukan"]],
        ["PPN Keluaran (pajak terutang)", r["ppn_keluaran"]],
        ["PPN Kurang Bayar", r["kurang_bayar"]],
    ])
