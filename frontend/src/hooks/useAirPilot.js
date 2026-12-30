import { useCallback, useEffect, useRef, useState } from "react";
import { api, setSessionToken } from "../services/api";

const IS_LOCAL_HOST =
  typeof window !== "undefined" &&
  (window.location.hostname === "localhost" ||
    window.location.hostname === "127.0.0.1");

const MODE_LABELS = {
  mouse: "Mouse Control Mode",
  media: "Media Control Mode",
  presentation: "Presentation Mode",
  custom: "Custom Gesture Mode",
  practice: "Gesture Practice Mode",
};

const DEFAULT_SETTINGS = {
  sensitivity: 1.35,
  smoothing: 0.45,
  confidence_threshold: 0.65,
  pinch_threshold: 0.36,
  cooldown_ms: 550,
  hold_duration_ms: 1000,
  click_method: "dual_hand",
  dwell_ms: 1000,
  camera_index: 0,
  mirror_camera: true,
  natural_scroll: true,
  active_region_left: 0.14,
  active_region_right: 0.86,
  active_region_top: 0.14,
  active_region_bottom: 0.84,
  scroll_speed: 40,
  low_light_threshold: 52,
  show_landmarks: true,
  show_active_region: true,
  eye_tracking_enabled: false,
  voice_control_enabled: false,
  face_lock_enabled: false,
  face_lock_threshold: 0.363,
};

const DEFAULT_CALIBRATION = {
  min_x: 0.14,
  max_x: 0.86,
  min_y: 0.14,
  max_y: 0.84,
  pinch_baseline: 0.36,
  hand_scale: 1.0,
};

const INITIAL_STATUS = {
  control_active: false,
  mode: "mouse",
  mode_label: "Mouse Control Mode",
  gesture: "none",
  last_action: "none",
  confidence: 0,
  hand_detected: false,
  handedness: "Unknown",
  is_dragging: false,
  pinch_distance: 1,
  hold_progress: 0,
  finger_states: [false, false, false, false, false],
  fps: 0,
  camera_connected: false,
  camera_error: null,
  tracker_ready: false,
  tracker_mode: "unavailable",
  tracker_error: null,
  low_light: false,
  brightness: 0,
  screen_size:
    typeof window !== "undefined"
      ? [window.screen.width || 1920, window.screen.height || 1080]
      : [1920, 1080],
  cursor: [960, 540],
  hotkey_active: false,
  emergency_triggered: false,
  eye_tracking: { enabled: false, available: false, message: "Disabled" },
  voice_control: { enabled: false, available: false, message: "Disabled" },
  face_lock: {
    enabled: false,
    available: false,
    enrolled: false,
    verified: true,
    state: "disabled",
    score: 0,
  },
  landmarks: [],
};

export function useAirPilot() {
  const [status, setStatus] = useState(INITIAL_STATUS);
  const [backendConnected, setBackendConnected] = useState(false);
  // Remote deployments (Vercel) immediately use browser camera to avoid broken /api & /ws requests.
  // Localhost uses the shared Python OpenCV backend to prevent opening the webcam twice.
  const [cameraMode, setCameraMode] = useState(
    IS_LOCAL_HOST ? "backend" : "browser"
  );
  const [settings, setSettings] = useState(
    IS_LOCAL_HOST ? null : DEFAULT_SETTINGS
  );
  const [calibration, setCalibration] = useState(
    IS_LOCAL_HOST ? null : DEFAULT_CALIBRATION
  );
  const [mappings, setMappings] = useState([]);
  const [gestureOptions, setGestureOptions] = useState([]);
  const [actionOptions, setActionOptions] = useState([]);
  const [history, setHistory] = useState([]);
  const [toast, setToast] = useState(null);
  const wsRef = useRef(null);
  const reconnectRef = useRef(null);
  const lastBrowserGestureRef = useRef({ gesture: "none", at: 0 });
  const modeRef = useRef("mouse");

  useEffect(() => {
    modeRef.current = status.mode;
  }, [status.mode]);

  const notify = useCallback((message, type = "info") => {
    setToast({ message, type, id: Date.now() });
    setTimeout(() => {
      setToast((prev) => (prev && Date.now() - prev.id >= 2900 ? null : prev));
    }, 3000);
  }, []);

  const refreshData = useCallback(async () => {
    if (!IS_LOCAL_HOST) return;
    try {
      const [ses, setRes, calRes, mapRes, histRes] = await Promise.all([
        api.getSession(),
        api.getSettings(),
        api.getCalibration(),
        api.getMappings(),
        api.getHistory(60),
      ]);
      setSessionToken(ses.token);
      setSettings(setRes);
      setCalibration(calRes);
      setMappings(mapRes.mappings || []);
      setGestureOptions(mapRes.gestures || ses.gestures || []);
      setActionOptions(mapRes.actions || ses.actions || []);
      setHistory(histRes.logs || []);
      setBackendConnected(true);
      setCameraMode("backend");
    } catch {
      setBackendConnected(false);
    }
  }, []);

  const refreshHistory = useCallback(async () => {
    if (!IS_LOCAL_HOST) return;
    try {
      const histRes = await api.getHistory(120);
      setHistory(histRes.logs || []);
    } catch {
      // ignore transient error
    }
  }, []);

  useEffect(() => {
    if (!IS_LOCAL_HOST) return undefined;
    refreshData();
    const historyTimer = setInterval(refreshHistory, 2500);
    return () => clearInterval(historyTimer);
  }, [refreshData, refreshHistory]);

  useEffect(() => {
    if (!IS_LOCAL_HOST) return undefined;
    let alive = true;

    const connect = () => {
      if (!alive) return;
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const wsUrl = `${protocol}//${window.location.host}/ws/status`;
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        if (alive) {
          setBackendConnected(true);
          setCameraMode("backend");
        }
      };

      ws.onmessage = (event) => {
        if (!alive) return;
        try {
          const payload = JSON.parse(event.data);
          setStatus(payload);
          setBackendConnected(true);
        } catch {
          // ignore malformed frame
        }
      };

      ws.onclose = () => {
        if (!alive) return;
        setBackendConnected(false);
        reconnectRef.current = setTimeout(connect, 1800);
      };

      ws.onerror = () => {
        ws.close();
      };
    };

    connect();
    return () => {
      alive = false;
      if (reconnectRef.current) clearTimeout(reconnectRef.current);
      if (wsRef.current) wsRef.current.close();
    };
  }, []);

  const onBrowserTelemetry = useCallback((patch) => {
    setStatus((prev) => ({
      ...prev,
      ...patch,
    }));

    if (patch.gesture && patch.gesture !== "none") {
      const now = Date.now();
      const prev = lastBrowserGestureRef.current;
      if (prev.gesture !== patch.gesture || now - prev.at > 1500) {
        lastBrowserGestureRef.current = { gesture: patch.gesture, at: now };
        setHistory((list) =>
          [
            {
              id: now,
              gesture: patch.gesture,
              action: `detected:${patch.gesture}`,
              mode: modeRef.current,
              confidence: patch.confidence ?? 0,
              executed: false,
              details: "Browser camera preview (no OS action)",
              timestamp: new Date().toISOString(),
            },
            ...list,
          ].slice(0, 60)
        );
      }
    }
  }, []);

  const enableBrowserCamera = useCallback(() => {
    setCameraMode("browser");
    setSettings((prev) => prev || DEFAULT_SETTINGS);
    setCalibration((prev) => prev || DEFAULT_CALIBRATION);
    notify("Browser camera mode enabled.", "info");
  }, [notify]);

  const actions = {
    startControl: async () => {
      if (!backendConnected) {
        notify(
          "OS mouse control requires the local Python backend (run npm run dev). Browser camera preview is live.",
          "info"
        );
        return;
      }
      try {
        const res = await api.startControl();
        setStatus(res);
        notify("Laptop gesture control enabled.", "success");
        refreshHistory();
      } catch (e) {
        notify(e.message, "error");
      }
    },
    stopControl: async () => {
      if (!backendConnected) {
        setStatus((prev) => ({ ...prev, control_active: false }));
        return;
      }
      try {
        const res = await api.stopControl();
        setStatus(res);
        notify("Gesture control stopped.", "info");
        refreshHistory();
      } catch (e) {
        notify(e.message, "error");
      }
    },
    emergencyStop: async () => {
      if (!backendConnected) {
        setStatus((prev) => ({
          ...prev,
          control_active: false,
          emergency_triggered: true,
        }));
        notify("Emergency stop acknowledged.", "error");
        return;
      }
      try {
        const res = await api.emergencyStop();
        setStatus(res);
        notify("EMERGENCY STOP engaged. All buttons released.", "error");
        refreshHistory();
      } catch (e) {
        notify(e.message, "error");
      }
    },
    setMode: async (mode) => {
      if (!backendConnected) {
        setStatus((prev) => ({
          ...prev,
          mode,
          mode_label: MODE_LABELS[mode] || mode,
        }));
        notify(`Switched to ${MODE_LABELS[mode] || mode} (Preview)`, "info");
        return;
      }
      try {
        const res = await api.setMode(mode);
        setStatus(res);
        notify(`Switched to ${res.mode_label}`, "success");
        refreshHistory();
      } catch (e) {
        notify(e.message, "error");
      }
    },
    updateSettings: async (patch) => {
      if (!backendConnected) {
        setSettings((prev) => ({ ...(prev || DEFAULT_SETTINGS), ...patch }));
        return null;
      }
      try {
        const next = await api.updateSettings(patch);
        setSettings(next);
        return next;
      } catch (e) {
        notify(e.message, "error");
        return null;
      }
    },
    resetSettings: async () => {
      if (!backendConnected) {
        setSettings(DEFAULT_SETTINGS);
        notify("Settings reset to defaults.", "info");
        return;
      }
      try {
        const next = await api.resetSettings();
        setSettings(next);
        notify("Settings reset to defaults.", "info");
      } catch (e) {
        notify(e.message, "error");
      }
    },
    updateCalibration: async (patch) => {
      if (!backendConnected) {
        setCalibration((prev) => ({
          ...(prev || DEFAULT_CALIBRATION),
          ...patch,
        }));
        setSettings((prev) => {
          const base = prev || DEFAULT_SETTINGS;
          return {
            ...base,
            ...(patch.min_x !== undefined ? { active_region_left: patch.min_x } : {}),
            ...(patch.max_x !== undefined ? { active_region_right: patch.max_x } : {}),
            ...(patch.min_y !== undefined ? { active_region_top: patch.min_y } : {}),
            ...(patch.max_y !== undefined ? { active_region_bottom: patch.max_y } : {}),
            ...(patch.pinch_baseline !== undefined
              ? { pinch_threshold: patch.pinch_baseline }
              : {}),
          };
        });
        notify("Calibration updated locally.", "info");
        return;
      }
      try {
        const next = await api.updateCalibration(patch);
        setCalibration(next);
        const s = await api.getSettings();
        setSettings(s);
        notify("Calibration saved.", "success");
      } catch (e) {
        notify(e.message, "error");
      }
    },
    sampleCalibration: async (corner) => {
      if (!backendConnected) {
        notify("Live calibration save requires local backend.", "info");
        return;
      }
      try {
        const next = await api.sampleCalibration(corner);
        setCalibration(next);
        const s = await api.getSettings();
        setSettings(s);
        notify(`Captured ${corner.replace("_", " ")} sample.`, "success");
      } catch (e) {
        notify(e.message, "error");
      }
    },
    createMapping: async (payload) => {
      try {
        await api.createMapping(payload);
        const m = await api.getMappings();
        setMappings(m.mappings || []);
        notify("Custom gesture mapping created.", "success");
      } catch (e) {
        notify(e.message, "error");
      }
    },
    updateMapping: async (id, payload) => {
      try {
        await api.updateMapping(id, payload);
        const m = await api.getMappings();
        setMappings(m.mappings || []);
        notify("Mapping updated.", "success");
      } catch (e) {
        notify(e.message, "error");
      }
    },
    deleteMapping: async (id) => {
      try {
        await api.deleteMapping(id);
        const m = await api.getMappings();
        setMappings(m.mappings || []);
        notify("Mapping deleted.", "info");
      } catch (e) {
        notify(e.message, "error");
      }
    },
    resetMappings: async () => {
      try {
        const res = await api.resetMappings();
        setMappings(res.mappings || []);
        notify("Mappings reset to defaults.", "info");
      } catch (e) {
        notify(e.message, "error");
      }
    },
    clearHistory: async () => {
      if (!backendConnected) {
        setHistory([]);
        notify("Activity history cleared.", "info");
        return;
      }
      try {
        await api.clearHistory();
        setHistory([]);
        notify("Activity history cleared.", "info");
      } catch (e) {
        notify(e.message, "error");
      }
    },
    toggleEyeTracking: async (enabled) => {
      try {
        const res = await api.toggleEyeTracking(enabled);
        setStatus((prev) => ({ ...prev, eye_tracking: res }));
        notify(res.message, res.enabled ? "success" : "info");
      } catch (e) {
        notify(e.message, "error");
      }
    },
    toggleVoiceControl: async (enabled) => {
      try {
        const res = await api.toggleVoiceControl(enabled);
        setStatus((prev) => ({ ...prev, voice_control: res }));
        notify(res.message, res.enabled ? "success" : "info");
      } catch (e) {
        notify(e.message, "error");
      }
    },
    enrollOwnerFace: async () => {
      try {
        const res = await api.enrollOwnerFace();
        setStatus((prev) => ({ ...prev, face_lock: res.face_lock }));
        notify(res.message, "success");
        refreshHistory();
      } catch (e) {
        notify(e.message, "error");
      }
    },
    toggleFaceLock: async (enabled) => {
      try {
        const res = await api.toggleFaceLock(enabled);
        setStatus((prev) => ({ ...prev, face_lock: res }));
        setSettings((prev) =>
          prev ? { ...prev, face_lock_enabled: enabled } : prev
        );
        notify(
          enabled ? "Owner Face Lock enabled." : "Owner Face Lock disabled.",
          enabled ? "success" : "info"
        );
      } catch (e) {
        notify(e.message, "error");
      }
    },
    clearOwnerFace: async () => {
      try {
        const res = await api.clearOwnerFace();
        setStatus((prev) => ({ ...prev, face_lock: res.face_lock }));
        setSettings((prev) =>
          prev ? { ...prev, face_lock_enabled: false } : prev
        );
        notify(res.message, "info");
        refreshHistory();
      } catch (e) {
        notify(e.message, "error");
      }
    },
    enableBrowserCamera,
    onBrowserTelemetry,
    refreshData,
    refreshHistory,
    notify,
  };

  return {
    status,
    backendConnected,
    cameraMode,
    settings,
    calibration,
    mappings,
    gestureOptions,
    actionOptions,
    history,
    toast,
    actions,
  };
}
