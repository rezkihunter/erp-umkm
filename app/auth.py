"""Autentikasi & otorisasi berbasis role.

Password: PBKDF2-HMAC-SHA256 + salt random (stdlib hashlib, tanpa dependensi
native). Sesi disimpan sebagai cookie Flask bertanda tangan (itsdangerous).
Di produksi WAJIB set SECRET_KEY yang panjang & acak lewat environment.
"""
import hashlib
import hmac
import os
import secrets
from functools import wraps

from flask import jsonify, session

from .database import get_db
from .models import User

ITERATIONS = 260_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt_hex, digest_hex = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations)
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except Exception:
        return False


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    db = get_db()
    user = db.get(User, uid)
    if user is None or not user.is_active:
        return None
    return user


def require_roles(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = current_user()
            if user is None:
                return jsonify({"error": "Belum login"}), 401
            if roles and user.role not in roles:
                return jsonify({"error": "Tidak punya izin untuk aksi ini"}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def secret_key() -> str:
    key = os.environ.get("SECRET_KEY", "")
    if key:
        return key
    return "dev-only-change-me-set-SECRET_KEY-env"
