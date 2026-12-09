import os

from dotenv import load_dotenv

load_dotenv()

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def database_url():
    url = os.getenv("DATABASE_URL", "sqlite:///tracker.db")
    # Hosts like Render/Heroku hand out postgres:// URLs; SQLAlchemy needs the driver name.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


class Config:
    SQLALCHEMY_DATABASE_URI = database_url()
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    GITHUB_USERNAME = os.getenv("GITHUB_USERNAME", "").strip()
    GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
    # When set, every change (sync, goals, repos, settings) requires this password.
    APP_PASSWORD = os.getenv("APP_PASSWORD", "")
    # Fetch contributions from GitHub when the app starts, so a fresh database
    # (e.g. SQLite on a host with a temporary disk) is filled automatically.
    SYNC_ON_START = os.getenv("SYNC_ON_START", "").lower() in ("1", "true", "yes")
    # Built React app; served by Flask in production when it exists.
    FRONTEND_DIST = os.getenv("FRONTEND_DIST", os.path.join(BACKEND_DIR, "..", "frontend", "dist"))
