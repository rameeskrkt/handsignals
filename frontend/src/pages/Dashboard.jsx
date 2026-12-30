import React from "react";
import {
  Activity,
  Camera,
  Cpu,
  Gauge,
  Hand,
  MousePointer2,
  Music,
  OctagonX,
  Play,
  Presentation,
  ShieldCheck,
  Sliders,
  Square,
} from "lucide-react";
import CameraFeed from "../components/CameraFeed";

const QUICK_MODES = [
  { id: "mouse", label: "Mouse", icon: MousePointer2 },
  { id: "media", label: "Media", icon: Music },
  { id: "presentation", label: "Slides", icon: Presentation },
  { id: "custom", label: "Custom", icon: Sliders },
  { id: "practice", label: "Practice", icon: ShieldCheck },
];

export default function Dashboard({
  status,
  backendConnected,
  cameraMode = "backend",
  settings,
  history,
  actions,
}) {
  const sensitivity = settings?.sensitivity ?? 1.35;

  return (
    <div className="space-y-5">
      {/* Top Action Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">
            Command Dashboard
          </h1>
          <p className="text-sm text-slate-400">
            Real-time webcam hand tracking and Windows gesture automation.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={actions.startControl}
            disabled={status.control_active || !backendConnected}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-sky-500 px-4 py-2.5 text-sm font-semibold text-void shadow-cyan transition hover:brightness-110 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <Play className="h-4 w-4 fill-current" />
            Start Control
          </button>

          <button
            onClick={actions.stopControl}
            disabled={!status.control_active}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-panel px-4 py-2.5 text-sm font-medium text-slate-200 transition hover:border-cyan-400/50 hover:text-white disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <Square className="h-4 w-4 fill-current" />
            Stop Control
          </button>

          <button
            onClick={actions.emergencyStop}
            className="inline-flex items-center gap-2 rounded-xl border border-rose-500/50 bg-rose-500/15 px-4 py-2.5 text-sm font-semibold text-rose-300 transition hover:bg-rose-500/25"
          >
            <OctagonX className="h-4 w-4" />
            Emergency Stop
          </button>
        </div>
      </div>

      {/* Main Grid */}
      {cameraMode === "browser" && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-cyan-400/30 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-100">
          <span>
            <strong className="text-cyan-300">Browser Camera Mode:</strong>{" "}
            Live webcam &amp; 21-point hand tracking run directly in your
            browser. For real Windows mouse/click/volume control, run{" "}
            <code className="rounded bg-void/70 px-1.5 py-0.5 text-cyan-200">
              npm run dev
            </code>{" "}
            locally.
          </span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
        {/* Live Camera Column */}
        <div className="space-y-4 xl:col-span-2">
          <div className="glass-card rounded-2xl p-3">
            <CameraFeed
              status={status}
              settings={settings}
              cameraMode={cameraMode}
              onBrowserTelemetry={actions.onBrowserTelemetry}
              onEnableBrowserCamera={actions.enableBrowserCamera}
            />
          </div>

          {/* Quick Mode Selection */}
          <div className="glass-card rounded-2xl p-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-200">
                Quick Mode Selection
              </h2>
              <span className="text-xs text-slate-400">
                Active:{" "}
                <span className="text-cyan-300 font-medium">
                  {status.mode_label}
                </span>
              </span>
            </div>
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
              {QUICK_MODES.map((m) => {
                const Icon = m.icon;
                const active = status.mode === m.id;
                return (
                  <button
                    key={m.id}
                    onClick={() => actions.setMode(m.id)}
                    className={`flex flex-col items-center gap-2 rounded-xl border px-3 py-3 text-xs font-medium transition ${
                      active
                        ? "bg-gradient-to-br from-cyan-500/20 to-violet-500/20 text-cyan-200 border-cyan-400/50 shadow-cyan"
                        : "border-slate-800 bg-obsidian/70 text-slate-400 hover:border-slate-600 hover:text-slate-100"
                    }`}
                  >
                    <Icon
                      className={`h-4 w-4 ${
                        active ? "text-cyan-400" : "text-slate-400"
                      }`}
                    />
                    {m.label}
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Right Telemetry Column */}
        <div className="space-y-4">
          {/* Detected Gesture Hero Card */}
          <div className="glass-card glow-violet-border rounded-2xl p-5">
            <div className="mb-1 flex items-center justify-between text-xs uppercase tracking-wider text-slate-400">
              <span>Detected Gesture</span>
              <Hand className="h-4 w-4 text-violet-400" />
            </div>
            <div className="mt-2 text-2xl font-bold capitalize text-white">
              {status.gesture === "none"
                ? "Waiting for Hand..."
                : status.gesture.replace(/_/g, " ")}
            </div>
            <div className="mt-3 flex items-center justify-between text-xs text-slate-400">
              <span>Tracking Confidence</span>
              <span className="font-mono text-cyan-300">
                {Math.round(status.confidence * 100)}%
              </span>
            </div>
            <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full rounded-full bg-gradient-to-r from-cyan-400 to-violet-500 transition-all duration-150"
                style={{ width: `${Math.round(status.confidence * 100)}%` }}
              />
            </div>
          </div>

          {/* Live Metrics Grid */}
          <div className="grid grid-cols-2 gap-3">
            <div className="glass-card rounded-2xl p-4">
              <div className="flex items-center gap-2 text-xs text-slate-400">
                <Gauge className="h-3.5 w-3.5 text-cyan-400" />
                Live FPS
              </div>
              <div className="mt-1 text-xl font-semibold font-mono text-white">
                {status.fps.toFixed(1)}
              </div>
            </div>

            <div className="glass-card rounded-2xl p-4">
              <div className="flex items-center gap-2 text-xs text-slate-400">
                <Camera className="h-3.5 w-3.5 text-emerald-400" />
                Camera
              </div>
              <div
                className={`mt-1 text-sm font-semibold ${
                  status.camera_connected ? "text-emerald-400" : "text-rose-400"
                }`}
              >
                {status.camera_connected ? "Connected" : "Disconnected"}
              </div>
            </div>

            <div className="glass-card rounded-2xl p-4">
              <div className="flex items-center gap-2 text-xs text-slate-400">
                <Cpu className="h-3.5 w-3.5 text-violet-400" />
                Backend
              </div>
              <div
                className={`mt-1 text-sm font-semibold ${
                  backendConnected ? "text-emerald-400" : "text-rose-400"
                }`}
              >
                {backendConnected ? "Connected" : "Offline"}
              </div>
            </div>

            <div className="glass-card rounded-2xl p-4">
              <div className="flex items-center gap-2 text-xs text-slate-400">
                <MousePointer2 className="h-3.5 w-3.5 text-cyan-400" />
                Screen
              </div>
              <div className="mt-1 text-xs font-mono text-slate-200">
                {status.screen_size[0]}×{status.screen_size[1]}
              </div>
            </div>
          </div>

          {/* Mouse Sensitivity Slider */}
          <div className="glass-card rounded-2xl p-4 space-y-3">
            <div>
              <div className="mb-2 flex items-center justify-between text-xs">
                <span className="font-medium text-slate-200">
                  Mouse Sensitivity
                </span>
                <span className="font-mono text-cyan-300">
                  {sensitivity.toFixed(2)}×
                </span>
              </div>
              <input
                type="range"
                min="0.3"
                max="3.0"
                step="0.05"
                value={sensitivity}
                onChange={(e) =>
                  actions.updateSettings({
                    sensitivity: parseFloat(e.target.value),
                  })
                }
                className="w-full accent-cyan-400 cursor-pointer"
              />
              <div className="mt-1 flex justify-between text-[11px] text-slate-500">
                <span>Precise</span>
                <span>Balanced</span>
                <span>Fast</span>
              </div>
            </div>

            <div className="border-t border-slate-800/80 pt-3">
              <div className="mb-2 text-xs font-medium text-slate-200">
                Click Method (Anti-Shake)
              </div>
              <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-5">
                {[
                  { id: "dual_hand", label: "Dual Hand 🙌" },
                  { id: "pinch_freeze", label: "Pinch Lock" },
                  { id: "dwell", label: "Hold Click" },
                  { id: "thumbs_up_click", label: "Thumbs 👍" },
                  { id: "eye_double_blink", label: "Eye 2x" },
                ].map((opt) => {
                  const active = (settings?.click_method || "pinch_freeze") === opt.id;
                  return (
                    <button
                      key={opt.id}
                      onClick={() =>
                        actions.updateSettings({ click_method: opt.id })
                      }
                      className={`rounded-lg border px-2 py-1.5 text-[11px] font-medium transition ${
                        active
                          ? "border-cyan-400/60 bg-cyan-500/20 text-cyan-200"
                          : "border-slate-800 bg-obsidian text-slate-400 hover:border-slate-600"
                      }`}
                    >
                      {opt.label}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          {/* Recent Activity */}
          <div className="glass-card rounded-2xl p-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-200">
                <Activity className="h-4 w-4 text-cyan-400" />
                Recent Activity
              </h2>
              <span className="text-[11px] text-slate-500">
                {history.length} events
              </span>
            </div>
            <div className="max-h-48 space-y-2 overflow-y-auto pr-1">
              {history.length === 0 ? (
                <div className="py-6 text-center text-xs text-slate-500">
                  No gesture events recorded yet.
                </div>
              ) : (
                history.slice(0, 8).map((entry) => (
                  <div
                    key={entry.id}
                    className="flex items-center justify-between rounded-xl border border-slate-800/80 bg-obsidian/70 px-3 py-2 text-xs"
                  >
                    <div>
                      <div className="font-medium text-slate-200 capitalize">
                        {entry.action.replace(/_/g, " ")}
                      </div>
                      <div className="text-[11px] text-slate-500">
                        {entry.gesture} · {entry.mode}
                      </div>
                    </div>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${
                        entry.executed
                          ? "bg-emerald-500/15 text-emerald-300"
                          : "bg-slate-700/60 text-slate-300"
                      }`}
                    >
                      {entry.executed ? "OK" : "SIM"}
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
