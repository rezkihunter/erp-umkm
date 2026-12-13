import os
import sys
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest

from app import create_app
from app.database import Base, get_db, init_db
from app.seed import seed_data


@pytest.fixture()
def app_client(tmp_path):
    db_path = tmp_path / "test.db"
    init_db(f"sqlite:///{db_path}")
    from app import database as _database
    Base.metadata.drop_all(bind=_database.engine)
    app = create_app({"TESTING": True, "SECRET_KEY": "test-secret"})
    Base.metadata.create_all(bind=_database.engine)
    db = get_db()
    seed_data(db)
    from app import database as _db
    _db.SessionLocal.remove()
    with app.test_client() as client:
        yield client


def login(client, username="admin", password="admin123"):
    return client.post("/api/login", json={"username": username, "password": password})


@pytest.fixture()
def admin_client(app_client):
    login(app_client, "admin", "admin123")
    return app_client


@pytest.fixture()
def kasir_client(app_client):
    login(app_client, "kasir", "kasir123")
    return app_client


def product_by_sku(client, sku):
    items = client.get(f"/api/products?q={sku}").get_json()["items"]
    match = [p for p in items if p["sku"] == sku]
    assert match, f"produk {sku} tidak ditemukan"
    return match[0]
