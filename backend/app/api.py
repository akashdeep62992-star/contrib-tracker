import hmac
import re
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import func

from .github_client import GitHubClient, GitHubError
from .models import Contribution, Goal, Setting, TrackedRepo, db
from .sync import parse_dt, sync_contributions

bp = Blueprint("api", __name__, url_prefix="/api")

USERNAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
REPO_RE = re.compile(r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$")


# ---------- helpers ----------

def get_client():
    return current_app.config.get("GITHUB_CLIENT") or GitHubClient(current_app.config.get("GITHUB_TOKEN"))


def get_username():
    return Setting.get("username") or current_app.config.get("GITHUB_USERNAME", "")


def error(message, code=400):
    return jsonify({"error": message}), code


def body():
    return request.get_json(silent=True) or {}


def parse_date(value, field):
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be a date like 2026-03-31")


def password_ok():
    expected = current_app.config.get("APP_PASSWORD")
    if not expected:
        return True
    given = request.headers.get("X-App-Password", "")
    return hmac.compare_digest(given.encode(), expected.encode())


@bp.before_request
def require_password_for_changes():
    if request.method not in ("GET", "HEAD", "OPTIONS") and not password_ok():
        return error("Admin password required", 401)


@bp.post("/auth/check")
def auth_check():
    return jsonify({"ok": True})  # reaching here means the password was accepted


@bp.errorhandler(GitHubError)
def handle_github_error(e):
    return error(str(e), 502)


@bp.errorhandler(ValueError)
def handle_value_error(e):
    return error(str(e), 400)


# ---------- settings & sync ----------

@bp.get("/settings")
def get_settings():
    return jsonify(
        {
            "username": get_username(),
            "has_token": bool(current_app.config.get("GITHUB_TOKEN")),
            "last_synced": Setting.get("last_synced"),
            "auth_required": bool(current_app.config.get("APP_PASSWORD")),
        }
    )


@bp.put("/settings")
def update_settings():
    username = str(body().get("username", "")).strip()
    if not USERNAME_RE.match(username):
        return error("Invalid GitHub username")
    if username.lower() != get_username().lower():
        Contribution.query.delete()  # data belonged to another user
        Setting.set("last_synced", None)
    Setting.set("username", username)
    db.session.commit()
    return get_settings()


@bp.post("/sync")
def sync():
    username = get_username()
    if not username:
        return error("Set your GitHub username first")
    count = sync_contributions(get_client(), username)
    Setting.set("last_synced", datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"))
    db.session.commit()
    return jsonify({"synced": count, "last_synced": Setting.get("last_synced")})


# ---------- contributions & stats ----------

@bp.get("/contributions")
def list_contributions():
    q = Contribution.query
    for field in ("kind", "state", "repo"):
        if value := request.args.get(field):
            q = q.filter(getattr(Contribution, field) == value)
    if request.args.get("external") == "1":
        q = q.filter(Contribution.external.is_(True))
    return jsonify([c.to_dict() for c in q.order_by(Contribution.created_at.desc()).all()])


def last_n_months(n=12, today=None):
    today = today or date.today()
    y, m, out = today.year, today.month, []
    for _ in range(n):
        out.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return list(reversed(out))


@bp.get("/stats")
def stats():
    q = Contribution.query
    if request.args.get("external") == "1":
        q = q.filter(Contribution.external.is_(True))
    items = q.all()

    prs = [c for c in items if c.kind == "pr"]
    issues = [c for c in items if c.kind == "issue"]
    merged = [c for c in prs if c.state == "merged"]
    closed_unmerged = [c for c in prs if c.state == "closed"]
    decided = len(merged) + len(closed_unmerged)
    merge_days = [
        (c.merged_at - c.created_at).total_seconds() / 86400 for c in merged if c.merged_at and c.created_at
    ]

    months = {k: {"month": k, "opened": 0, "merged": 0, "issues": 0} for k in last_n_months()}
    for c in prs:
        if c.created_at and (k := c.created_at.strftime("%Y-%m")) in months:
            months[k]["opened"] += 1
    for c in merged:
        if c.merged_at and (k := c.merged_at.strftime("%Y-%m")) in months:
            months[k]["merged"] += 1
    for c in issues:
        if c.created_at and (k := c.created_at.strftime("%Y-%m")) in months:
            months[k]["issues"] += 1

    repos = defaultdict(lambda: {"prs": 0, "merged": 0, "issues": 0})
    for c in items:
        r = repos[c.repo]
        if c.kind == "pr":
            r["prs"] += 1
            r["merged"] += c.state == "merged"
        else:
            r["issues"] += 1
    top_repos = sorted(
        ({"repo": name, **v} for name, v in repos.items()),
        key=lambda r: (r["merged"], r["prs"], r["issues"]),
        reverse=True,
    )[:10]

    return jsonify(
        {
            "totals": {
                "prs": len(prs),
                "merged": len(merged),
                "open_prs": sum(c.state == "open" for c in prs),
                "issues": len(issues),
                "repos": len(repos),
            },
            "merge_rate": round(len(merged) / decided * 100, 1) if decided else None,
            "avg_days_to_merge": round(sum(merge_days) / len(merge_days), 1) if merge_days else None,
            "by_month": list(months.values()),
            "top_repos": top_repos,
        }
    )


# ---------- goals ----------

def goal_progress(goal):
    q = Contribution.query
    if goal.metric == "issues":
        q, col = q.filter(Contribution.kind == "issue"), Contribution.created_at
    elif goal.metric == "prs":
        q, col = q.filter(Contribution.kind == "pr"), Contribution.created_at
    else:
        q = q.filter(Contribution.kind == "pr", Contribution.state == "merged")
        col = Contribution.merged_at
    if goal.repo:
        q = q.filter(func.lower(Contribution.repo) == goal.repo.lower())
    if goal.start_date:
        q = q.filter(col >= datetime.combine(goal.start_date, time.min))
    if goal.deadline:
        q = q.filter(col < datetime.combine(goal.deadline + timedelta(days=1), time.min))
    return q.count()


def apply_goal_fields(goal, data):
    if "title" in data:
        title = str(data["title"]).strip()
        if not title:
            raise ValueError("title is required")
        goal.title = title[:200]
    if "metric" in data:
        if data["metric"] not in Goal.METRICS:
            raise ValueError(f"metric must be one of {', '.join(Goal.METRICS)}")
        goal.metric = data["metric"]
    if "target" in data:
        try:
            target = int(data["target"])
        except (TypeError, ValueError):
            raise ValueError("target must be a number")
        if target < 1:
            raise ValueError("target must be at least 1")
        goal.target = target
    if "repo" in data:
        repo = (data["repo"] or "").strip()
        if repo and not REPO_RE.match(repo):
            raise ValueError("repo must look like owner/name")
        goal.repo = repo or None
    if "start_date" in data:
        goal.start_date = parse_date(data["start_date"], "start_date")
    if "deadline" in data:
        goal.deadline = parse_date(data["deadline"], "deadline")


@bp.get("/goals")
def list_goals():
    return jsonify([g.to_dict(goal_progress(g)) for g in Goal.query.order_by(Goal.id).all()])


@bp.post("/goals")
def create_goal():
    data = body()
    if not data.get("title") or not data.get("target"):
        return error("title and target are required")
    goal = Goal()
    apply_goal_fields(goal, data)
    db.session.add(goal)
    db.session.commit()
    return jsonify(goal.to_dict(goal_progress(goal))), 201


@bp.put("/goals/<int:goal_id>")
def update_goal(goal_id):
    goal = db.session.get(Goal, goal_id)
    if not goal:
        return error("Goal not found", 404)
    apply_goal_fields(goal, body())
    db.session.commit()
    return jsonify(goal.to_dict(goal_progress(goal)))


@bp.delete("/goals/<int:goal_id>")
def delete_goal(goal_id):
    goal = db.session.get(Goal, goal_id)
    if not goal:
        return error("Goal not found", 404)
    db.session.delete(goal)
    db.session.commit()
    return "", 204


# ---------- tracked repos & discovery ----------

@bp.get("/repos")
def list_repos():
    return jsonify([r.to_dict() for r in TrackedRepo.query.order_by(TrackedRepo.full_name).all()])


@bp.post("/repos")
def add_repo():
    data = body()
    full_name = str(data.get("full_name", "")).strip()
    label = str(data.get("label") or "good first issue").strip()[:100]
    if not REPO_RE.match(full_name):
        return error("Repo must look like owner/name")
    if '"' in label:
        return error("Label cannot contain quotes")
    if TrackedRepo.query.filter(func.lower(TrackedRepo.full_name) == full_name.lower()).first():
        return error("Repo is already tracked", 409)
    repo = TrackedRepo(full_name=full_name, label=label)
    db.session.add(repo)
    db.session.commit()
    return jsonify(repo.to_dict()), 201


@bp.delete("/repos/<int:repo_id>")
def delete_repo(repo_id):
    repo = db.session.get(TrackedRepo, repo_id)
    if not repo:
        return error("Repo not found", 404)
    db.session.delete(repo)
    db.session.commit()
    return "", 204


@bp.get("/discover")
def discover():
    client = get_client()
    issues, errors = [], []
    for repo in TrackedRepo.query.order_by(TrackedRepo.full_name).all():
        query = f'repo:{repo.full_name} is:issue is:open no:assignee label:"{repo.label}"'
        try:
            found = client.search_issues(query, max_items=20)
        except GitHubError as e:
            errors.append({"repo": repo.full_name, "error": str(e)})
            continue
        for item in found:
            issues.append(
                {
                    "id": item["id"],
                    "repo": repo.full_name,
                    "number": item["number"],
                    "title": item["title"],
                    "url": item["html_url"],
                    "comments": item.get("comments", 0),
                    "labels": [l["name"] for l in item.get("labels", [])],
                    "created_at": item.get("created_at"),
                }
            )
    issues.sort(key=lambda i: parse_dt(i["created_at"]) or datetime.min, reverse=True)
    return jsonify({"issues": issues, "errors": errors})
