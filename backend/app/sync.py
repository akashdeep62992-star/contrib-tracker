from datetime import datetime

from .models import Contribution, db


def parse_dt(value):
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)


def repo_from_url(repository_url):
    # "https://api.github.com/repos/owner/name" -> "owner/name"
    return "/".join(repository_url.rstrip("/").split("/")[-2:])


def sync_contributions(client, username):
    """Fetch all PRs and issues authored by `username` and upsert them. Returns count."""
    count = 0
    for kind in ("pr", "issue"):
        for item in client.search_issues(f"author:{username} type:{kind}"):
            repo = repo_from_url(item["repository_url"])
            pr_info = item.get("pull_request") or {}
            merged_at = parse_dt(pr_info.get("merged_at"))
            if merged_at:
                state = "merged"
            else:
                state = item["state"]  # "open" | "closed"

            c = db.session.get(Contribution, item["id"]) or Contribution(id=item["id"])
            c.kind = kind
            c.repo = repo
            c.number = item["number"]
            c.title = item["title"][:500]
            c.state = state
            c.url = item["html_url"]
            c.labels = ",".join(l["name"] for l in item.get("labels", []))[:1000]
            c.comments = item.get("comments", 0)
            c.external = repo.split("/")[0].lower() != username.lower()
            c.created_at = parse_dt(item.get("created_at"))
            c.closed_at = parse_dt(item.get("closed_at"))
            c.merged_at = merged_at
            db.session.add(c)
            count += 1
    db.session.commit()
    return count
