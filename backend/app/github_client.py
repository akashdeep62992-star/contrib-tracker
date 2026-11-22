import requests

API = "https://api.github.com"


class GitHubError(Exception):
    pass


class GitHubClient:
    def __init__(self, token=None, session=None):
        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "contrib-tracker",
            }
        )
        if token:
            self.session.headers["Authorization"] = f"Bearer {token}"

    def search_issues(self, query, max_items=1000):
        """Run a GitHub issue/PR search and return up to max_items results."""
        items, page = [], 1
        per_page = min(100, max_items)
        while len(items) < max_items:
            resp = self.session.get(
                f"{API}/search/issues",
                params={"q": query, "per_page": per_page, "page": page, "sort": "created", "order": "desc"},
                timeout=20,
            )
            if resp.status_code != 200:
                try:
                    message = resp.json().get("message", resp.text)
                except ValueError:
                    message = resp.text
                raise GitHubError(f"GitHub API error {resp.status_code}: {message}")
            batch = resp.json().get("items", [])
            items.extend(batch)
            if len(batch) < per_page:
                break
            page += 1
        return items[:max_items]
