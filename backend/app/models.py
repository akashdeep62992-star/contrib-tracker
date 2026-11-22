from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def _iso(dt):
    return dt.isoformat() + "Z" if dt else None


class Setting(db.Model):
    """Simple key/value store (username, last sync time)."""

    key = db.Column(db.String(64), primary_key=True)
    value = db.Column(db.String(255))

    @classmethod
    def get(cls, key, default=None):
        row = db.session.get(cls, key)
        return row.value if row else default

    @classmethod
    def set(cls, key, value):
        row = db.session.get(cls, key) or cls(key=key)
        row.value = value
        db.session.add(row)


class Contribution(db.Model):
    """A pull request or issue you authored on GitHub."""

    id = db.Column(db.BigInteger, primary_key=True)  # GitHub's id
    kind = db.Column(db.String(8), nullable=False, index=True)  # "pr" | "issue"
    repo = db.Column(db.String(200), nullable=False, index=True)  # owner/name
    number = db.Column(db.Integer, nullable=False)
    title = db.Column(db.String(500), nullable=False)
    state = db.Column(db.String(10), nullable=False, index=True)  # open | closed | merged
    url = db.Column(db.String(500), nullable=False)
    labels = db.Column(db.String(1000), default="")
    comments = db.Column(db.Integer, default=0)
    external = db.Column(db.Boolean, default=True, index=True)  # not your own repo
    created_at = db.Column(db.DateTime)
    closed_at = db.Column(db.DateTime)
    merged_at = db.Column(db.DateTime)

    def to_dict(self):
        return {
            "id": self.id,
            "kind": self.kind,
            "repo": self.repo,
            "number": self.number,
            "title": self.title,
            "state": self.state,
            "url": self.url,
            "labels": [l for l in (self.labels or "").split(",") if l],
            "comments": self.comments,
            "external": self.external,
            "created_at": _iso(self.created_at),
            "closed_at": _iso(self.closed_at),
            "merged_at": _iso(self.merged_at),
        }


class Goal(db.Model):
    METRICS = ("merged_prs", "prs", "issues")

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    metric = db.Column(db.String(20), nullable=False, default="merged_prs")
    repo = db.Column(db.String(200))  # optional: limit to one repo
    target = db.Column(db.Integer, nullable=False)
    start_date = db.Column(db.Date)
    deadline = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    def to_dict(self, progress=0):
        return {
            "id": self.id,
            "title": self.title,
            "metric": self.metric,
            "repo": self.repo,
            "target": self.target,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "deadline": self.deadline.isoformat() if self.deadline else None,
            "progress": progress,
            "done": progress >= self.target,
        }


class TrackedRepo(db.Model):
    """A repo you want to watch for beginner-friendly issues."""

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(200), unique=True, nullable=False)
    label = db.Column(db.String(100), nullable=False, default="good first issue")

    def to_dict(self):
        return {"id": self.id, "full_name": self.full_name, "label": self.label}
