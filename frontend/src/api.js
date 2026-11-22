const PASSWORD_KEY = "contrib-tracker-password";

export function getPassword() {
  try {
    return localStorage.getItem(PASSWORD_KEY) || "";
  } catch {
    return "";
  }
}

export function setPassword(value) {
  try {
    if (value) localStorage.setItem(PASSWORD_KEY, value);
    else localStorage.removeItem(PASSWORD_KEY);
  } catch {
    // storage unavailable (private mode); the password just won't be remembered
  }
}

async function request(path, { method = "GET", body } = {}) {
  const headers = {};
  if (body) headers["Content-Type"] = "application/json";
  const password = getPassword();
  if (password && method !== "GET") headers["X-App-Password"] = password;

  const res = await fetch(`/api${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    // Non-JSON response, e.g. the backend is down and the dev proxy returned an error page.
  }
  if (res.status === 401) {
    throw new Error("Admin password required. Click Unlock at the top of the page.");
  }
  if (!res.ok) {
    throw new Error(data?.error || `Request failed (${res.status}). Is the Flask server running?`);
  }
  return data;
}

export const api = {
  get: (path) => request(path),
  post: (path, body) => request(path, { method: "POST", body }),
  put: (path, body) => request(path, { method: "PUT", body }),
  del: (path) => request(path, { method: "DELETE" }),
};

export function formatDate(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}
