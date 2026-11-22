import { useCallback, useEffect, useState } from "react";
import { api, formatDate } from "../api.js";

export default function Discover() {
  const [repos, setRepos] = useState([]);
  const [fullName, setFullName] = useState("");
  const [label, setLabel] = useState("good first issue");
  const [result, setResult] = useState({ issues: [], errors: [] });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const loadIssues = useCallback(async () => {
    setLoading(true);
    try {
      setResult(await api.get("/discover"));
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    api.get("/repos").then((r) => {
      setRepos(r);
      if (r.length) loadIssues();
    }).catch((e) => setError(e.message));
  }, [loadIssues]);

  async function add(e) {
    e.preventDefault();
    setError("");
    try {
      const repo = await api.post("/repos", { full_name: fullName.trim(), label: label.trim() });
      setRepos([...repos, repo].sort((a, b) => a.full_name.localeCompare(b.full_name)));
      setFullName("");
      loadIssues();
    } catch (err) {
      setError(err.message);
    }
  }

  async function remove(id) {
    try {
      await api.del(`/repos/${id}`);
      setRepos(repos.filter((r) => r.id !== id));
      loadIssues();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <>
      <h1>Discover issues</h1>
      <p className="muted">
        Watch the projects you want to contribute to. Projects name their beginner label differently. For example,
        SymPy uses <code>Easy to Fix</code>.
      </p>

      <form className="card row wrap" onSubmit={add}>
        <input value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="owner/repo, e.g. sympy/sympy" required />
        <input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="Label" required />
        <button type="submit">Track repo</button>
      </form>

      {repos.length > 0 && (
        <div className="chips">
          {repos.map((r) => (
            <span key={r.id} className="chip">
              {r.full_name} · <i>{r.label}</i>
              <button className="ghost" onClick={() => remove(r.id)} aria-label={`Stop tracking ${r.full_name}`}>×</button>
            </span>
          ))}
          <button className="ghost" onClick={loadIssues} disabled={loading}>{loading ? "Loading…" : "Refresh"}</button>
        </div>
      )}

      {error && <p className="error card">{error}</p>}
      {result.errors.map((e) => (
        <p key={e.repo} className="error card">{e.repo}: {e.error}</p>
      ))}

      <section className="card">
        <h3>Open, unassigned issues ({result.issues.length})</h3>
        {!repos.length && <p className="muted">Track a repo to see beginner-friendly issues here.</p>}
        <ul className="issue-list">
          {result.issues.map((i) => (
            <li key={i.id}>
              <a href={i.url} target="_blank" rel="noreferrer">{i.title}</a>
              <div className="muted small">
                {i.repo}#{i.number} · opened {formatDate(i.created_at)} · {i.comments} comments
                {i.comments > 3 && " · may already be taken, so check the thread"}
              </div>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
