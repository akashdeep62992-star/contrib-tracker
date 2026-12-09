# Open Source Contribution Tracker

A Flask + React app that tracks your open-source contributions on GitHub: pull requests, issues, merge rate and progress toward goals like GSoC or LFX. It also finds beginner-friendly issues in the projects you follow.

**Live demo:** https://contrib-tracker.onrender.com (free tier - first load may take ~30s)

## Features

- **Dashboard**: total PRs, merged PRs, merge rate, average days to merge, a 12-month activity chart, top repositories and a filterable list of every PR and issue you've opened.
- **Only others' repos**: hide contributions to your own repositories so the numbers show real open-source work.
- **Goals**: e.g. "5 merged PRs in `sympy/sympy` by 2027-03-31". Progress updates on every sync.
- **Discover**: track repos and see their open, unassigned issues with a beginner label (`good first issue`, `Easy to Fix`, …).

## Stack

| Layer    | Tech |
|----------|------|
| Backend  | Flask 3, Flask-SQLAlchemy, SQLite, GitHub REST Search API |
| Frontend | React 18, Vite, React Router, Recharts |
| Tests    | pytest (GitHub API is mocked) |

## Running locally

### 1. Backend (port 5000)

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env
python run.py
```

Optional: put a GitHub [personal access token](https://github.com/settings/tokens) in `.env` as `GITHUB_TOKEN`. It needs no scopes and raises the search rate limit.

### 2. Frontend (port 5173)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173, enter your GitHub username, and click **Sync from GitHub**.

### Tests

```bash
cd backend
pytest
```

## Deploying (Render, free tier)

In production the backend and frontend run as **one service**. The `Dockerfile` builds the React app, and Flask serves it alongside the `/api` routes, so there's a single URL and no CORS to configure.

1. Push this repo to GitHub.
2. In [Render](https://render.com): **New → Blueprint**, then pick the repo. `render.yaml` creates the web service. It uses SQLite and syncs from GitHub each time it starts.
3. When prompted, set:
   - `GITHUB_TOKEN`: a GitHub personal access token (no permissions needed).
   - `APP_PASSWORD`: the password required to sync, edit goals or change settings on the live site. Visitors can view the dashboard but can't change anything.
4. Open the URL Render gives you, click **Unlock**, enter the password, then **Sync from GitHub**.

Notes: free Render services sleep after about 15 minutes idle, so the first request after that takes around 30 seconds. Their disk is temporary, so the SQLite data is reset on each restart; contributions come back automatically (`SYNC_ON_START`), but goals and tracked repos do not. To keep those, set `DATABASE_URL` to a Postgres database (e.g. Neon).

| Env var | Purpose |
|---|---|
| `GITHUB_USERNAME` | Account to track |
| `GITHUB_TOKEN` | Raises GitHub API rate limits |
| `APP_PASSWORD` | Protects changes on a public deployment |
| `DATABASE_URL` | Postgres URL (`postgres://…` accepted); defaults to SQLite |

## API

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET/PUT | `/api/settings` | Read/set the tracked GitHub username |
| POST | `/api/sync` | Fetch your PRs and issues from GitHub |
| GET | `/api/contributions?kind=&state=&repo=&external=1` | List contributions |
| GET | `/api/stats?external=1` | Totals, merge rate, monthly activity, top repos |
| GET/POST | `/api/goals` | List / create goals |
| PUT/DELETE | `/api/goals/<id>` | Update / delete a goal |
| GET/POST | `/api/repos` | List / track repos for discovery |
| DELETE | `/api/repos/<id>` | Stop tracking a repo |
| GET | `/api/discover` | Beginner-friendly issues from tracked repos |

## Project structure

```
backend/
  app/
    __init__.py       app factory
    api.py            REST endpoints
    models.py         Contribution, Goal, TrackedRepo, Setting
    github_client.py  GitHub Search API client
    sync.py           GitHub -> database sync
  tests/test_api.py
  run.py
frontend/
  src/
    App.jsx           layout, routing, first-run setup
    api.js            fetch helper
    pages/            Dashboard, Goals, Discover
```

## Roadmap

- [ ] GitHub OAuth login (multi-user)
- [ ] Scheduled background sync
- [ ] Review comments received / given
- [ ] Public shareable profile page
- [ ] Docker + deploy (Render / Vercel) + GitHub Actions CI

## Limitations

GitHub's search API returns at most 1,000 results per query, so very active accounts may not see their oldest contributions.
