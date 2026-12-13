"""ERP UMKM Indonesia — aplikasi Flask (backend JSON API + static frontend)."""
import os

from flask import Flask, jsonify, send_from_directory

from . import database
from .auth import secret_key
from .database import Base


def create_app(config=None):
    app = Flask(__name__)
    app.config["SECRET_KEY"] = secret_key()
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    if os.environ.get("COOKIE_SECURE") == "1":  # set 1 bila di belakang HTTPS
        app.config["SESSION_COOKIE_SECURE"] = True
    if config:
        app.config.update(config)

    if not database.engine:
        database.init_db(app.config.get("DATABASE_URL"))
    Base.metadata.create_all(bind=database.engine)

    from .api import api
    app.register_blueprint(api)

    static_dir = os.path.join(os.path.dirname(__file__), "static")

    @app.get("/")
    def index():
        return send_from_directory(static_dir, "index.html")

    @app.get("/static/<path:filename>")
    def static_files(filename):
        return send_from_directory(static_dir, filename)

    @app.teardown_appcontext
    def shutdown_session(exc=None):
        if database.SessionLocal is not None:
            database.SessionLocal.remove()

    @app.errorhandler(404)
    def not_found(_e):
        if app.request.path.startswith("/api/"):
            return jsonify({"error": "Endpoint tidak ditemukan"}), 404
        return send_from_directory(static_dir, "index.html")

    @app.errorhandler(500)
    def server_error(exc):
        app.logger.exception(exc)
        return jsonify({"error": "Terjadi kesalahan di server"}), 500

    return app
