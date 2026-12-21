"""Dementia App backend: Flask application factory."""
import logging

from backend import core_path  # noqa: F401  (puts ./core on sys.path before anything imports it)
from flask import Flask, send_from_directory

from backend.config import Config
from backend.middleware import init_middleware
from backend.routes import api
from backend.services import Services


def create_app(config=None, **service_overrides):
    """Build the app. ``service_overrides`` lets tests inject fake face trackers / voice analyser."""
    config = config or Config
    app = Flask(__name__, static_folder=str(config.FRONTEND_DIR / "static"), static_url_path="/static")
    app.config.from_object(config)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    app.extensions["crat"] = Services(config, **service_overrides)

    init_middleware(app)
    app.register_blueprint(api)

    @app.get("/")
    def index():
        return send_from_directory(str(config.FRONTEND_DIR), "index.html")

    return app
