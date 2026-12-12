import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import client from '../api/client.js';

const KEY = 'hra_auth';
const AuthContext = createContext(null);

export function getToken() {
  try { return JSON.parse(localStorage.getItem(KEY))?.token || null; } catch { return null; }
}

export function AuthProvider({ children }) {
  const [auth, setAuth] = useState(() => {
    try { return JSON.parse(localStorage.getItem(KEY)); } catch { return null; }
  });

  // signIn checks the credentials without entering the app yet (so the login page can play its
  // enter animation); commit stores the session and shows the app. login does both at once.
  const signIn = useCallback(async (username, password) => {
    const { data } = await client.post('/auth/login', { username, password });
    return { token: data.access_token, user: data.user };
  }, []);

  // "Try the demo": a read-only guest session, no password (backend POST /auth/demo).
  const demoSignIn = useCallback(async () => {
    const { data } = await client.post('/auth/demo');
    return { token: data.access_token, user: data.user };
  }, []);

  const commit = useCallback((value) => {
    localStorage.setItem(KEY, JSON.stringify(value));
    setAuth(value);
  }, []);

  const login = useCallback(async (username, password) => commit(await signIn(username, password)), [signIn, commit]);

  const logout = useCallback(() => {
    localStorage.removeItem(KEY);
    setAuth(null);
  }, []);

  // Any 401 from the API (expired or invalid token) logs the user out.
  useEffect(() => {
    const id = client.interceptors.response.use((r) => r, (err) => {
      if (err?.response?.status === 401 && !err.config?.url?.includes('/auth/login')) logout();
      return Promise.reject(err);
    });
    return () => client.interceptors.response.eject(id);
  }, [logout]);

  return <AuthContext.Provider value={{ user: auth?.user, token: auth?.token, isViewer: auth?.user?.role === 'viewer', login, signIn, demoSignIn, commit, logout }}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
