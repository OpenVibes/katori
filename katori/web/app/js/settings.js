// Settings screen: Who looks at your photos, AI access (keys + MCP commands), Reminders, What changed, Trash, Account.

import { get, post, patch, del } from "./api.js";
import { h, btn, icon, dialog, confirmBox, clear, toast, fail, copy } from "./ui.js";
import { scopeLabel, actorLabel, dayLabel, clockTime, SLOT_LABEL } from "./fmt.js";
import { state, refreshSettings, undoChange, notifyChange, emit, may } from "./state.js";
import { acc } from "./signin.js";

const ANALYSIS_MODES = [
  ["agent_then_local", "An agent, then my server", "Asks your agent first, then falls back to the model on this server."],
  ["agent", "An agent only", "Waits for an agent; never runs the local model."],
  ["local", "Only my server", "Uses the local model only. No photo leaves this server."],
];

export async function settingsPage(main, go, requestedTab = "") {
  let alive = true;
  let keys = [];
  let changes = [];
  let changesCursor = null;
  let trash = [];
  let activityTab = "changes";
  let kindFilter = "";

  const tabs = [
    ["diary", "Diary"],
    may("agents") && ["agents", "Agents"],
    ["account", "Account"],
    state.me?.admin && ["people", "People"],
  ].filter(Boolean);
  const tab = tabs.some(([k]) => k === requestedTab) ? requestedTab : "diary";

  async function loadAll() {
    const [kRes, cRes, tRes] = await Promise.all([
      may("agents") ? get("/keys").catch(() => ({ keys: [] })) : { keys: [] },
      may("see") ? get(`/changes?limit=12${kindFilter ? "&kinds=" + encodeURIComponent(kindFilter) : ""}`).catch(() => ({ changes: [], next_cursor: null })) : { changes: [], next_cursor: null },
      may("log") ? get("/meals?deleted=1&limit=50").catch(() => ({ meals: [] })) : { meals: [] },
      may("see") ? refreshSettings().catch(() => state.settings) : state.settings,
    ]);
    if (!alive) return;
    keys = kRes.keys || [];
    changes = cRes.changes || [];
    changesCursor = cRes.next_cursor || null;
    trash = tRes.meals || [];
    draw();
  }

  async function loadMoreChanges() {
    if (!changesCursor) return;
    try {
      const res = await get(`/changes?limit=20&cursor=${encodeURIComponent(changesCursor)}${kindFilter ? "&kinds=" + encodeURIComponent(kindFilter) : ""}`);
      if (!alive) return;
      changes = [...changes, ...(res.changes || [])];
      changesCursor = res.next_cursor || null;
      draw();
    } catch (err) { fail(err); }
  }

  async function changeAnalysisMode(nextMode) {
    const prev = state.settings.analysis;
    if (nextMode === prev) return;

    if (prev === "local" && nextMode !== "local") {
      const ok = await confirmBox(
        "Allow agents to see your photos?",
        "Agents will be able to see your photos, also the ones from before.",
        "Allow",
        "primary",
      );
      if (!ok) { draw(); return; }
    }

    try {
      const res = await patch("/settings", { analysis: nextMode });
      state.settings = res.data;
      emit("settings");
      const w = state.settings.works_now || {};
      if (nextMode === "local") {
        toast("Agents can't see your photos any more.");
      } else if (nextMode === "agent_then_local" && !w.agent_hook && !w.alerts) {
        toast("No agent is set up yet, so your server's model does it.");
      } else if (nextMode === "local" && !w.local) {
        toast("The model isn't running, so photos will wait.");
      } else if (nextMode === "agent" && !w.agent_hook && !w.alerts) {
        toast("No agent hook or alerts are set up yet, so photos will wait.");
      } else {
        toast("Photo analysis setting saved.");
      }
      if (nextMode === "local" && !w.local) {
        toast("The model isn't running, so photos will wait.");
      }
      draw();
    } catch (err) {
      fail(err);
      draw();
    }
  }

  function openNewKeyModal() {
    const nameInp = h("input.input", { type: "text", placeholder: "e.g. Claude", required: true });
    const scopeSel = h("select.select",
      h("option", { value: "read" }, "Can read"),
      h("option", { value: "analyse", selected: true }, "Can analyse meals"),
      h("option", { value: "full" }, "Can do everything"),
    );
    const out = h("div.stack");
    const form = h("form.stack", {
      onsubmit: async (e) => {
        e.preventDefault();
        const name = nameInp.value.trim();
        if (!name) return;
        try {
          const res = await post("/keys", { name, scope: scopeSel.value });
          const token = res.data.token;
          const mcpUrl = `${location.origin}/mcp`;
          const claudeCmd = `claude mcp add --transport http katori ${mcpUrl} --header "Authorization: Bearer ${token}"`;
          out.replaceChildren(
            h("p.warn-text", { style: { margin: 0 } }, "Copy it now, it isn't shown again."),
            h("pre.code-block", token),
            btn("Copy key", () => copy(token, "Key copied."), "primary sm", "copy"),
            h("span.field-label", "Connect an agent over MCP"),
            h("pre.code-block", claudeCmd),
            btn("Copy command", () => copy(claudeCmd, "Command copied."), "ghost sm", "copy"),
          );
          form.classList.add("hidden");
          loadAll();
        } catch (err) { fail(err); }
      },
    },
      h("label.field", h("span", "Name"), nameInp),
      h("label.field", h("span", "Scope"), scopeSel),
      h("button.btn.primary", { type: "submit" }, "Create key"),
    );

    dialog({ title: "New API key", body: h("div.stack", form, out), wide: true });
  }

  function renderPhotoSection() {
    const s = state.settings;
    const w = s.works_now || {};
    const modelName = s.local_model || w.local_model;
    const modelLabel = modelName ? `Model ${modelName}` : "Local model";
    const modelStatus = w.local
      ? "ready"
      : `not reachable${w.local_error ? ` (${w.local_error})` : ""}`;

    return h("section.panel.stack",
      h("h2.sec-title", "Who looks at your photos"),
      h("div.stack-sm", ANALYSIS_MODES.map(([val, title, sub]) =>
        h("label.radio-card",
          h("input", {
            type: "radio",
            name: "analysis_mode",
            value: val,
            checked: s.analysis === val,
            onchange: () => changeAnalysisMode(val),
          }),
          h("div",
            h("strong", title),
            h("div.hint", sub),
          ),
        )
      )),
      h("p.hint", "Agents such as Claude or Codex send the photo to their provider. With 'Only my server' no photo leaves it, old ones included."),
      h("div.list-panel",
        h("div.list-row", h("span", "Agent hook"), h("strong", w.agent_hook ? "set" : "not set")),
        h("div.list-row", h("span", "Alerts"), h("strong", w.alerts ? "on" : "off")),
        h("div.list-row", h("span", modelLabel), h("strong", modelStatus)),
      ),
    );
  }

  function renderKeysSection() {
    return h("section.panel.stack",
      h("div.between",
        h("h2.sec-title", "AI access"),
        btn("New key", openNewKeyModal, "primary sm", "key"),
      ),
      keys.length
        ? h("div.list-panel", keys.map((k) =>
            h("div.list-row", { style: { flexWrap: "wrap" } },
              h("div.grow",
                h("strong", k.name),
                h("div.hint.tnum", `${scopeLabel(k.scope)} · ${k.prefix}… · ${k.last_used_at ? "last used " + clockTime(k.last_used_at, state.settings.tz) : "never used"}`),
              ),
              btn("Revoke", async () => {
                const ok = await confirmBox(`Revoke "${k.name}"?`, "Any agent using this key will lose access at once.", "Revoke", "danger");
                if (!ok) return;
                try {
                  await del(`/keys/${k.id}`);
                  toast(`Revoked ${k.name}.`);
                  loadAll();
                } catch (err) { fail(err); }
              }, "danger-outline sm"),
            )
          ))
        : h("p.hint", "No API keys yet. Create one to connect Claude or another MCP client."),
    );
  }

  function renderRemindersSection() {
    const nudges = state.settings.nudges || { lunch: { on: false, at: "15:00" }, evening: { on: false, at: "21:30" } };

    const rowFor = (key, label) => {
      const n = nudges[key] || { on: false, at: key === "lunch" ? "15:00" : "21:30" };
      const lblSpan = h("span", `${label} by ${n.at}`);
      const chk = h("input", {
        type: "checkbox",
        checked: !!n.on,
        style: { width: "20px", height: "20px", accentColor: "var(--beet)" },
        onchange: saveNudge,
      });
      const timeInp = h("input.input.tnum", {
        type: "time",
        value: n.at,
        style: { width: "130px" },
        "aria-label": `${label} time`,
        onchange: saveNudge,
      });
      async function saveNudge() {
        const atVal = timeInp.value || n.at;
        lblSpan.textContent = `${label} by ${atVal}`;
        try {
          const next = { ...nudges, [key]: { on: chk.checked, at: atVal } };
          const res = await patch("/settings", { nudges: next });
          state.settings = res.data;
          toast("Reminder saved.");
        } catch (err) { fail(err); }
      }
      return h("div.list-row", { style: { flexWrap: "wrap" } },
        h("label.row.grow", { style: { cursor: "pointer", minHeight: "44px" } }, chk, lblSpan),
        timeInp,
      );
    };

    return h("section.panel.stack-sm",
      h("div.between",
        h("h2.sec-title", "Reminders"),
        h("span.hint", "Sent by the phone app."),
      ),
      h("div.list-panel",
        rowFor("lunch", "No lunch"),
        rowFor("evening", "The day"),
      ),
    );
  }

  function renderActivitySection() {
    const tz = state.settings.tz || "UTC";
    const filterSel = h("select.select", {
      style: { width: "auto", minWidth: "160px" },
      "aria-label": "Filter changes",
      onchange: () => { kindFilter = filterSel.value; loadAll(); },
    },
      h("option", { value: "", selected: kindFilter === "" }, "All changes"),
      h("option", { value: "katori.meal.created,katori.meal.updated,katori.meal.confirmed,katori.meal.deleted", selected: kindFilter.includes("meal") }, "Meals"),
      h("option", { value: "katori.portion.created,katori.portion.updated,katori.portion.deleted", selected: kindFilter.includes("portion") }, "Portions"),
      h("option", { value: "katori.food.created,katori.food.updated,katori.food.deleted", selected: kindFilter.includes("food") }, "Foods"),
      h("option", { value: "katori.weight.created,katori.weight.deleted", selected: kindFilter.includes("weight") }, "Weights"),
    );

    let body;
    if (activityTab === "changes") {
      if (!changes.length) {
        body = h("p.hint", "No recorded changes yet.");
      } else {
        // Group by local day
        const groups = new Map();
        for (const c of changes) {
          const d = (c.at || "").slice(0, 10);
          if (!groups.has(d)) groups.set(d, []);
          groups.get(d).push(c);
        }
        body = h("div.stack",
          [...groups.entries()].map(([day, list]) =>
            h("div.stack-sm",
              h("span.field-label", dayLabel(day, tz)),
              h("div.list-panel", list.map((c) =>
                h("div.list-row", { style: { flexWrap: "wrap" } },
                  h("div.grow",
                    h("strong", c.title || c.object),
                    h("div.hint", `${c.summary || c.kind} · ${actorLabel(c.actor)} · ${clockTime(c.at, tz)}${c.undone ? " · undone" : ""}`),
                  ),
                  c.can_undo && !c.undone && may("log")
                    ? btn("Undo", async () => { await undoChange(c.id); loadAll(); }, "ghost sm", "undo")
                    : null,
                )
              )),
            )
          ),
          changesCursor ? h("div", btn("Show more", loadMoreChanges, "ghost sm")) : null,
        );
      }
    } else {
      body = trash.length
        ? h("div.list-panel", trash.map((m) =>
            h("div.list-row", { style: { flexWrap: "wrap" } },
              h("div.grow",
                h("strong", m.title || SLOT_LABEL[m.slot] || "Meal"),
                h("div.hint.tnum", `${dayLabel(m.day, tz)} · ${clockTime(m.eaten_at, tz)}`),
              ),
              h("div.row", { style: { gap: "8px" } },
                btn("Restore", async () => {
                  try {
                    const res = await post(`/meals/${m.id}/restore`, {});
                    notifyChange("Meal restored.", res.changeId);
                    emit("meal");
                    loadAll();
                  } catch (err) { fail(err); }
                }, "ghost sm"),
                btn("Delete forever", async () => {
                  const ok = await confirmBox("Delete forever?", "The photo is removed for good.", "Delete forever", "danger");
                  if (!ok) return;
                  try {
                    await del(`/meals/${m.id}?forever=1`);
                    toast("Deleted forever.");
                    loadAll();
                  } catch (err) { fail(err); }
                }, "danger-outline sm"),
              ),
            )
          ))
        : h("p.hint", "Trash is empty. Deleted meals stay here for 30 days.");
    }

    return h("section.panel.stack",
      h("div.between", { style: { flexWrap: "wrap" } },
        h("div.seg",
          h("button.seg-btn", {
            type: "button",
            "aria-pressed": String(activityTab === "changes"),
            onclick: () => { activityTab = "changes"; draw(); },
          }, "What changed"),
          may("log") ? h("button.seg-btn", {
            type: "button",
            "aria-pressed": String(activityTab === "trash"),
            onclick: () => { activityTab = "trash"; draw(); },
          }, `Trash${trash.length ? ` (${trash.length})` : ""}`) : null,
        ),
        activityTab === "changes" ? filterSel : null,
      ),
      body,
    );
  }

  function renderAccountSection() {
    const nameInp = h("input.input", { type: "text", value: state.me?.name || "", required: true });
    const hasPw = state.me?.has_password !== false;
    const curPass = h("input.input", { type: "password", autocomplete: "current-password", required: hasPw });
    const newPass = h("input.input", { type: "password", autocomplete: "new-password", required: true, minlength: 10 });
    const ssoBox = h("div");
    const reloadAccount = async () => {
      const r = await get("/auth/me");
      state.me = r.user;
      draw();
    };
    const panel = h("section.panel.stack",
      h("h2.sec-title", "Account"),
      h("p.hint", (state.me?.email || "") + (state.me?.admin ? " · you may do everything on this server" : "")),
      h("form.row-wrap", {
        onsubmit: async (e) => {
          e.preventDefault();
          try {
            const res = await patch("/auth/me", { name: nameInp.value.trim() });
            state.me = res.data.user;
            toast("Name saved.");
            emit("refresh");
          } catch (err) { fail(err); }
        },
      },
        h("label.field.grow", h("span", "Name"), nameInp),
        h("button.btn", { type: "submit", style: { alignSelf: "flex-end" } }, "Save"),
      ),
      ssoBox,
      h("form.stack-sm", {
        onsubmit: async (e) => {
          e.preventDefault();
          if (newPass.value.length < 10) { toast("At least 10 characters.", { bad: true }); return; }
          try {
            await post("/auth/password", { current: hasPw ? curPass.value : "", new: newPass.value });
            curPass.value = "";
            newPass.value = "";
            toast(hasPw ? "Password updated. Other sessions signed out." : "Password saved. You can sign in with your email now.");
            await reloadAccount();
          } catch (err) { fail(err); }
        },
      },
        h("strong", hasPw ? "Change password" : "Set a password"),
        hasPw
          ? h("div.form-grid",
              h("label.field", h("span", "Current password"), curPass),
              h("label.field", h("span", "New password"), newPass),
            )
          : h("div.stack-sm",
              h("p.hint", "None yet: you sign in with single sign-on. Set one to sign in with your email too."),
              h("label.field", h("span", "New password"), newPass),
            ),
        h("p.hint", "At least 10 characters."),
        h("div", h("button.btn", { type: "submit" }, hasPw ? "Change password" : "Set a password")),
      ),
      h("div.between", { style: { paddingTop: "12px", borderTop: "1px solid var(--line)", flexWrap: "wrap" } },
        h("div",
          h("strong", "Sign out everywhere"),
          h("div.hint", "This also turns off all keys."),
        ),
        btn("Sign out everywhere", async () => {
          const ok = await confirmBox("Sign out everywhere?", "This also turns off all keys.", "Sign out everywhere", "danger");
          if (!ok) return;
          try {
            await post("/auth/logout-all", {});
            state.me = null;
            go("#/login");
          } catch (err) { fail(err); }
        }, "danger-outline sm"),
      ),
    );
    (async () => {
      const st = await get("/auth/state").catch(() => ({}));
      if (!alive || (!st.sso && !state.me?.sso)) return;
      const inner = h("div");
      ssoBox.append(h("div.stack-sm", h("strong", "Single sign-on"), inner));
      await acc.signOn(inner, state.me, { back: "/app/#/settings/account", changed: reloadAccount });
    })();
    return panel;
  }

  function renderPeopleSection() {
    const inner = h("div");
    acc.people(inner, state.me).catch((err) => { inner.replaceChildren(h("p.err-text", err.message)); });
    return h("section.panel.stack", h("h2.sec-title", "People"), inner);
  }

  function draw() {
    if (!alive) return;
    const nav = h("nav.tabs", { role: "tablist", "aria-label": "Settings" }, tabs.map(([k, label]) =>
      h("a.tab", {
        href: k === "diary" ? "#/settings" : `#/settings/${k}`,
        role: "tab",
        "aria-selected": String(k === tab),
      }, label)
    ));
    let body;
    if (tab === "agents") body = renderKeysSection();
    else if (tab === "account") body = renderAccountSection();
    else if (tab === "people") body = renderPeopleSection();
    else body = h("div.stack",
      state.me?.admin ? renderPhotoSection() : null,
      state.me?.admin ? renderRemindersSection() : null,
      renderActivitySection(),
    );
    clear(main).append(
      h("div.onboard-wrap.stack",
        !state.online ? h("div.offline-bar", icon("wifiOff"), "Can't reach the server. Trying again…") : null,
        h("h1.page-title", "Settings"),
        nav,
        body,
      )
    );
  }

  clear(main).append(
    h("div.onboard-wrap.stack",
      h("h1.page-title", "Settings"),
      h("div.panel", h("div.skel", { style: { height: "160px", width: "100%" } })),
    )
  );
  if (tab === "people" || tab === "account") {
    draw();
  } else {
    await loadAll();
  }
  return () => { alive = false; };
}
