const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

export function getToken() {
  return localStorage.getItem('bio_token');
}

export function setToken(token) {
  if (token) localStorage.setItem('bio_token', token);
  else localStorage.removeItem('bio_token');
}

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  const token = getToken();
  if (token) headers['Authorization'] = `Bearer ${token}`;

  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }

  const res = await fetch(`${BASE_URL}${path}`, { ...options, headers });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Request failed');
  }
  return res.json();
}

export const api = {
  login: (email, password) =>
    request('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  register: (email, password, display_name) =>
    request('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password, display_name }),
    }),

  listProjects: () => request('/api/v1/projects'),

  createProject: (payload) =>
    request('/api/v1/projects', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listObservations: (projectId, { page = 1, limit = 50, search = '' } = {}) => {
    const params = new URLSearchParams({ page, limit });
    if (search) params.set('search', search);
    return request(`/api/v1/projects/${projectId}/observations?${params}`);
  },

  getObservationsGeoJSON: (projectId, bbox = null) => {
    const query = bbox ? `?bbox=${bbox}` : '';
    return request(`/api/v1/projects/${projectId}/observations/geojson${query}`);
  },

  createObservation: (projectId, payload) =>
    request(`/api/v1/projects/${projectId}/observations`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  uploadPhoto: (projectId, obsId, fileBlob, filename = 'photo.jpg') => {
    const formData = new FormData();
    formData.append('file', fileBlob, filename);
    return request(`/api/v1/projects/${projectId}/observations/${obsId}/photos`, {
      method: 'POST',
      body: formData,
    });
  },
};
