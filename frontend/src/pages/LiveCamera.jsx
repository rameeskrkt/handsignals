import React from "react";
import { Eye, Maximize2, Sun } from "lucide-react";
import CameraFeed from "../components/CameraFeed";

const FINGER_NAMES = ["Thumb", "Index", "Middle", "Ring", "Pinky"];

export default function LiveCamera({
  status,
  cameraMode = "backend",
  settings,
  actions,
}) {
  const fingers = status.finger_states || [false, false, false, false, false];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-white">Live Camera</h1>
          <p className="text-sm text-slate-400">
            {cameraMode === "browser"
              ? "In-browser webcam feed with real-time 21-point MediaPipe WebAssembly tracking."
              : "Shared backend OpenCV feed with real-time 21-point MediaPipe hand landmarks."}
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() =>
              actions.updateSettings({
                show_landmarks: !(settings?.show_landmarks ?? true),
              })
            }
            className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-medium transition ${
              settings?.show_landmarks ?? true
                ? "border-cyan-400/50 bg-cyan-500/15 text-cyan-200"
                : "border-slate-700 bg-panel text-slate-400"
            }`}
          >
            <Eye className="h-3.5 w-3.5" />
            21 Landmarks
          </button>

          <button
            onClick={() =>
              actions.updateSettings({
                show_active_region: !(settings?.show_active_region ?? true),
              })
            }
            className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-medium transition ${
              settings?.show_active_region ?? true
                ? "border-violet-400/50 bg-violet-500/15 text-violet-200"
                : "border-slate-700 bg-panel text-slate-400"
            }`}
          >
            <Maximize2 className="h-3.5 w-3.5" />
            Active Region
          </button>
        </div>
      </div>

      <div className="glass-card rounded-2xl p-3">
        <CameraFeed
          status={status}
          settings={settings}
          cameraMode={cameraMode}
          onBrowserTelemetry={actions.onBrowserTelemetry}
          onEnableBrowserCamera={actions.enableBrowserCamera}
          large
        />
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="glass-card rounded-2xl p-4">
          <div className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Finger Extension State
          </div>
          <div className="grid grid-cols-5 gap-2">
            {FINGER_NAMES.map((name, idx) => (
              <div
                key={name}
                className={`rounded-xl border py-2.5 text-center text-[11px] font-medium transition ${
                  fingers[idx]
                    ? "border-cyan-400/50 bg-cyan-500/20 text-cyan-200"
                    : "border-slate-800 bg-obsidian text-slate-500"
                }`}
              >
                {name}
              </div>
            ))}
          </div>
        </div>

        <div className="glass-card rounded-2xl p-4 space-y-2 text-sm">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Lighting & Diagnostics
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400 flex items-center gap-1.5">
              <Sun className="h-4 w-4 text-amber-300" /> Brightness
            </span>
            <span className="font-mono text-white">
              {status.brightness.toFixed(1)} / 255
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Pinch Distance (norm)</span>
            <span className="font-mono text-cyan-300">
              {status.pinch_distance.toFixed(3)}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Tracker Engine</span>
            <span className="font-mono text-violet-300">
              {status.tracker_mode}
            </span>
          </div>
        </div>

        <div className="glass-card rounded-2xl p-4 space-y-2 text-sm">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Cursor Telemetry
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Mapped X / Y</span>
            <span className="font-mono text-cyan-300">
              {status.cursor[0]}, {status.cursor[1]}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Drag State</span>
            <span
              className={`font-medium ${
                status.is_dragging ? "text-amber-300" : "text-slate-300"
              }`}
            >
              {status.is_dragging ? "Dragging" : "Released"}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Hold Progress</span>
            <span className="font-mono text-white">
              {Math.round(status.hold_progress * 100)}%
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
