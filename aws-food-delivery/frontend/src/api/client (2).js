const API_BASE = "/api";

export function getStoredToken() {
  return localStorage.getItem("cloudbite_token") || "";
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem("cloudbite_token", token);
  } else {
    localStorage.removeItem("cloudbite_token");
  }
}

export async function apiRequest(path, options = {}) {
  const token = getStoredToken();
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || `Request failed (${response.status})`);
  }
  return data;
}
