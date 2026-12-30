import React from "react";
import {
  Activity,
  Camera,
  Crosshair,
  Hand,
  Layers,
  LayoutDashboard,
  Settings,
  Sliders,
} from "lucide-react";
import Logo from "./Logo";

export const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "camera", label: "Live Camera", icon: Camera },
  { id: "gestures", label: "Gesture Controls", icon: Hand },
  { id: "modes", label: "Control Modes", icon: Layers },
  { id: "custom", label: "Custom Gestures", icon: Sliders },
  { id: "calibration", label: "Calibration", icon: Crosshair },
  { id: "history", label: "Activity History", icon: Activity },
  { id: "settings", label: "Settings", icon: Settings },
];

export default function Sidebar({
  activePage,
  onNavigate,
  backendConnected,
  controlActive,
}) {
  return (
    <aside className="flex w-64 shrink-0 flex-col border-r border-slate-800/70 bg-obsidian/90 px-4 py-5 backdrop-blur-xl">
      <div className="mb-7 px-2">
        <Logo />
      </div>

      <nav className="flex-1 space-y-1.5">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activePage === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onNavigate(item.id)}
              className={`group flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                active
                  ? "bg-gradient-to-r from-cyan-500/20 to-violet-500/15 text-cyan-200 border border-cyan-400/30 shadow-cyan"
                  : "text-slate-400 hover:bg-slate-800/50 hover:text-slate-100 border border-transparent"
              }`}
            >
              <Icon
                className={`h-4 w-4 ${
                  active
                    ? "text-cyan-400"
                    : "text-slate-500 group-hover:text-cyan-300"
                }`}
              />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="mt-4 space-y-2 rounded-2xl border border-slate-800/80 bg-void/70 p-3.5 text-xs">
        <div className="flex items-center justify-between">
          <span className="text-slate-400">Backend</span>
          <span
            className={`inline-flex items-center gap-1.5 font-medium ${
              backendConnected ? "text-emerald-400" : "text-rose-400"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                backendConnected ? "bg-emerald-400 animate-pulse" : "bg-rose-400"
              }`}
            />
            {backendConnected ? "Online" : "Offline"}
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-slate-400">OS Control</span>
          <span
            className={`font-medium ${
              controlActive ? "text-cyan-400" : "text-amber-300"
            }`}
          >
            {controlActive ? "Active" : "Standby"}
          </span>
        </div>
        <div className="border-t border-slate-800/80 pt-2 text-[11px] text-slate-500">
          Emergency Stop:{" "}
          <kbd className="rounded bg-slate-800 px-1.5 py-0.5 text-slate-200">
            Ctrl+Alt+Q
          </kbd>
        </div>
      </div>
    </aside>
  );
}
