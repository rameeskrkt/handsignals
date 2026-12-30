import React, { useMemo, useState } from "react";
import { RefreshCw, Search, Trash2 } from "lucide-react";

export default function ActivityHistory({ history, actions }) {
  const [query, setQuery] = useState("");
  const [modeFilter, setModeFilter] = useState("all");

  const filtered = useMemo(() => {
    return history.filter((item) => {
      if (modeFilter !== "all" && item.mode !== modeFilter) return false;
      if (!query.trim()) return true;
      const q = query.toLowerCase();
      return (
        item.gesture.toLowerCase().includes(q) ||
        item.action.toLowerCase().includes(q) ||
        (item.details || "").toLowerCase().includes(q)
      );
    });
  }, [history, query, modeFilter]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-white">
            Activity History
          </h1>
          <p className="text-sm text-slate-400">
            Real-time log of detected gestures, system actions, and mode
            transitions.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={actions.refreshHistory}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-panel px-3.5 py-2 text-xs font-medium text-slate-200 hover:border-cyan-400/50"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
          <button
            onClick={actions.clearHistory}
            className="inline-flex items-center gap-2 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2 text-xs font-medium text-rose-300 hover:bg-rose-500/20"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Clear Log
          </button>
        </div>
      </div>

      <div className="glass-card flex flex-wrap items-center gap-3 rounded-2xl p-3.5">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter by gesture, action, or details..."
            className="w-full rounded-xl border border-slate-700 bg-obsidian pl-9 pr-3 py-2 text-sm text-slate-100 placeholder-slate-600 focus:border-cyan-400 focus:outline-none"
          />
        </div>

        <select
          value={modeFilter}
          onChange={(e) => setModeFilter(e.target.value)}
          className="rounded-xl border border-slate-700 bg-obsidian px-3 py-2 text-sm text-slate-100 focus:border-cyan-400 focus:outline-none"
        >
          <option value="all">All Modes</option>
          <option value="mouse">Mouse</option>
          <option value="media">Media</option>
          <option value="presentation">Presentation</option>
          <option value="custom">Custom</option>
          <option value="practice">Practice</option>
        </select>
      </div>

      <div className="glass-card overflow-hidden rounded-2xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-800 bg-obsidian/80 text-xs uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">Mode</th>
                <th className="px-4 py-3">Gesture</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Confidence</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {filtered.length === 0 ? (
                <tr>
                  <td
                    colSpan={6}
                    className="px-4 py-10 text-center text-xs text-slate-500"
                  >
                    No matching activity records found.
                  </td>
                </tr>
              ) : (
                filtered.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-800/25">
                    <td className="px-4 py-2.5 font-mono text-xs text-slate-400">
                      {new Date(item.timestamp).toLocaleTimeString()}
                    </td>
                    <td className="px-4 py-2.5 capitalize text-xs text-slate-300">
                      {item.mode}
                    </td>
                    <td className="px-4 py-2.5 capitalize text-slate-200">
                      {item.gesture.replace(/_/g, " ")}
                    </td>
                    <td className="px-4 py-2.5 capitalize text-cyan-300">
                      {item.action.replace(/_/g, " ")}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-xs text-slate-300">
                      {Math.round((item.confidence || 0) * 100)}%
                    </td>
                    <td className="px-4 py-2.5">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                          item.executed
                            ? "bg-emerald-500/15 text-emerald-300"
                            : "bg-slate-700/60 text-slate-300"
                        }`}
                      >
                        {item.executed ? "Executed" : "Simulated"}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
