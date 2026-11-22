import { useCallback, useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, formatDate } from "../api.js";

const STATE_LABEL = { open: "Open", closed: "Closed", merged: "Merged" };

function Stat({ label, value, hint }) {
  return (
    <div className="card stat">
      <div className="stat-value">{value ?? "—"}</div>
      <div className="stat-label">{label}</div>
      {hint && <div className="muted small">{hint}</div>}
    </div>
  );
}

export default function Dashboard({ settings, setSettings }) {
  const [external, setExternal] = useState(true);
  const [kind, setKind] = useState("");
  const [state, setState] = useState("");
  const [stats, setStats] = useState(null);
  const [items, setItems] = useState([]);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    const params = new URLSearchParams();
    if (external) params.set("external", "1");
    if (kind) params.set("kind", kind);
    if (state) params.set("state", state);
    try {
      const [s, list] = await Promise.all([
        api.get(`/stats${external ? "?external=1" : ""}`),
        api.get(`/contributions?${params}`),
      ]);
      setStats(s);
      setItems(list);
    } catch (e) {
      setError(e.message);
    }
  }, [external, kind, state]);

  useEffect(() => {
    load();
  }, [load]);

  async function sync() {
    setSyncing(true);
    setError("");
    try {
      const res = await api.post("/sync");
      setSettings({ ...settings, last_synced: res.last_synced });
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setSyncing(false);
    }
  }

  const t = stats?.totals;

  return (
    <>
      <section className="toolbar">
        <div>
          <h1>Your contributions</h1>
          <p className="muted small">
            {settings.last_synced ? `Last synced ${new Date(settings.last_synced).toLocaleString()}` : "Not synced yet"}
            {!settings.has_token && " · No GITHUB_TOKEN set, so the GitHub API rate limit is low"}
          </p>
        </div>
        <div className="row">
          <label className="check">
            <input type="checkbox" checked={external} onChange={(e) => setExternal(e.target.checked)} />
            Only others' repos
          </label>
          <button onClick={sync} disabled={syncing}>{syncing ? "Syncing…" : "Sync from GitHub"}</button>
        </div>
      </section>

      {error && <p className="error card">{error}</p>}

      {!settings.last_synced && !syncing && (
        <p className="card">Click <b>Sync from GitHub</b> to fetch your pull requests and issues.</p>
      )}

      <section className="stats">
        <Stat label="Pull requests" value={t?.prs} hint={t ? `${t.open_prs} open` : null} />
        <Stat label="Merged" value={t?.merged} hint={stats?.merge_rate != null ? `${stats.merge_rate}% merge rate` : null} />
        <Stat label="Issues opened" value={t?.issues} />
        <Stat label="Repositories" value={t?.repos} />
        <Stat label="Avg. days to merge" value={stats?.avg_days_to_merge} />
      </section>

      <section className="grid-2">
        <div className="card">
          <h3>Last 12 months</h3>
          <div className="chart">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={stats?.by_month || []} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#8884" vertical={false} />
                <XAxis dataKey="month" tickFormatter={(m) => m.slice(5)} fontSize={12} stroke="#888" />
                <YAxis allowDecimals={false} fontSize={12} stroke="#888" />
                <Tooltip contentStyle={{ background: "var(--surface)", border: "1px solid var(--border)" }} />
                <Legend />
                <Bar dataKey="opened" name="PRs opened" fill="#2f81f7" radius={[3, 3, 0, 0]} />
                <Bar dataKey="merged" name="PRs merged" fill="#8957e5" radius={[3, 3, 0, 0]} />
                <Bar dataKey="issues" name="Issues" fill="#3fb950" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <h3>Top repositories</h3>
          {stats?.top_repos?.length ? (
            <ul className="repo-list">
              {stats.top_repos.map((r) => (
                <li key={r.repo}>
                  <a href={`https://github.com/${r.repo}`} target="_blank" rel="noreferrer">{r.repo}</a>
                  <span className="muted small">
                    {r.merged}/{r.prs} PRs merged · {r.issues} issues
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">Nothing yet.</p>
          )}
        </div>
      </section>

      <section className="card">
        <div className="toolbar">
          <h3>Pull requests & issues ({items.length})</h3>
          <div className="row">
            <select value={kind} onChange={(e) => setKind(e.target.value)}>
              <option value="">All types</option>
              <option value="pr">Pull requests</option>
              <option value="issue">Issues</option>
            </select>
            <select value={state} onChange={(e) => setState(e.target.value)}>
              <option value="">All states</option>
              <option value="open">Open</option>
              <option value="merged">Merged</option>
              <option value="closed">Closed</option>
            </select>
          </div>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Title</th>
                <th>Repository</th>
                <th>Status</th>
                <th>Opened</th>
              </tr>
            </thead>
            <tbody>
              {items.map((c) => (
                <tr key={c.id}>
                  <td>
                    <span className="kind">{c.kind === "pr" ? "PR" : "Issue"}</span>{" "}
                    <a href={c.url} target="_blank" rel="noreferrer">{c.title}</a>{" "}
                    <span className="muted">#{c.number}</span>
                  </td>
                  <td className="nowrap">{c.repo}</td>
                  <td><span className={`badge ${c.state}`}>{STATE_LABEL[c.state]}</span></td>
                  <td className="nowrap">{formatDate(c.created_at)}</td>
                </tr>
              ))}
              {!items.length && (
                <tr>
                  <td colSpan={4} className="muted">No contributions match these filters.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
