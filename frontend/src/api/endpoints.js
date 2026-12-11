import client, { API_BASE } from './client.js';

/** Drop empty filter values so they are not sent as query params. */
const clean = (params = {}) =>
  Object.fromEntries(Object.entries(params).filter(([, v]) => v !== '' && v !== null && v !== undefined));

const get = (url, params) => client.get(url, { params: clean(params) }).then((r) => r.data);
const post = (url, body) => client.post(url, body ?? {}).then((r) => r.data);
const put = (url, body) => client.put(url, body).then((r) => r.data);
const patch = (url, body) => client.patch(url, body).then((r) => r.data);
const del = (url) => client.delete(url).then((r) => r.data);

export const api = {
  health: () => get('/health'),
  options: () => get('/meta/options'),
  dashboard: () => get('/dashboard/summary'),

  hospitals: {
    list: () => get('/hospitals'),
    capacity: () => get('/hospitals/capacity'),
    overview: (id) => get(`/hospitals/${id}/overview`),
    create: (body) => post('/hospitals', body),
    update: (id, body) => put(`/hospitals/${id}`, body),
  },
  patients: {
    list: (params) => get('/patients', params),
    get: (id) => get(`/patients/${id}`),
    create: (body) => post('/patients', body),
    update: (id, body) => put(`/patients/${id}`, body),
    discharge: (id) => post(`/patients/${id}/discharge`),
    preview: (body) => post('/patients/priority-preview', body),
  },
  beds: {
    list: (params) => get('/beds', params),
    create: (body) => post('/beds', body),
    eligible: (id) => get(`/beds/${id}/eligible-patients`),
    allocate: (id, body) => post(`/beds/${id}/allocate`, body),
    release: (id, body) => post(`/beds/${id}/release`, body),
    setStatus: (id, status) => patch(`/beds/${id}/status`, { status }),
    history: (params) => get('/beds/history', params),
    suggestions: (params) => get('/beds/suggestions', params),
  },
  doctors: {
    list: (params) => get('/doctors', params),
    create: (body) => post('/doctors', body),
    update: (id, body) => put(`/doctors/${id}`, body),
    setStatus: (id, status) => patch(`/doctors/${id}/status`, { status }),
    remove: (id) => del(`/doctors/${id}`),
  },
  nurses: {
    list: (params) => get('/nurses', params),
    create: (body) => post('/nurses', body),
    update: (id, body) => put(`/nurses/${id}`, body),
    setStatus: (id, status) => patch(`/nurses/${id}/status`, { status }),
    remove: (id) => del(`/nurses/${id}`),
  },
  ambulances: {
    list: (params) => get('/ambulances', params),
    create: (body) => post('/ambulances', body),
    update: (id, body) => put(`/ambulances/${id}`, body),
    setStatus: (id, body) => patch(`/ambulances/${id}/status`, body),
    remove: (id) => del(`/ambulances/${id}`),
  },
  resources: {
    list: (params) => get('/resources', params),
    create: (body) => post('/resources', body),
    update: (id, body) => put(`/resources/${id}`, body),
    restock: (id, quantity) => post(`/resources/${id}/restock`, { quantity }),
  },
  requirements: {
    list: (params) => get('/requirements', params),
    create: (body) => post('/requirements', body),
    remove: (id) => del(`/requirements/${id}`),
    allocate: (id, body) => post(`/requirements/${id}/allocate`, body),
    release: (id, body) => post(`/requirements/${id}/release`, body),
  },
  allocations: (params) => get('/allocations', params),
  shortages: () => get('/shortages'),
  alerts: {
    list: (params) => get('/alerts', params),
    counts: () => get('/alerts/counts'),
    scan: () => post('/alerts/scan'),
    create: (body) => post('/alerts', body),
    acknowledge: (id) => post(`/alerts/${id}/acknowledge`),
    resolve: (id, note) => post(`/alerts/${id}/resolve`, { note }),
  },
  coordination: {
    needing: () => get('/coordination/patients-needing-support'),
    patient: (id) => get(`/coordination/patients/${id}`),
    search: (params) => get('/coordination/search', params),
    recommendations: (params) => get('/coordination/recommendations', params),
    save: (body) => post('/coordination/recommendations', body),
    decide: (id, body) => patch(`/coordination/recommendations/${id}`, body),
    transfer: (body) => post('/coordination/transfer', body),
  },
  users: {
    list: () => get('/auth/users'),
    create: (body) => post('/auth/users', body),
    resetPassword: (id, newPassword) => post(`/auth/users/${id}/reset-password`, { new_password: newPassword }),
    remove: (id) => del(`/auth/users/${id}`),
    activity: (params) => get('/auth/activity', params),
    changeMyPassword: (current, next) => post('/auth/change-password', { current_password: current, new_password: next }),
  },
  reports: { summary: () => get('/reports/summary') },
  exportUrl: (dataset) => {
    let token = '';
    try { token = JSON.parse(localStorage.getItem('hra_auth'))?.token || ''; } catch { /* ignore */ }
    return `${API_BASE}/reports/export/${dataset}?token=${encodeURIComponent(token)}`;
  },
  prediction: () => get('/prediction'),
  predictionReal: () => get('/prediction/real'),
  predictionLive: () => get('/prediction/live'),
  research: () => get('/prediction/research'),
};
