import { createContext, useContext, useEffect, useState } from "react";
import { apiRequest, getStoredToken, setStoredToken } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [backendMeta, setBackendMeta] = useState({
    storage_backend: "local",
    notifier_backend: "local",
    aws_region: "us-east-1",
    realtime_sync: "sse",
  });

  useEffect(() => {
    apiRequest("/health")
      .then((data) =>
        setBackendMeta({
          storage_backend: data.storage_backend || "local",
          notifier_backend: data.notifier_backend || "local",
          aws_region: data.aws_region || "us-east-1",
          realtime_sync: data.realtime_sync || "sse",
        })
      )
      .catch(() => {});

    const token = getStoredToken();
    if (!token) {
      setLoading(false);
      return;
    }

    apiRequest("/auth/me")
      .then((data) => setUser(data.user))
      .catch(() => {
        setStoredToken("");
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  async function login(email, password) {
    const data = await apiRequest("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setStoredToken(data.token);
    setUser(data.user);
    return data.user;
  }

  async function register(payload) {
    const data = await apiRequest("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setStoredToken(data.token);
    setUser(data.user);
    return data.user;
  }

  function logout() {
    setStoredToken("");
    setUser(null);
  }

  return (
    <AuthContext.Provider
      value={{ user, loading, backendMeta, login, register, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
