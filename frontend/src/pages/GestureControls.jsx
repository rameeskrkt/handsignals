import React from "react";
import {
  ArrowDownUp,
  Hand,
  MousePointer2,
  Music,
  Presentation,
} from "lucide-react";

const GROUPS = [
  {
    title: "Mouse Controls",
    mode: "Mouse Control Mode",
    icon: MousePointer2,
    accent: "text-cyan-400",
    items: [
      ["Index Finger Move", "Move mouse cursor smoothly across screen"],
      ["Thumb + Index Pinch", "Left click"],
      ["Double Pinch (quick tap)", "Double click"],
      ["Thumb + Middle Pinch", "Right click"],
      ["Hold Pinch & Move", "Drag and drop item"],
      ["Release Pinch", "Release dragged item"],
    ],
  },
  {
    title: "Scrolling Controls",
    mode: "Mouse Control Mode",
    icon: ArrowDownUp,
    accent: "text-sky-400",
    items: [
      ["Two Fingers Raised + Up", "Scroll up smoothly"],
      ["Two Fingers Raised + Down", "Scroll down smoothly"],
    ],
  },
  {
    title: "Media Controls",
    mode: "Media Control Mode",
    icon: Music,
    accent: "text-violet-400",
    items: [
      ["Open Palm (Hold 1s)", "Play / Pause media"],
      ["Closed Fist (Hold 1s)", "Mute / Unmute system audio"],
      ["Thumbs Up", "Increase volume"],
      ["Thumbs Down", "Decrease volume"],
      ["Swipe Right", "Next track"],
      ["Swipe Left", "Previous track"],
    ],
  },
  {
    title: "Presentation Controls",
    mode: "Presentation Mode",
    icon: Presentation,
    accent: "text-emerald-400",
    items: [
      ["Swipe Right", "Next slide"],
      ["Swipe Left", "Previous slide"],
      ["Three Fingers Raised", "Start presentation (F5)"],
      ["Closed Fist (Hold 1s)", "Exit presentation (Esc)"],
    ],
  },
];

export default function GestureControls({ status }) {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold text-white">Gesture Controls</h1>
        <p className="text-sm text-slate-400">
          Complete gesture reference separated by control mode to avoid
          conflicts.
        </p>
      </div>

      <div className="glass-card flex flex-wrap items-center justify-between gap-4 rounded-2xl p-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-cyan-500/15 border border-cyan-400/30">
            <Hand className="h-5 w-5 text-cyan-400" />
          </div>
          <div>
            <div className="text-xs uppercase tracking-wider text-slate-400">
              Currently Detecting
            </div>
            <div className="text-lg font-semibold capitalize text-white">
              {status.gesture === "none"
                ? "No Active Gesture"
                : status.gesture.replace(/_/g, " ")}
            </div>
          </div>
        </div>
        <div className="text-xs text-slate-400">
          Mode:{" "}
          <span className="font-medium text-cyan-300">{status.mode_label}</span>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {GROUPS.map((g) => {
          const Icon = g.icon;
          return (
            <div key={g.title} className="glass-card rounded-2xl p-5">
              <div className="mb-4 flex items-center justify-between">
                <div className="flex items-center gap-2.5">
                  <Icon className={`h-5 w-5 ${g.accent}`} />
                  <h2 className="text-base font-semibold text-white">
                    {g.title}
                  </h2>
                </div>
                <span className="rounded-full border border-slate-700 bg-obsidian px-2.5 py-0.5 text-[11px] text-slate-400">
                  {g.mode}
                </span>
              </div>
              <div className="space-y-2.5">
                {g.items.map(([gesture, desc]) => (
                  <div
                    key={gesture}
                    className="flex items-center justify-between gap-3 rounded-xl border border-slate-800/80 bg-obsidian/70 px-3.5 py-2.5 text-sm"
                  >
                    <span className="font-medium text-slate-200">{gesture}</span>
                    <span className="text-right text-xs text-slate-400">
                      {desc}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
