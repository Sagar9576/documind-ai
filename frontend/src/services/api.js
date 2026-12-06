import axios from 'axios';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

const api = axios.create({
  baseURL: `${API_BASE}/api`,
  timeout: 120000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('documind_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      const path = window.location.pathname;
      if (path !== '/login' && path !== '/register' && path !== '/') {
        localStorage.removeItem('documind_token');
        localStorage.removeItem('documind_user');
        window.dispatchEvent(new Event('documind:unauthorized'));
      }
    }
    return Promise.reject(error);
  }
);

export const extractErrorMessage = (err, fallback = 'Something went wrong. Please try again.') => {
  const detail = err?.response?.data?.detail;
  if (typeof detail === 'string' && detail.trim()) return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((d) => d.msg || String(d)).join('; ');
  }
  if (err?.message) return err.message;
  return fallback;
};

export const authApi = {
  register: (payload) => api.post('/auth/register', payload).then((r) => r.data),
  login: (payload) => api.post('/auth/login', payload).then((r) => r.data),
  me: () => api.get('/auth/me').then((r) => r.data),
  updateSettings: (payload) => api.patch('/auth/settings', payload).then((r) => r.data),
};

export const documentsApi = {
  list: () => api.get('/documents').then((r) => r.data),
  upload: (files, onProgress) => {
    const formData = new FormData();
    files.forEach((file) => formData.append('files', file));
    return api
      .post('/documents/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress: (evt) => {
          if (onProgress && evt.total) {
            onProgress(Math.round((evt.loaded * 100) / evt.total));
          }
        },
      })
      .then((r) => r.data);
  },
  remove: (id) => api.delete(`/documents/${id}`).then((r) => r.data),
};

export const chatApi = {
  ask: (payload) => api.post('/chat', payload).then((r) => r.data),
  history: (sessionId) =>
    api
      .get('/chat/history', { params: sessionId ? { session_id: sessionId } : {} })
      .then((r) => r.data),
  deleteSession: (sessionId) =>
    api.delete(`/chat/history/${sessionId}`).then((r) => r.data),
};

export const systemApi = {
  health: () => api.get('/health').then((r) => r.data),
};

export default api;
