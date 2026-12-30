import { useCallback, useEffect, useRef, useState } from "react";
import { api, setSessionToken } from "../services/api";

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
  screen_size: [1920, 1080],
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
  const [settings, setSettings] = useState(null);
  const [calibration, setCalibration] = useState(null);
  const [mappings, setMappings] = useState([]);
  const [gestureOptions, setGestureOptions] = useState([]);
  const [actionOptions, setActionOptions] = useState([]);
  const [history, setHistory] = useState([]);
  const [toast, setToast] = useState(null);
  const wsRef = useRef(null);
  const reconnectRef = useRef(null);

  const notify = useCallback((message, type = "info") => {
    setToast({ message, type, id: Date.now() });
    setTimeout(() => {
      setToast((prev) => (prev && Date.now() - prev.id >= 2900 ? null : prev));
    }, 3000);
  }, []);

  const refreshData = useCallback(async () => {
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
    } catch {
      setBackendConnected(false);
    }
  }, []);

  const refreshHistory = useCallback(async () => {
    try {
      const histRes = await api.getHistory(120);
      setHistory(histRes.logs || []);
    } catch {
      // ignore transient error
    }
  }, []);

  useEffect(() => {
    refreshData();
    const historyTimer = setInterval(refreshHistory, 2500);
    return () => clearInterval(historyTimer);
  }, [refreshData, refreshHistory]);

  useEffect(() => {
    let alive = true;

    const connect = () => {
      if (!alive) return;
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const wsUrl = `${protocol}//${window.location.host}/ws/status`;
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        if (alive) setBackendConnected(true);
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

  const actions = {
    startControl: async () => {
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
      try {
        const next = await api.resetSettings();
        setSettings(next);
        notify("Settings reset to defaults.", "info");
      } catch (e) {
        notify(e.message, "error");
      }
    },
    updateCalibration: async (patch) => {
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
    refreshData,
    refreshHistory,
    notify,
  };

  return {
    status,
    backendConnected,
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
