import { useEffect, useState } from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import { api, getPassword, setPassword } from "./api.js";
import Dashboard from "./pages/Dashboard.jsx";
import Goals from "./pages/Goals.jsx";
import Discover from "./pages/Discover.jsx";

function UsernameForm({ onSaved, initial = "" }) {
  const [username, setUsername] = useState(initial);
  const [error, setError] = useState("");

  async function submit(e) {
    e.preventDefault();
    setError("");
    try {
      onSaved(await api.put("/settings", { username }));
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <form className="card setup" onSubmit={submit}>
      <h2>Which GitHub account should I track?</h2>
      <div className="row">
        <input value={username} onChange={(e) => setUsername(e.target.value)} placeholder="GitHub username" required />
        <button type="submit">Save</button>
      </div>
      {error && <p className="error">{error}</p>}
    </form>
  );
}

function Unlock() {
  const [unlocked, setUnlocked] = useState(() => Boolean(getPassword()));
  const [open, setOpen] = useState(false);
  const [value, setValue] = useState("");
  const [error, setError] = useState("");

  async function submit(e) {
    e.preventDefault();
    setPassword(value);
    try {
      await api.post("/auth/check");
      setUnlocked(true);
      setOpen(false);
      setValue("");
      setError("");
    } catch {
      setPassword("");
      setError("Wrong password");
    }
  }

  function lock() {
    setPassword("");
    setUnlocked(false);
  }

  if (unlocked) return <button className="ghost" onClick={lock}>Lock</button>;
  if (!open) return <button className="ghost" onClick={() => setOpen(true)}>Unlock</button>;
  return (
    <form className="row" onSubmit={submit}>
      <input type="password" value={value} onChange={(e) => setValue(e.target.value)} placeholder="Admin password" autoFocus required />
      <button type="submit">Unlock</button>
      {error && <span className="error small">{error}</span>}
    </form>
  );
}

export default function App() {
  const [settings, setSettings] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/settings").then(setSettings).catch((e) => setError(e.message));
  }, []);

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="logo">⑂</span> Contribution Tracker
          {settings?.username && <span className="muted"> · @{settings.username}</span>}
        </div>
        <nav>
          <NavLink to="/" end>Dashboard</NavLink>
          <NavLink to="/goals">Goals</NavLink>
          <NavLink to="/discover">Discover</NavLink>
          {settings?.auth_required && <Unlock />}
        </nav>
      </header>

      <main>
        {error && <p className="error card">{error}</p>}
        {settings && !settings.username && <UsernameForm onSaved={setSettings} />}
        {settings?.username && (
          <Routes>
            <Route path="/" element={<Dashboard settings={settings} setSettings={setSettings} />} />
            <Route path="/goals" element={<Goals />} />
            <Route path="/discover" element={<Discover />} />
          </Routes>
        )}
      </main>
    </div>
  );
}
