import logging
import os
import threading
from datetime import datetime, timezone

from flask import Flask, abort, send_from_directory

from .api import bp
from .config import Config
from .github_client import GitHubClient
from .models import Setting, db
from .sync import sync_contributions

log = logging.getLogger(__name__)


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


def sync_now(app):
    """Fetch the configured user's contributions. Errors are logged, never raised."""
    with app.app_context():
        username = Setting.get("username") or app.config.get("GITHUB_USERNAME", "")
        if not username:
            return
        try:
            client = app.config.get("GITHUB_CLIENT") or GitHubClient(app.config.get("GITHUB_TOKEN"))
            count = sync_contributions(client, username)
            Setting.set("last_synced", datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"))
            db.session.commit()
            log.info("Startup sync: %d contributions for %s", count, username)
        except Exception:
            db.session.rollback()
            log.exception("Startup sync failed")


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

    if app.config.get("SYNC_ON_START"):
        # Run in the background so the server starts answering right away.
        threading.Thread(target=sync_now, args=(app,), daemon=True).start()

    return app
