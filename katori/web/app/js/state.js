// Shared app state, profile/settings bootstrap, storage scoping by (instance_id, user.id), and undo.

import { get, post } from "./api.js";
import { toast, fail } from "./ui.js";

export const state = {
  me: null,
  instanceId: null,
  settings: {
    analysis: "agent_then_local",
    works_now: { agent_hook: false, alerts: false, local: false, local_error: "" },
    tz: "UTC",
    nudges: { lunch: { on: false, at: "15:00" }, evening: { on: false, at: "21:30" } },
    note_seen: true,
  },
  profile: null,
  targets: [],
  formula: [],
  warnings: [],
  online: true,
  seq: 0,
};

const listeners = new Set();
export function onState(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}
export function emit(kind = "refresh", detail = {}) {
  for (const fn of listeners) {
    try { fn(kind, detail); } catch (err) { console.error(err); }
  }
}

export function setOnline(flag) {
  if (state.online === flag) return;
  state.online = flag;
  emit(flag ? "online" : "offline");
}

export function storageKey(suffix) {
  if (!state.instanceId || !state.me?.id) return null;
  return `katori:${state.instanceId}:${state.me.id}:${suffix}`;
}

export const may = (feature) => Boolean(state.me?.admin || state.me?.features?.includes(feature));

export async function loadBasics() {
  const meRes = await get("/auth/me");
  state.me = meRes.user;
  state.instanceId = meRes.instance_id || null;
  if (!may("see")) return state;
  const [settingsRes, profRes] = await Promise.all([
    get("/settings"),
    get("/profile"),
  ]);
  state.settings = settingsRes;
  state.profile = profRes.profile;
  state.targets = profRes.targets || [];
  state.formula = profRes.formula || [];
  state.warnings = profRes.warnings || [];
  return state;
}

export async function refreshProfile() {
  const profRes = await get("/profile");
  state.profile = profRes.profile;
  state.targets = profRes.targets || [];
  state.formula = profRes.formula || [];
  state.warnings = profRes.warnings || [];
  emit("profile");
  return profRes;
}

export async function refreshSettings() {
  state.settings = await get("/settings");
  emit("settings");
  return state.settings;
}

export function targetMap(targets = state.targets) {
  return Object.fromEntries((targets || []).map((t) => [t.nutrient, t]));
}

export function hasTargets(targets = state.targets) {
  if (!state.profile) return false;
  if (state.profile.complete) return true;
  const own = state.profile.own || {};
  return Boolean(own.kcal != null || own.protein_g != null || own.carbs_g != null || own.fat_g != null);
}

export function notifyChange(msg, changeId, extraActions = []) {
  const actions = [...extraActions];
  if (changeId) {
    actions.push({
      label: "Undo",
      fn: () => undoChange(changeId),
    });
  }
  toast(msg, { actions });
}

export async function undoChange(changeId) {
  if (!changeId) return;
  try {
    await post(`/changes/${changeId}/undo`, {});
    emit("refresh");
    toast("Undone.");
  } catch (err) {
    fail(err);
  }
}
