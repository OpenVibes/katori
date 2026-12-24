// Cmd+K / Ctrl+K quick jump palette: pages, days, meals, and foods.

import { get } from "./api.js";
import { h, icon, dialog, debounce } from "./ui.js";
import { todayIso, shiftDate, dayLabel, clockTime } from "./fmt.js";
import { state } from "./state.js";
import { openAddMeal } from "./add_meal.js";

export function openPalette(go) {
  const tz = state.settings.tz || "UTC";
  const today = todayIso(tz);
  const yesterday = shiftDate(today, -1);

  const staticItems = [
    { label: "Today", sub: "What's left today", ic: "today", run: () => go("#/today") },
    { label: "Yesterday", sub: dayLabel(yesterday, tz), ic: "cal", run: () => go(`#/today/${yesterday}`) },
    { label: "Week", sub: "Averages, streak and weight", ic: "week", run: () => go("#/week") },
    { label: "Foods", sub: "Search, portions and favourites", ic: "foods", run: () => go("#/foods") },
    { label: "Profile", sub: "About you and targets", ic: "user", run: () => go("#/profile") },
    { label: "Settings", sub: "Photo privacy, keys, changes, trash", ic: "gear", run: () => go("#/settings") },
    { label: "Add meal", sub: "Photo, type, or barcode", ic: "plus", run: () => openAddMeal() },
  ];

  const input = h("input.input", {
    type: "search",
    placeholder: "Jump to a day, meal, food or page…",
    "aria-label": "Jump anywhere",
  });
  const listEl = h("div.list-panel");
  let shown = [...staticItems];
  let idx = 0;
  let seq = 0;

  function renderList() {
    if (!shown.length) {
      listEl.replaceChildren(h("div.list-row", h("span.hint", "Nothing matches.")));
      return;
    }
    listEl.replaceChildren(...shown.map((it, i) =>
      h("button.list-row-btn", {
        type: "button",
        style: i === idx ? { background: "var(--hover)" } : undefined,
        onmousemove: () => { if (idx !== i) { idx = i; renderList(); } },
        onclick: () => { dlg.close(); it.run(); },
      },
        h("div.row.grow",
          icon(it.ic || "search"),
          h("div",
            h("strong", it.label),
            it.sub ? h("div.hint", it.sub) : null,
          ),
        ),
      )
    ));
  }

  const search = debounce(async () => {
    const q = input.value.trim();
    const mine = ++seq;
    const ql = q.toLowerCase();
    const matchedStatic = staticItems.filter((s) =>
      !ql || s.label.toLowerCase().includes(ql) || s.sub.toLowerCase().includes(ql)
    );
    const dynamic = [];
    if (/^\d{4}-\d{2}-\d{2}$/.test(q)) {
      dynamic.push({ label: `Go to ${dayLabel(q, tz)}`, sub: q, ic: "cal", run: () => go(`#/today/${q}`) });
    }
    if (q.length >= 2 && state.online) {
      try {
        const [mRes, fRes] = await Promise.all([
          get(`/meals?q=${encodeURIComponent(q)}&limit=5`).catch(() => ({ meals: [] })),
          get(`/foods?q=${encodeURIComponent(q)}&limit=5`).catch(() => ({ foods: [] })),
        ]);
        if (mine !== seq) return;
        for (const m of mRes.meals || []) {
          dynamic.push({
            label: m.title,
            sub: `${dayLabel(m.day, tz)} · ${clockTime(m.eaten_at, tz)}`,
            ic: "today",
            run: () => go(`#/meal/${m.id}`),
          });
        }
        for (const f of fRes.foods || []) {
          dynamic.push({
            label: f.name,
            sub: "Food",
            ic: "foods",
            run: () => go(`#/foods/${encodeURIComponent(f.id)}`),
          });
        }
      } catch {
        // offline
      }
    }
    shown = [...dynamic, ...matchedStatic];
    idx = 0;
    renderList();
  }, 140);

  input.addEventListener("input", search);
  const body = h("div.stack-sm", input, listEl);
  body.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      idx = (idx + 1) % Math.max(shown.length, 1);
      renderList();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      idx = (idx - 1 + Math.max(shown.length, 1)) % Math.max(shown.length, 1);
      renderList();
    } else if (e.key === "Enter" && shown[idx]) {
      e.preventDefault();
      const item = shown[idx];
      dlg.close();
      item.run();
    }
  });

  renderList();
  const dlg = dialog({
    title: "Jump to…",
    body,
    initialFocus: () => input,
  });
  return dlg;
}
