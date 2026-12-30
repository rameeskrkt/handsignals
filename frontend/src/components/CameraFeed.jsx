import React from "react";
import { AlertTriangle, CameraOff, Hand, Sun } from "lucide-react";
import { VIDEO_STREAM_URL } from "../services/api";

export default function CameraFeed({ status, large = false }) {
  return (
    <div
      className={`relative overflow-hidden rounded-2xl border border-slate-800/90 bg-void ${
        large ? "aspect-video min-h-[420px]" : "aspect-video min-h-[320px]"
      }`}
    >
      <img
        src={VIDEO_STREAM_URL}
        alt="AirPilot live webcam stream with hand skeleton overlay"
        className="h-full w-full object-cover"
      />

      {/* Top status HUD */}
      <div className="pointer-events-none absolute inset-x-3 top-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium backdrop-blur-md border ${
              status.camera_connected
                ? "bg-emerald-500/15 text-emerald-300 border-emerald-400/30"
                : "bg-rose-500/15 text-rose-300 border-rose-400/30"
            }`}
          >
            {status.camera_connected ? (
              <>
                <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
                Live Feed
              </>
            ) : (
              <>
                <CameraOff className="h-3.5 w-3.5" />
                Camera Offline
              </>
            )}
          </span>

          <span className="inline-flex items-center gap-1.5 rounded-full bg-void/75 px-3 py-1 text-xs font-medium text-cyan-300 border border-cyan-400/30 backdrop-blur-md">
            <Hand className="h-3.5 w-3.5" />
            {status.hand_detected
              ? `${status.handedness} Hand (${Math.round(
                  status.confidence * 100
                )}%)`
              : "No Hand"}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <span className="rounded-full bg-void/75 px-2.5 py-1 text-xs font-mono text-slate-200 border border-slate-700/80 backdrop-blur-md">
            {status.fps.toFixed(1)} FPS
          </span>
          {status.control_active && (
            <span className="rounded-full bg-cyan-500/20 px-2.5 py-1 text-xs font-semibold text-cyan-300 border border-cyan-400/40 backdrop-blur-md">
              CONTROL LIVE
            </span>
          )}
        </div>
      </div>

      {/* Low light warning */}
      {status.low_light && status.camera_connected && (
        <div className="pointer-events-none absolute bottom-3 left-3 inline-flex items-center gap-2 rounded-xl bg-amber-500/20 px-3 py-1.5 text-xs font-medium text-amber-200 border border-amber-400/40 backdrop-blur-md">
          <Sun className="h-3.5 w-3.5" />
          Low light detected — improve lighting for better tracking accuracy
        </div>
      )}

      {/* Tracker missing warning */}
      {!status.tracker_ready && (
        <div className="pointer-events-none absolute bottom-3 right-3 inline-flex items-center gap-2 rounded-xl bg-rose-500/20 px-3 py-1.5 text-xs font-medium text-rose-200 border border-rose-400/40 backdrop-blur-md">
          <AlertTriangle className="h-3.5 w-3.5" />
          Hand model unavailable
        </div>
      )}
    </div>
  );
}
