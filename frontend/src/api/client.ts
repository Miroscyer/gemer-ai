import axios from "axios";

const apiClient = axios.create({
  baseURL: "/api",
  timeout: 30_000,
  headers: { "Content-Type": "application/json" },
});

// Response interceptor for error handling
apiClient.interceptors.response.use(
  (res) => res,
  (error) => {
    const msg = error.response?.data?.detail || error.message || "Network error";
    console.error(`[API Error] ${msg}`);
    return Promise.reject(error);
  }
);

export default apiClient;
