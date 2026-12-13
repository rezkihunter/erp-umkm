"""Entry point server.

Lokal/Termux:  python3 run.py        (buka http://localhost:8000)
VPS produksi : di belakang HTTPS, atau set HOST/PORT sesuai kebutuhan.
Saat start pertama, data demo dibuat otomatis bila database kosong.
"""
import os

from app import create_app
from app import database as _db
from app.seed import seed_data

app = create_app()


def ensure_seeded():
    # engine dibuat di dalam create_app(); ambil dari modul, jangan dari
    # import snapshot (nilai None saat import).
    from app.database import Base
    Base.metadata.create_all(bind=_db.engine)
    db = _db.get_db()
    try:
        seed_data(db)
    finally:
        _db.SessionLocal.remove()


if __name__ == "__main__":
    ensure_seeded()
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    debug = os.environ.get("FLASK_DEBUG") == "1"
    if debug:
        app.run(host=host, port=port, debug=True)
    else:
        from waitress import serve
        print(f"ERP UMKM jalan di http://{host}:{port}  (login demo: admin/admin123)")
        serve(app, host=host, port=port)
