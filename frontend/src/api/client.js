import axios from "axios";

function resolveApiBaseUrl() {
  const raw = (
    import.meta.env.VITE_API_BASE_URL ||
    import.meta.env.VITE_API_URL ||
    "/api/v1"
  ).trim();
  const cleaned = raw.replace(/\/+$/, "");
  if (cleaned === "/api/v1" || cleaned.endsWith("/api/v1")) {
    return cleaned;
  }
  return `${cleaned}/api/v1`;
}

const API_BASE = resolveApiBaseUrl();

const api = axios.create({
  baseURL: API_BASE,
  headers: {
    "Content-Type": "application/json",
  },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("gc_access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    if (error.response?.status === 401 && !original._retry) {
      const refreshToken = localStorage.getItem("gc_refresh_token");
      if (refreshToken) {
        original._retry = true;
        try {
          const res = await axios.post(`${API_BASE}/auth/refresh`, {
            refresh_token: refreshToken,
          });
          localStorage.setItem("gc_access_token", res.data.access_token);
          localStorage.setItem("gc_refresh_token", res.data.refresh_token);
          original.headers.Authorization = `Bearer ${res.data.access_token}`;
          return api(original);
        } catch {
          localStorage.removeItem("gc_access_token");
          localStorage.removeItem("gc_refresh_token");
        }
      }
    }
    return Promise.reject(error);
  }
);

export default api;
