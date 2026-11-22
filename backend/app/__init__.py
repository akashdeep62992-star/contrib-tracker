import os

from flask import Flask, abort, send_from_directory

from .api import bp
from .config import Config
from .models import db


def register_frontend(app):
    """Serve the built React app (frontend/dist) with a fallback to index.html for client-side routes."""
    dist = os.path.abspath(app.config["FRONTEND_DIST"])
    if not os.path.isfile(os.path.join(dist, "index.html")):
        return  # dev mode: Vite serves the frontend

    @app.get("/", defaults={"path": ""})
    @app.get("/<path:path>")
    def frontend(path):
        if path.startswith("api/"):
            abort(404)
        if path and os.path.isfile(os.path.join(dist, path)):
            return send_from_directory(dist, path)
        return send_from_directory(dist, "index.html")


def create_app(overrides=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if overrides:
        app.config.update(overrides)

    os.makedirs(app.instance_path, exist_ok=True)
    db.init_app(app)
    app.register_blueprint(bp)
    register_frontend(app)

    with app.app_context():
        db.create_all()

    return app
