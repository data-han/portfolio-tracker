import axios from "axios";

const BASE = import.meta.env.VITE_API_URL || "";

const api = axios.create({ baseURL: BASE, timeout: 15000 });

export const getSummary = () => api.get("/portfolio/summary").then((r) => r.data);
export const getPositions = () => api.get("/portfolio/positions").then((r) => r.data);
export const getHistory = (days = 90) =>
  api.get("/portfolio/history", { params: { days } }).then((r) => r.data);
export const getEarnings = () => api.get("/portfolio/earnings").then((r) => r.data);
export const triggerSync = () => api.post("/portfolio/sync").then((r) => r.data);
export const getHealth = () => api.get("/health").then((r) => r.data);
export const getFxRates = () => api.get("/portfolio/fx").then((r) => r.data);
export const getInsights = () => api.get("/portfolio/insights").then((r) => r.data);
