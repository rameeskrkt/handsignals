import React from "react";
import { Eye, Lock, Mic, RotateCcw, Shield, Trash2, UserCheck } from "lucide-react";

export default function Settings({ status, settings, actions }) {
  if (!settings) {
    return (
      <div className="glass-card rounded-2xl p-8 text-center text-sm text-slate-400">
        Loading settings from backend...
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-white">Settings</h1>
          <p className="text-sm text-slate-400">
            Configure gesture sensitivity, camera capture, safety options, and
            optional modules.
          </p>
        </div>

        <button
          onClick={actions.resetSettings}
          className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-panel px-3.5 py-2 text-xs font-medium text-slate-300 hover:border-cyan-400/50 hover:text-white"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset All Settings
        </button>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {/* Gesture Tuning */}
        <div className="glass-card rounded-2xl p-5 space-y-4">
          <h2 className="text-base font-semibold text-white">
            Tracking & Gesture Tuning
          </h2>

          {[
            ["Mouse Sensitivity", "sensitivity", 0.3, 3.0, 0.05, "×"],
            ["Cursor Smoothing", "smoothing", 0.05, 0.9, 0.05, ""],
            ["Confidence Threshold", "confidence_threshold", 0.3, 0.95, 0.05, ""],
            ["Pinch Threshold", "pinch_threshold", 0.18, 0.6, 0.01, ""],
            ["Gesture Cooldown", "cooldown_ms", 200, 1500, 50, " ms"],
            ["Hold Duration", "hold_duration_ms", 400, 2000, 100, " ms"],
            ["Dwell Click Hold", "dwell_ms", 400, 2500, 100, " ms"],
            ["Scroll Speed", "scroll_speed", 10, 100, 5, ""],
          ].map(([label, key, min, max, step, unit]) => (
            <div key={key}>
              <div className="mb-1 flex justify-between text-xs">
                <span className="text-slate-300">{label}</span>
                <span className="font-mono text-cyan-300">
                  {settings[key]}
                  {unit}
                </span>
              </div>
              <input
                type="range"
                min={min}
                max={max}
                step={step}
                value={settings[key]}
                onChange={(e) =>
                  actions.updateSettings({ [key]: parseFloat(e.target.value) })
                }
                className="w-full accent-cyan-400 cursor-pointer"
              />
            </div>
          ))}
        </div>

        {/* Camera + Safety + Optional Modules */}
        <div className="space-y-4">
          <div className="glass-card rounded-2xl p-5 space-y-4">
            <h2 className="text-base font-semibold text-white">
              Camera Configuration
            </h2>

            <div className="flex items-center justify-between text-sm">
              <span className="text-slate-300">Webcam Device Index</span>
              <select
                value={settings.camera_index}
                onChange={(e) =>
                  actions.updateSettings({
                    camera_index: parseInt(e.target.value, 10),
                  })
                }
                className="rounded-xl border border-slate-700 bg-obsidian px-3 py-1.5 text-xs text-slate-100"
              >
                {[0, 1, 2, 3].map((idx) => (
                  <option key={idx} value={idx}>
                    Camera {idx}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex items-center justify-between text-sm">
              <span className="text-slate-300">Mirror Webcam Feed</span>
              <button
                onClick={() =>
                  actions.updateSettings({
                    mirror_camera: !settings.mirror_camera,
                  })
                }
                className={`rounded-full px-3 py-1 text-xs font-medium border ${
                  settings.mirror_camera
                    ? "border-cyan-400/50 bg-cyan-500/20 text-cyan-200"
                    : "border-slate-700 bg-obsidian text-slate-400"
                }`}
              >
                {settings.mirror_camera ? "On" : "Off"}
              </button>
            </div>

            <div className="flex items-center justify-between text-sm">
              <span className="text-slate-300">
                Natural Scroll (Fingers Down = Pull Down)
              </span>
              <button
                onClick={() =>
                  actions.updateSettings({
                    natural_scroll: !(settings.natural_scroll ?? true),
                  })
                }
                className={`rounded-full px-3 py-1 text-xs font-medium border ${
                  (settings.natural_scroll ?? true)
                    ? "border-cyan-400/50 bg-cyan-500/20 text-cyan-200"
                    : "border-slate-700 bg-obsidian text-slate-400"
                }`}
              >
                {(settings.natural_scroll ?? true) ? "On" : "Off"}
              </button>
            </div>

            <div>
              <div className="mb-1 flex justify-between text-xs">
                <span className="text-slate-300">Low-Light Warning Level</span>
                <span className="font-mono text-amber-300">
                  {settings.low_light_threshold}
                </span>
              </div>
              <input
                type="range"
                min="20"
                max="120"
                step="2"
                value={settings.low_light_threshold}
                onChange={(e) =>
                  actions.updateSettings({
                    low_light_threshold: parseInt(e.target.value, 10),
                  })
                }
                className="w-full accent-amber-400 cursor-pointer"
              />
            </div>
          </div>

          <div className="glass-card rounded-2xl p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-base font-semibold text-white">
                <Lock className="h-4 w-4 text-cyan-400" />
                Owner Face Lock (Local AI)
              </h2>
              <button
                onClick={() =>
                  actions.toggleFaceLock(!status.face_lock?.enabled)
                }
                disabled={!status.face_lock?.enrolled && !status.face_lock?.enabled}
                className={`rounded-full px-3 py-1 text-xs font-medium border transition disabled:opacity-40 ${
                  status.face_lock?.enabled
                    ? "border-emerald-400/50 bg-emerald-500/20 text-emerald-200"
                    : "border-slate-700 bg-obsidian text-slate-400"
                }`}
              >
                {status.face_lock?.enabled ? "Enabled" : "Disabled"}
              </button>
            </div>

            <p className="text-xs text-slate-400">
              Only your registered face can unlock hand gesture control. Saves
              only a 128-D numerical embedding locally in SQLite — no photos are
              stored.
            </p>

            <div className="flex items-center justify-between rounded-xl border border-slate-800 bg-obsidian/70 px-3.5 py-2.5 text-xs">
              <span className="text-slate-400">Status</span>
              <span
                className={`font-medium ${
                  status.face_lock?.state === "verified"
                    ? "text-emerald-300"
                    : status.face_lock?.state === "unknown_face"
                    ? "text-rose-300"
                    : status.face_lock?.enrolled
                    ? "text-cyan-300"
                    : "text-slate-400"
                }`}
              >
                {status.face_lock?.state === "verified"
                  ? `Owner Verified (${(status.face_lock.score ?? 0).toFixed(2)})`
                  : status.face_lock?.state === "unknown_face"
                  ? `Locked: Unknown Face (${(status.face_lock.score ?? 0).toFixed(2)})`
                  : status.face_lock?.state === "no_face"
                  ? "Locked: No Face Visible"
                  : status.face_lock?.enrolled
                  ? "Registered (Standby)"
                  : "Not Registered"}
              </span>
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                onClick={actions.enrollOwnerFace}
                className="inline-flex flex-1 items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-violet-500 px-3.5 py-2 text-xs font-semibold text-void transition hover:brightness-110"
              >
                <UserCheck className="h-3.5 w-3.5" />
                {status.face_lock?.enrolled
                  ? "Re-register My Face"
                  : "Register My Face"}
              </button>

              {status.face_lock?.enrolled && (
                <button
                  onClick={actions.clearOwnerFace}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs font-medium text-rose-300 hover:bg-rose-500/20"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Remove
                </button>
              )}
            </div>

            <div>
              <div className="mb-1 flex justify-between text-xs">
                <span className="text-slate-300">Match Strictness</span>
                <span className="font-mono text-cyan-300">
                  {(settings.face_lock_threshold ?? 0.363).toFixed(2)}
                </span>
              </div>
              <input
                type="range"
                min="0.25"
                max="0.60"
                step="0.01"
                value={settings.face_lock_threshold ?? 0.363}
                onChange={(e) =>
                  actions.updateSettings({
                    face_lock_threshold: parseFloat(e.target.value),
                  })
                }
                className="w-full accent-cyan-400 cursor-pointer"
              />
              <div className="mt-1 flex justify-between text-[11px] text-slate-500">
                <span>Relaxed</span>
                <span>Balanced (0.36)</span>
                <span>Strict</span>
              </div>
            </div>
          </div>

          <div className="glass-card rounded-2xl p-5 space-y-4">
            <h2 className="text-base font-semibold text-white">
              Optional Modules (Disabled by Default)
            </h2>

            <div className="flex items-center justify-between gap-3 rounded-xl border border-slate-800 bg-obsidian/70 p-3">
              <div>
                <div className="flex items-center gap-2 text-sm font-medium text-slate-200">
                  <Eye className="h-4 w-4 text-cyan-400" />
                  Eye Tracking (Iris)
                </div>
                <div className="mt-0.5 text-[11px] text-slate-400">
                  {status.eye_tracking?.message}
                </div>
              </div>
              <button
                onClick={() =>
                  actions.toggleEyeTracking(!status.eye_tracking?.enabled)
                }
                className={`rounded-full px-3 py-1 text-xs font-medium border ${
                  status.eye_tracking?.enabled
                    ? "border-cyan-400/50 bg-cyan-500/20 text-cyan-200"
                    : "border-slate-700 bg-panel text-slate-400"
                }`}
              >
                {status.eye_tracking?.enabled ? "Enabled" : "Disabled"}
              </button>
            </div>

            <div className="flex items-center justify-between gap-3 rounded-xl border border-slate-800 bg-obsidian/70 p-3">
              <div>
                <div className="flex items-center gap-2 text-sm font-medium text-slate-200">
                  <Mic className="h-4 w-4 text-violet-400" />
                  Offline Voice Control (Vosk)
                </div>
                <div className="mt-0.5 text-[11px] text-slate-400">
                  {status.voice_control?.message}
                </div>
              </div>
              <button
                onClick={() =>
                  actions.toggleVoiceControl(!status.voice_control?.enabled)
                }
                className={`rounded-full px-3 py-1 text-xs font-medium border ${
                  status.voice_control?.enabled
                    ? "border-violet-400/50 bg-violet-500/20 text-violet-200"
                    : "border-slate-700 bg-panel text-slate-400"
                }`}
              >
                {status.voice_control?.enabled ? "Enabled" : "Disabled"}
              </button>
            </div>
          </div>

          <div className="glass-card rounded-2xl p-4 text-xs text-slate-400 flex items-start gap-3">
            <Shield className="h-4 w-4 shrink-0 text-emerald-400 mt-0.5" />
            <div>
              <span className="font-semibold text-slate-200">
                Privacy & Safety Active:
              </span>{" "}
              Localhost only, PyAutoGUI fail-safe enabled, never records or
              uploads footage, auto-stops on disconnect, and global{" "}
              <kbd className="rounded bg-slate-800 px-1 py-0.5 text-slate-200">
                Ctrl+Alt+Q
              </kbd>{" "}
              emergency stop.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
