import pytest

from app import create_app
from app.github_client import GitHubError


def make_item(id, repo, number, state="open", merged_at=None, is_pr=True, created="2026-01-10T00:00:00Z"):
    item = {
        "id": id,
        "repository_url": f"https://api.github.com/repos/{repo}",
        "number": number,
        "title": f"Item {number}",
        "state": state,
        "html_url": f"https://github.com/{repo}/pull/{number}",
        "labels": [{"name": "bug"}],
        "comments": 2,
        "created_at": created,
        "closed_at": merged_at,
    }
    if is_pr:
        item["pull_request"] = {"merged_at": merged_at}
    return item


class FakeClient:
    def __init__(self):
        self.queries = []
        self.fail_for = set()

    def search_issues(self, query, max_items=1000):
        self.queries.append(query)
        if any(repo in query for repo in self.fail_for):
            raise GitHubError("GitHub API error 422: Validation Failed")
        if "type:pr" in query:
            return [
                make_item(1, "sympy/sympy", 100, "closed", "2026-01-14T00:00:00Z"),
                make_item(2, "sympy/sympy", 101, "open"),
                make_item(3, "pypa/hatch", 5, "closed"),
                make_item(4, "octocat/my-project", 1, "closed", "2026-01-10T12:00:00Z"),
            ]
        if "type:issue" in query:
            return [make_item(10, "sympy/sympy", 200, is_pr=False)]
        if "is:issue is:open" in query:
            return [make_item(50, "sympy/sympy", 300, is_pr=False)]
        return []


@pytest.fixture
def client():
    fake = FakeClient()
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "GITHUB_USERNAME": "",
            "GITHUB_CLIENT": fake,
            "APP_PASSWORD": "",
            "FRONTEND_DIST": "/nonexistent",
        }
    )
    with app.test_client() as c:
        c.fake = fake
        yield c


def setup_user(client):
    assert client.put("/api/settings", json={"username": "octocat"}).status_code == 200
    assert client.post("/api/sync").status_code == 200


def test_sync_requires_username(client):
    resp = client.post("/api/sync")
    assert resp.status_code == 400


def test_invalid_username_rejected(client):
    assert client.put("/api/settings", json={"username": "bad name!"}).status_code == 400


def test_sync_and_list(client):
    setup_user(client)
    data = client.get("/api/contributions").get_json()
    assert len(data) == 5
    states = {c["number"]: c["state"] for c in data if c["kind"] == "pr"}
    assert states == {100: "merged", 101: "open", 5: "closed", 1: "merged"}
    assert "author:octocat type:pr" in client.fake.queries

    external = client.get("/api/contributions?external=1").get_json()
    assert all(c["repo"] != "octocat/my-project" for c in external)
    assert len(external) == 4


def test_resync_does_not_duplicate(client):
    setup_user(client)
    client.post("/api/sync")
    assert len(client.get("/api/contributions").get_json()) == 5


def test_stats(client):
    setup_user(client)
    s = client.get("/api/stats?external=1").get_json()
    assert s["totals"] == {"prs": 3, "merged": 1, "open_prs": 1, "issues": 1, "repos": 2}
    assert s["merge_rate"] == 50.0
    assert s["avg_days_to_merge"] == 4.0
    assert s["top_repos"][0]["repo"] == "sympy/sympy"
    assert len(s["by_month"]) == 12


def test_goal_progress(client):
    setup_user(client)
    resp = client.post(
        "/api/goals",
        json={"title": "SymPy PRs", "metric": "merged_prs", "repo": "SymPy/sympy", "target": 2},
    )
    assert resp.status_code == 201
    goal = resp.get_json()
    assert goal["progress"] == 1 and goal["done"] is False

    resp = client.put(f"/api/goals/{goal['id']}", json={"target": 1})
    assert resp.get_json()["done"] is True

    # deadline before the merge -> no progress
    resp = client.put(f"/api/goals/{goal['id']}", json={"deadline": "2026-01-13"})
    assert resp.get_json()["progress"] == 0

    assert client.delete(f"/api/goals/{goal['id']}").status_code == 204
    assert client.get("/api/goals").get_json() == []


def test_goal_validation(client):
    assert client.post("/api/goals", json={"title": "x"}).status_code == 400
    assert client.post("/api/goals", json={"title": "x", "target": 1, "metric": "stars"}).status_code == 400
    assert client.post("/api/goals", json={"title": "x", "target": 1, "deadline": "soon"}).status_code == 400


def test_repos_and_discover(client):
    assert client.post("/api/repos", json={"full_name": "not a repo"}).status_code == 400
    resp = client.post("/api/repos", json={"full_name": "sympy/sympy", "label": "Easy to Fix"})
    assert resp.status_code == 201
    assert client.post("/api/repos", json={"full_name": "SYMPY/sympy"}).status_code == 409
    client.post("/api/repos", json={"full_name": "broken/repo"})
    client.fake.fail_for.add("broken/repo")

    data = client.get("/api/discover").get_json()
    assert [i["number"] for i in data["issues"]] == [300]
    assert data["errors"][0]["repo"] == "broken/repo"
    assert any('label:"Easy to Fix"' in q for q in client.fake.queries)

    repo_id = resp.get_json()["id"]
    assert client.delete(f"/api/repos/{repo_id}").status_code == 204


def test_password_protects_changes():
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "GITHUB_CLIENT": FakeClient(),
            "APP_PASSWORD": "s3cret",
            "FRONTEND_DIST": "/nonexistent",
        }
    )
    c = app.test_client()
    assert c.get("/api/settings").get_json()["auth_required"] is True
    assert c.get("/api/goals").status_code == 200  # reads stay public
    assert c.post("/api/sync").status_code == 401
    assert c.post("/api/auth/check", headers={"X-App-Password": "wrong"}).status_code == 401
    assert c.post("/api/auth/check", headers={"X-App-Password": "s3cret"}).status_code == 200
    resp = c.put("/api/settings", json={"username": "octocat"}, headers={"X-App-Password": "s3cret"})
    assert resp.status_code == 200


def test_serves_built_frontend(tmp_path):
    (tmp_path / "index.html").write_text("<div id=root></div>")
    (tmp_path / "app.js").write_text("console.log(1)")
    app = create_app(
        {"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "FRONTEND_DIST": str(tmp_path)}
    )
    c = app.test_client()
    assert b"root" in c.get("/").data
    assert b"console" in c.get("/app.js").data
    assert b"root" in c.get("/goals").data  # client-side route falls back to index.html
    assert c.get("/api/nope").status_code == 404
    assert c.get("/api/settings").status_code == 200


def test_database_url_normalized(monkeypatch):
    from app import config

    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@host/db")
    assert config.database_url() == "postgresql+psycopg://u:p@host/db"


def test_changing_username_clears_data(client):
    setup_user(client)
    client.put("/api/settings", json={"username": "someone-else"})
    assert client.get("/api/contributions").get_json() == []


def test_sync_on_start_fills_empty_database():
    import threading

    from app.models import Contribution, Setting

    fake = FakeClient()
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SQLALCHEMY_ENGINE_OPTIONS": {"poolclass": __import__("sqlalchemy").pool.StaticPool, "connect_args": {"check_same_thread": False}},
            "GITHUB_USERNAME": "octocat",
            "GITHUB_CLIENT": fake,
            "SYNC_ON_START": True,
        }
    )
    for t in threading.enumerate():
        if t is not threading.current_thread() and t.daemon:
            t.join(timeout=5)
    with app.app_context():
        assert Contribution.query.count() > 0
        assert Setting.get("last_synced")


def test_sync_on_start_logs_github_errors():
    from app import sync_now
    from app.models import Contribution

    class Broken:
        def search_issues(self, query, max_items=1000):
            raise GitHubError("GitHub API error 403: rate limited")

    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "GITHUB_USERNAME": "octocat",
            "GITHUB_CLIENT": Broken(),
        }
    )
    sync_now(app)  # must not raise
    with app.app_context():
        assert Contribution.query.count() == 0
