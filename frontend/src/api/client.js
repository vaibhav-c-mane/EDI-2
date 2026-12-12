import axios from 'axios';

export const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api';

const client = axios.create({ baseURL: API_BASE, timeout: 20000 });

// Read-only calculations a viewer (demo guest) may still run; the backend allows the same list.
const VIEWER_SAFE_POSTS = ['/patients/priority-preview', '/auth/demo', '/auth/login'];

// Attach the login token (stored by AuthContext) to every request. Viewer / demo sessions never
// send a change: it is stopped here, and the backend refuses it too (403) as a second guard.
client.interceptors.request.use((config) => {
  let auth = null;
  try { auth = JSON.parse(localStorage.getItem('hra_auth')); } catch { /* not logged in */ }
  if (auth?.token) config.headers.Authorization = `Bearer ${auth.token}`;
  const method = (config.method || 'get').toLowerCase();
  if (auth?.user?.role === 'viewer' && !['get', 'head', 'options'].includes(method)
      && !VIEWER_SAFE_POSTS.some((p) => (config.url || '').endsWith(p))) {
    const err = new Error('Demo mode is view-only, so changes are turned off. Everything else works.');
    err.viewOnly = true;
    return Promise.reject(err);
  }
  return config;
});

/** Turn any Axios / FastAPI error into one readable sentence. */
export function errorMessage(err) {
  if (err?.response) {
    const detail = err.response.data?.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((e) => `${(e.loc || []).filter((p) => p !== 'body' && p !== 'query').join('.')}: ${e.msg}`)
        .join('; ');
    }
    return `Request failed with status ${err.response.status}.`;
  }
  if (err?.request) {
    return `Cannot reach the backend at ${API_BASE}. Check that uvicorn is running on port 8000.`;
  }
  return err?.message || 'Unexpected error.';
}

export default client;
