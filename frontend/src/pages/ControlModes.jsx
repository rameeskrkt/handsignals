import React from "react";
import {
  CheckCircle2,
  MousePointer2,
  Music,
  Presentation,
  ShieldCheck,
  Sliders,
} from "lucide-react";

const MODES = [
  {
    id: "mouse",
    title: "Mouse Control Mode",
    icon: MousePointer2,
    description:
      "Full pointer navigation using index finger with pinch left-click, double-click, middle-pinch right-click, drag & drop, and two-finger scrolling.",
    badge: "Primary",
  },
  {
    id: "media",
    title: "Media Control Mode",
    icon: Music,
    description:
      "Hands-free audio and video control: hold open palm to play/pause, fist to mute, thumbs up/down for volume, swipe left/right for tracks.",
    badge: "Entertainment",
  },
  {
    id: "presentation",
    title: "Presentation Mode",
    icon: Presentation,
    description:
      "Navigate slides effortlessly with swipe left/right, raise three fingers to launch slideshow (F5), and hold fist to exit (Esc).",
    badge: "Slides",
  },
  {
    id: "custom",
    title: "Custom Gesture Mode",
    icon: Sliders,
    description:
      "Trigger your SQLite-saved custom gesture mappings (e.g., Calculator, Notepad, Chrome, or media shortcuts).",
    badge: "Custom",
  },
  {
    id: "practice",
    title: "Gesture Practice Mode",
    icon: ShieldCheck,
    description:
      "Safely test and learn hand gestures in real time without executing any actual operating system actions.",
    badge: "Safe Sandbox",
  },
];

export default function ControlModes({ status, actions }) {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold text-white">Control Modes</h1>
        <p className="text-sm text-slate-400">
          Only one control mode can be active at a time to prevent accidental
          gesture conflicts.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {MODES.map((m) => {
          const Icon = m.icon;
          const active = status.mode === m.id;
          return (
            <button
              key={m.id}
              onClick={() => actions.setMode(m.id)}
              className={`glass-card glass-card-hover flex h-full flex-col justify-between rounded-2xl p-5 text-left ${
                active ? "glow-cyan-border bg-cyan-500/10" : ""
              }`}
            >
              <div>
                <div className="mb-4 flex items-center justify-between">
                  <div
                    className={`flex h-11 w-11 items-center justify-center rounded-xl border ${
                      active
                        ? "border-cyan-400/50 bg-cyan-500/20 text-cyan-300"
                        : "border-slate-700 bg-obsidian text-slate-300"
                    }`}
                  >
                    <Icon className="h-5 w-5" />
                  </div>
                  <span className="rounded-full border border-slate-700 bg-obsidian px-2.5 py-0.5 text-[11px] text-slate-400">
                    {m.badge}
                  </span>
                </div>
                <h2 className="text-base font-semibold text-white">
                  {m.title}
                </h2>
                <p className="mt-2 text-xs leading-relaxed text-slate-400">
                  {m.description}
                </p>
              </div>

              <div className="mt-5 flex items-center gap-2 text-xs font-medium">
                {active ? (
                  <>
                    <CheckCircle2 className="h-4 w-4 text-cyan-400" />
                    <span className="text-cyan-300">Active Mode</span>
                  </>
                ) : (
                  <span className="text-slate-500">Click to activate</span>
                )}
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
