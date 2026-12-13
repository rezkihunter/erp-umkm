"""Test integrasi: alur nyata login -> jual -> stok & jurnal -> laporan."""
from conftest import login, product_by_sku


def test_requires_login(app_client):
    assert app_client.get("/api/products").status_code == 401
    assert app_client.get("/api/reports/neraca").status_code == 401


def test_login_wrong_password(app_client):
    assert login(app_client, "admin", "salah").status_code == 401


def test_login_ok_and_me(admin_client):
    me = admin_client.get("/api/me")
    assert me.status_code == 200
    assert me.get_json()["user"]["role"] == "admin"


def test_kasir_cannot_open_reports(kasir_client):
    assert kasir_client.get("/api/reports/laba-rugi").status_code == 403
    assert kasir_client.get("/api/reports/neraca").status_code == 403
    assert kasir_client.get("/api/export/ppn.csv").status_code == 403


def test_kasir_can_sell(kasir_client):
    mie = product_by_sku(kasir_client, "SNK-001")
    resp = kasir_client.post("/api/sales", json={"items": [{"product_id": mie["id"], "qty": 2}]})
    assert resp.status_code == 201, resp.get_json()
    sale = resp.get_json()["item"]
    # Mie: harga jual 3500, PPN 11% -> 385 per pcs
    assert sale["subtotal"] == 7000
    assert sale["ppn_amount"] == 770
    assert sale["total"] == 7770


def test_sale_reduces_stock_and_journal_balanced(admin_client):
    mie = product_by_sku(admin_client, "SNK-001")
    stock_before = mie["stock"]
    resp = admin_client.post("/api/sales", json={"items": [{"product_id": mie["id"], "qty": 3}]})
    assert resp.status_code == 201

    after = product_by_sku(admin_client, "SNK-001")
    assert after["stock"] == stock_before - 3

    journals = admin_client.get("/api/journals").get_json()["items"]
    sale_journals = [j for j in journals if j["source_type"] == "sale"]
    assert sale_journals
    for j in sale_journals:
        assert j["total_debit"] == j["total_credit"], f"jurnal #{j['id']} tidak balance"
    hpp_lines = [l for j in sale_journals for l in j["lines"] if l["account_code"] == "501"]
    assert hpp_lines and hpp_lines[0]["debit"] == 3 * 2800


def test_sale_insufficient_stock_rejected(admin_client):
    mie = product_by_sku(admin_client, "SNK-001")
    resp = admin_client.post("/api/sales",
                             json={"items": [{"product_id": mie["id"], "qty": 999999}]})
    assert resp.status_code == 400
    # Stok tidak berubah
    assert product_by_sku(admin_client, "SNK-001")["stock"] == mie["stock"]


def test_non_ppn_product_no_tax(admin_client):
    biskuit = product_by_sku(admin_client, "SNK-002")  # ppn_applicable=False
    resp = admin_client.post("/api/sales", json={"items": [{"product_id": biskuit["id"], "qty": 1}]})
    assert resp.status_code == 201
    sale = resp.get_json()["item"]
    assert sale["ppn_amount"] == 0
    assert sale["total"] == sale["subtotal"] == 24000


def test_purchase_increases_stock(admin_client):
    teh = product_by_sku(admin_client, "MIN-002")
    suppliers = admin_client.get("/api/suppliers").get_json()["items"]
    resp = admin_client.post("/api/purchases", json={
        "supplier_id": suppliers[0]["id"],
        "items": [{"product_id": teh["id"], "qty": 12}],
    })
    assert resp.status_code == 201, resp.get_json()
    purchase = resp.get_json()["item"]
    # Teh DPP 3400 * 12 = 40800; PPN 4488; total 45288
    assert purchase["subtotal"] == 40800
    assert purchase["ppn_amount"] == 4488
    assert purchase["total"] == 45288
    assert product_by_sku(admin_client, "MIN-002")["stock"] == teh["stock"] + 12


def test_neraca_balanced(admin_client):
    neraca = admin_client.get("/api/reports/neraca").get_json()["report"]
    assert neraca["balanced"] is True, neraca
    assert neraca["difference"] == 0


def test_all_journals_balanced(admin_client):
    journals = admin_client.get("/api/journals").get_json()["items"]
    assert journals
    for j in journals:
        assert j["balanced"], j


def test_manual_journal_must_balance(admin_client):
    bad = admin_client.post("/api/journals/manual", json={
        "description": "Beban tidak balance",
        "lines": [{"account_code": "502", "debit": 1000, "credit": 0}],
    })
    assert bad.status_code == 400

    good = admin_client.post("/api/journals/manual", json={
        "description": "Bayar listrik",
        "lines": [{"account_code": "502", "debit": 150000, "credit": 0},
                  {"account_code": "101", "debit": 0, "credit": 150000}],
    })
    assert good.status_code == 201, good.get_json()
    assert good.get_json()["item"]["balanced"] is True


def test_manual_journal_unknown_account_rejected(admin_client):
    resp = admin_client.post("/api/journals/manual", json={
        "description": "Akun ngawur",
        "lines": [{"account_code": "999", "debit": 100, "credit": 0},
                  {"account_code": "101", "debit": 0, "credit": 100}],
    })
    assert resp.status_code == 400


def test_export_transactions_csv(admin_client):
    resp = admin_client.get("/api/export/transactions.csv")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "Nomor Dokumen" in body
    assert "INV-" in body


def test_create_product_and_duplicate_sku(admin_client):
    payload = {"sku": "BARU-001", "name": "Produk Baru", "buy_price": 1000,
               "sell_price": 1500, "stock": 10}
    assert admin_client.post("/api/products", json=payload).status_code == 201
    assert admin_client.post("/api/products", json=payload).status_code == 409


def test_dashboard_shape(admin_client):
    data = admin_client.get("/api/dashboard").get_json()
    for key in ("sales_today", "sales_month", "kas", "inventory_value",
                "low_stock", "recent_sales", "chart_7d"):
        assert key in data
    assert len(data["chart_7d"]) == 7


def test_change_password(admin_client):
    bad = admin_client.post("/api/change-password", json={
        "current_password": "salah", "new_password": "password-baru-123"})
    assert bad.status_code == 401
    short = admin_client.post("/api/change-password", json={
        "current_password": "admin123", "new_password": "pendek"})
    assert short.status_code == 400
    ok = admin_client.post("/api/change-password", json={
        "current_password": "admin123", "new_password": "password-baru-123"})
    assert ok.status_code == 200
    admin_client.post("/api/logout")
    assert login(admin_client, "admin", "password-baru-123").status_code == 200


def test_admin_can_create_user(kasir_client, admin_client):
    # Kasir tidak boleh membuat user (kedua fixture berbagi client yang sama,
    # jadi login ulang eksplisit per tahap)
    login(kasir_client, "kasir", "kasir123")
    assert kasir_client.post("/api/users", json={
        "username": "orang-lain", "password": "password123", "role": "kasir"}).status_code == 403
    login(admin_client, "admin", "admin123")
    resp = admin_client.post("/api/users", json={
        "username": "kasir2", "password": "password123", "role": "kasir"})
    assert resp.status_code == 201, resp.get_json()
    assert login(admin_client, "kasir2", "password123").status_code == 200
    login(admin_client, "admin", "admin123")  # kembali jadi admin untuk cek duplikat
    dup = admin_client.post("/api/users", json={
        "username": "kasir2", "password": "password123", "role": "kasir"})
    assert dup.status_code == 409
