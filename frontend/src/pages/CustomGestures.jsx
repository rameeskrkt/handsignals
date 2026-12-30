import React, { useState } from "react";
import { Pencil, Plus, RotateCcw, Save, Trash2, X } from "lucide-react";

export default function CustomGestures({
  mappings,
  gestureOptions,
  actionOptions,
  actions,
}) {
  const [gestureId, setGestureId] = useState("thumbs_up");
  const [actionId, setActionId] = useState("open_calculator");
  const [description, setDescription] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [editDraft, setEditDraft] = useState(null);

  const labelFor = (list, id) =>
    list.find((item) => item.id === id)?.label || id.replace(/_/g, " ");

  const handleCreate = async (e) => {
    e.preventDefault();
    await actions.createMapping({
      gesture_id: gestureId,
      action_id: actionId,
      enabled: true,
      description,
    });
    setDescription("");
  };

  const startEdit = (m) => {
    setEditingId(m.id);
    setEditDraft({
      gesture_id: m.gesture_id,
      action_id: m.action_id,
      description: m.description || "",
      enabled: m.enabled,
    });
  };

  const saveEdit = async () => {
    if (!editingId || !editDraft) return;
    await actions.updateMapping(editingId, editDraft);
    setEditingId(null);
    setEditDraft(null);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-white">Custom Gestures</h1>
          <p className="text-sm text-slate-400">
            Map supported hand gestures to allowlisted safe Windows actions.
            Saved permanently in SQLite.
          </p>
        </div>

        <button
          onClick={actions.resetMappings}
          className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-panel px-3.5 py-2 text-xs font-medium text-slate-300 transition hover:border-cyan-400/40 hover:text-white"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset Defaults
        </button>
      </div>

      {/* Add Mapping Form */}
      <form
        onSubmit={handleCreate}
        className="glass-card grid grid-cols-1 gap-3 rounded-2xl p-4 md:grid-cols-4"
      >
        <div>
          <label className="mb-1 block text-xs text-slate-400">Gesture</label>
          <select
            value={gestureId}
            onChange={(e) => setGestureId(e.target.value)}
            className="w-full rounded-xl border border-slate-700 bg-obsidian px-3 py-2 text-sm text-slate-100 focus:border-cyan-400 focus:outline-none"
          >
            {gestureOptions.map((g) => (
              <option key={g.id} value={g.id}>
                {g.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs text-slate-400">
            Safe System Action
          </label>
          <select
            value={actionId}
            onChange={(e) => setActionId(e.target.value)}
            className="w-full rounded-xl border border-slate-700 bg-obsidian px-3 py-2 text-sm text-slate-100 focus:border-cyan-400 focus:outline-none"
          >
            {actionOptions.map((a) => (
              <option key={a.id} value={a.id}>
                {a.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs text-slate-400">
            Description (optional)
          </label>
          <input
            type="text"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="e.g. Quick launch calc"
            className="w-full rounded-xl border border-slate-700 bg-obsidian px-3 py-2 text-sm text-slate-100 placeholder-slate-600 focus:border-cyan-400 focus:outline-none"
          />
        </div>

        <div className="flex items-end">
          <button
            type="submit"
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-violet-500 px-4 py-2 text-sm font-semibold text-void transition hover:brightness-110"
          >
            <Plus className="h-4 w-4" />
            Add Mapping
          </button>
        </div>
      </form>

      {/* Mapping Table */}
      <div className="glass-card overflow-hidden rounded-2xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-800 bg-obsidian/80 text-xs uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Gesture</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Description</th>
                <th className="px-4 py-3 text-right">Controls</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {mappings.length === 0 ? (
                <tr>
                  <td
                    colSpan={5}
                    className="px-4 py-8 text-center text-xs text-slate-500"
                  >
                    No custom gesture mappings configured.
                  </td>
                </tr>
              ) : (
                mappings.map((m) => {
                  const isEditing = editingId === m.id;
                  return (
                    <tr key={m.id} className="hover:bg-slate-800/25">
                      <td className="px-4 py-3">
                        <button
                          onClick={() =>
                            actions.updateMapping(m.id, { enabled: !m.enabled })
                          }
                          className={`rounded-full px-2.5 py-1 text-[11px] font-medium border transition ${
                            m.enabled
                              ? "border-emerald-400/40 bg-emerald-500/15 text-emerald-300"
                              : "border-slate-700 bg-obsidian text-slate-500"
                          }`}
                        >
                          {m.enabled ? "Enabled" : "Disabled"}
                        </button>
                      </td>
                      <td className="px-4 py-3 font-medium text-slate-200">
                        {isEditing ? (
                          <select
                            value={editDraft.gesture_id}
                            onChange={(e) =>
                              setEditDraft({
                                ...editDraft,
                                gesture_id: e.target.value,
                              })
                            }
                            className="rounded-lg border border-slate-700 bg-obsidian px-2 py-1 text-xs"
                          >
                            {gestureOptions.map((g) => (
                              <option key={g.id} value={g.id}>
                                {g.label}
                              </option>
                            ))}
                          </select>
                        ) : (
                          labelFor(gestureOptions, m.gesture_id)
                        )}
                      </td>
                      <td className="px-4 py-3 text-cyan-300">
                        {isEditing ? (
                          <select
                            value={editDraft.action_id}
                            onChange={(e) =>
                              setEditDraft({
                                ...editDraft,
                                action_id: e.target.value,
                              })
                            }
                            className="rounded-lg border border-slate-700 bg-obsidian px-2 py-1 text-xs text-slate-100"
                          >
                            {actionOptions.map((a) => (
                              <option key={a.id} value={a.id}>
                                {a.label}
                              </option>
                            ))}
                          </select>
                        ) : (
                          labelFor(actionOptions, m.action_id)
                        )}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-400">
                        {isEditing ? (
                          <input
                            type="text"
                            value={editDraft.description}
                            onChange={(e) =>
                              setEditDraft({
                                ...editDraft,
                                description: e.target.value,
                              })
                            }
                            className="w-full rounded-lg border border-slate-700 bg-obsidian px-2 py-1 text-xs text-slate-100"
                          />
                        ) : (
                          m.description || "—"
                        )}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          {isEditing ? (
                            <>
                              <button
                                onClick={saveEdit}
                                className="rounded-lg bg-cyan-500/20 p-1.5 text-cyan-300 hover:bg-cyan-500/30"
                                title="Save"
                              >
                                <Save className="h-3.5 w-3.5" />
                              </button>
                              <button
                                onClick={() => setEditingId(null)}
                                className="rounded-lg bg-slate-700/50 p-1.5 text-slate-300 hover:bg-slate-700"
                                title="Cancel"
                              >
                                <X className="h-3.5 w-3.5" />
                              </button>
                            </>
                          ) : (
                            <button
                              onClick={() => startEdit(m)}
                              className="rounded-lg bg-slate-800 p-1.5 text-slate-300 hover:text-cyan-300"
                              title="Edit"
                            >
                              <Pencil className="h-3.5 w-3.5" />
                            </button>
                          )}
                          <button
                            onClick={() => actions.deleteMapping(m.id)}
                            className="rounded-lg bg-slate-800 p-1.5 text-slate-300 hover:text-rose-400"
                            title="Delete"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
