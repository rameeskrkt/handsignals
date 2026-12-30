import React from "react";
import { Crosshair, Hand, Sparkles } from "lucide-react";
import CameraFeed from "../components/CameraFeed";

export default function Calibration({
  status,
  cameraMode = "backend",
  settings,
  calibration,
  actions,
}) {
  const minX = calibration?.min_x ?? 0.14;
  const maxX = calibration?.max_x ?? 0.86;
  const minY = calibration?.min_y ?? 0.14;
  const maxY = calibration?.max_y ?? 0.84;
  const pinchBaseline = calibration?.pinch_baseline ?? 0.36;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold text-white">Calibration</h1>
        <p className="text-sm text-slate-400">
          Tune your comfortable active tracking region and pinch baseline so
          cursor movement spans the entire screen effortlessly.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
        <div className="glass-card rounded-2xl p-3 xl:col-span-2">
          <CameraFeed
            status={status}
            settings={settings}
            cameraMode={cameraMode}
            onBrowserTelemetry={actions.onBrowserTelemetry}
            onEnableBrowserCamera={actions.enableBrowserCamera}
          />
        </div>

        <div className="space-y-4">
          <div className="glass-card rounded-2xl p-5 space-y-3">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
              <Sparkles className="h-4 w-4 text-cyan-400" />
              Guided Sample Capture
            </h2>
            <p className="text-xs text-slate-400">
              Hold your index finger in each corner of your comfortable reach
              and click capture.
            </p>
            <div className="space-y-2">
              <button
                onClick={() => actions.sampleCalibration("top_left")}
                disabled={!status.hand_detected}
                className="flex w-full items-center justify-between rounded-xl border border-slate-700 bg-obsidian px-3.5 py-2.5 text-xs font-medium text-slate-200 transition hover:border-cyan-400/50 disabled:opacity-40"
              >
                <span className="flex items-center gap-2">
                  <Crosshair className="h-3.5 w-3.5 text-cyan-400" />
                  Capture Top-Left Corner
                </span>
                <span className="font-mono text-slate-400">
                  {minX.toFixed(2)}, {minY.toFixed(2)}
                </span>
              </button>

              <button
                onClick={() => actions.sampleCalibration("bottom_right")}
                disabled={!status.hand_detected}
                className="flex w-full items-center justify-between rounded-xl border border-slate-700 bg-obsidian px-3.5 py-2.5 text-xs font-medium text-slate-200 transition hover:border-cyan-400/50 disabled:opacity-40"
              >
                <span className="flex items-center gap-2">
                  <Crosshair className="h-3.5 w-3.5 text-violet-400" />
                  Capture Bottom-Right Corner
                </span>
                <span className="font-mono text-slate-400">
                  {maxX.toFixed(2)}, {maxY.toFixed(2)}
                </span>
              </button>

              <button
                onClick={() => actions.sampleCalibration("pinch")}
                disabled={!status.hand_detected}
                className="flex w-full items-center justify-between rounded-xl border border-slate-700 bg-obsidian px-3.5 py-2.5 text-xs font-medium text-slate-200 transition hover:border-cyan-400/50 disabled:opacity-40"
              >
                <span className="flex items-center gap-2">
                  <Hand className="h-3.5 w-3.5 text-emerald-400" />
                  Capture Pinch Baseline
                </span>
                <span className="font-mono text-slate-400">
                  {pinchBaseline.toFixed(2)}
                </span>
              </button>
            </div>
          </div>

          <div className="glass-card rounded-2xl p-5 space-y-4">
            <h2 className="text-sm font-semibold text-white">
              Manual Region Tuning
            </h2>

            {[
              ["Left Bound", "min_x", minX, 0.02, 0.45],
              ["Right Bound", "max_x", maxX, 0.55, 0.98],
              ["Top Bound", "min_y", minY, 0.02, 0.45],
              ["Bottom Bound", "max_y", maxY, 0.55, 0.98],
              ["Pinch Threshold", "pinch_baseline", pinchBaseline, 0.18, 0.6],
            ].map(([label, key, val, min, max]) => (
              <div key={key}>
                <div className="mb-1 flex justify-between text-xs">
                  <span className="text-slate-300">{label}</span>
                  <span className="font-mono text-cyan-300">
                    {val.toFixed(2)}
                  </span>
                </div>
                <input
                  type="range"
                  min={min}
                  max={max}
                  step="0.01"
                  value={val}
                  onChange={(e) =>
                    actions.updateCalibration({
                      [key]: parseFloat(e.target.value),
                    })
                  }
                  className="w-full accent-cyan-400 cursor-pointer"
                />
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
