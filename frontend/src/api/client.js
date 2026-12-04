import axios from 'axios';

export const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api';

const client = axios.create({ baseURL: API_BASE, timeout: 20000 });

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
