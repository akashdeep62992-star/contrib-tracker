import { useEffect, useState } from "react";
import { api, formatDate } from "../api.js";

const METRIC_LABEL = { merged_prs: "merged PRs", prs: "PRs opened", issues: "issues opened" };
const EMPTY = { title: "", metric: "merged_prs", target: 5, repo: "", start_date: "", deadline: "" };

export default function Goals() {
  const [goals, setGoals] = useState([]);
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/goals").then(setGoals).catch((e) => setError(e.message));
  }, []);

  const set = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  async function create(e) {
    e.preventDefault();
    setError("");
    try {
      const goal = await api.post("/goals", { ...form, target: Number(form.target) });
      setGoals([...goals, goal]);
      setForm(EMPTY);
    } catch (err) {
      setError(err.message);
    }
  }

  async function remove(id) {
    try {
      await api.del(`/goals/${id}`);
      setGoals(goals.filter((g) => g.id !== id));
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <>
      <h1>Goals</h1>
      <p className="muted">Set targets like "5 merged PRs in sympy/sympy before the GSoC deadline". Progress updates every time you sync.</p>

      <form className="card form-grid" onSubmit={create}>
        <label>Goal name<input value={form.title} onChange={set("title")} placeholder="GSoC warm-up" required /></label>
        <label>
          Count
          <select value={form.metric} onChange={set("metric")}>
            <option value="merged_prs">Merged PRs</option>
            <option value="prs">PRs opened</option>
            <option value="issues">Issues opened</option>
          </select>
        </label>
        <label>Target<input type="number" min="1" value={form.target} onChange={set("target")} required /></label>
        <label>Repository (optional)<input value={form.repo} onChange={set("repo")} placeholder="sympy/sympy" /></label>
        <label>From (optional)<input type="date" value={form.start_date} onChange={set("start_date")} /></label>
        <label>Deadline (optional)<input type="date" value={form.deadline} onChange={set("deadline")} /></label>
        <div className="form-actions"><button type="submit">Add goal</button></div>
      </form>

      {error && <p className="error card">{error}</p>}

      <section className="goal-list">
        {goals.map((g) => {
          const pct = Math.min(100, Math.round((g.progress / g.target) * 100));
          return (
            <div key={g.id} className={`card goal ${g.done ? "done" : ""}`}>
              <div className="toolbar">
                <h3>{g.done ? "✓ " : ""}{g.title}</h3>
                <button className="ghost" onClick={() => remove(g.id)} aria-label={`Delete ${g.title}`}>Delete</button>
              </div>
              <p className="muted small">
                {g.target} {METRIC_LABEL[g.metric]}
                {g.repo ? ` in ${g.repo}` : ""}
                {g.start_date ? ` from ${formatDate(g.start_date)}` : ""}
                {g.deadline ? ` by ${formatDate(g.deadline)}` : ""}
              </p>
              <div className="progress" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
                <div style={{ width: `${pct}%` }} />
              </div>
              <p className="small">{g.progress} / {g.target} ({pct}%)</p>
            </div>
          );
        })}
        {!goals.length && <p className="muted">No goals yet.</p>}
      </section>
    </>
  );
}
