"""Konfigurasi database SQLAlchemy.

Default memakai SQLite (tanpa server terpisah, cocok untuk Termux/VPS kecil).
Untuk produksi lebih besar, set DATABASE_URL ke PostgreSQL/MySQL, mis.:
  DATABASE_URL=postgresql+psycopg://user:pass@host/dbname
"""
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, scoped_session, sessionmaker

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def default_db_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if url:
        return url
    path = os.path.join(BASE_DIR, "erp_umkm.db")
    return f"sqlite:///{path}"


engine = None
SessionLocal = None
Base = declarative_base()


def init_db(url: str | None = None):
    global engine, SessionLocal
    url = url or default_db_url()
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    engine = create_engine(url, connect_args=connect_args, future=True)
    SessionLocal = scoped_session(
        sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    )
    return engine


def get_db():
    if SessionLocal is None:
        init_db()
    return SessionLocal()
