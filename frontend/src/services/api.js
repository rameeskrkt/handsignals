const API_BASE = "/api";

let sessionToken = null;

export function setSessionToken(token) {
  sessionToken = token;
}

export function getSessionToken() {
  return sessionToken;
}

async function request(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (sessionToken) {
    headers["X-AirPilot-Token"] = sessionToken;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body.detail) detail = body.detail;
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  getSession: () => request("/session"),
  getHealth: () => request("/health"),
  getStatus: () => request("/status"),
  startControl: () => request("/control/start", { method: "POST" }),
  stopControl: () => request("/control/stop", { method: "POST" }),
  emergencyStop: () => request("/control/emergency-stop", { method: "POST" }),
  setMode: (mode) =>
    request("/mode", { method: "POST", body: JSON.stringify({ mode }) }),

  getSettings: () => request("/settings"),
  updateSettings: (payload) =>
    request("/settings", { method: "PATCH", body: JSON.stringify(payload) }),
  resetSettings: () => request("/settings/reset", { method: "POST" }),

  getCalibration: () => request("/calibration"),
  updateCalibration: (payload) =>
    request("/calibration", { method: "PATCH", body: JSON.stringify(payload) }),
  sampleCalibration: (corner) =>
    request(`/calibration/sample/${corner}`, { method: "POST" }),

  getMappings: () => request("/mappings"),
  createMapping: (payload) =>
    request("/mappings", { method: "POST", body: JSON.stringify(payload) }),
  updateMapping: (id, payload) =>
    request(`/mappings/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteMapping: (id) => request(`/mappings/${id}`, { method: "DELETE" }),
  resetMappings: () => request("/mappings/reset", { method: "POST" }),

  getHistory: (limit = 100) => request(`/history?limit=${limit}`),
  clearHistory: () => request("/history", { method: "DELETE" }),

  toggleEyeTracking: (enabled) =>
    request("/modules/eye-tracking", {
      method: "POST",
      body: JSON.stringify({ enabled }),
    }),
  toggleVoiceControl: (enabled) =>
    request("/modules/voice-control", {
      method: "POST",
      body: JSON.stringify({ enabled }),
    }),

  enrollOwnerFace: () => request("/face-lock/enroll", { method: "POST" }),
  toggleFaceLock: (enabled) =>
    request("/face-lock/toggle", {
      method: "POST",
      body: JSON.stringify({ enabled }),
    }),
  clearOwnerFace: () => request("/face-lock", { method: "DELETE" }),
};

export const VIDEO_STREAM_URL = "/api/video/stream";
