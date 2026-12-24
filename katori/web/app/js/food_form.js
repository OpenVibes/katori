// Shared modals: New food from a label, Make my version, and 12-nutrient breakdown sheet.

import { post, put } from "./api.js";
import { h, btn, dialog, fail, debounce } from "./ui.js";
import {
  NUTRIENTS, ALL_UNITS, num, formatNutrient, amountWithUnit,
  SLOT_LABEL, clockTime,
} from "./fmt.js";
import { state, notifyChange, emit } from "./state.js";

const LABEL_CORE = [
  ["kcal", "Calories (kcal)", true],
  ["protein_g", "Protein (g)", false],
  ["carbs_g", "Carbs (g)", false],
  ["fat_g", "Fat (g)", false],
];

const LABEL_MORE = [
  ["fibre_g", "Fibre (g)"],
  ["sugar_g", "Sugar (g)"],
  ["sodium_mg", "Sodium (mg)"],
  ["iron_mg", "Iron (mg)"],
  ["calcium_mg", "Calcium (mg)"],
  ["b12_ug", "Vitamin B12 (µg)"],
  ["vitd_ug", "Vitamin D (µg)"],
  ["water_g", "Water (g)"],
];

export function openNewFoodModal({ initialName = "", alias = "", onCreated } = {}) {
  const nameInput = h("input.input", { type: "text", value: initialName, required: true, placeholder: "e.g. Amul paneer" });
  const dietSel = h("select.select",
    h("option", { value: "veg" }, "Veg"),
    h("option", { value: "egg" }, "Veg and egg"),
    h("option", { value: "non-veg" }, "Everything"),
  );
  const aliasInput = h("input.input", { type: "text", value: alias, placeholder: "Optional barcode or other names, comma-separated" });

  const perInputs = {};
  const coreFields = LABEL_CORE.map(([key, label, req]) => {
    const inp = h("input.input.tnum", {
      type: "number",
      step: "any",
      min: "0",
      max: key === "kcal" ? "1000" : "100",
      required: req,
      placeholder: req ? "Required" : "Unknown",
    });
    perInputs[key] = inp;
    return h("label.field", h("span", label), inp);
  });

  const moreFields = LABEL_MORE.map(([key, label]) => {
    const inp = h("input.input.tnum", {
      type: "number",
      step: "any",
      min: "0",
      placeholder: "Unknown",
    });
    perInputs[key] = inp;
    return h("label.field", h("span", label), inp);
  });

  const moreWrap = h("div.form-grid.hidden", moreFields);
  const moreToggle = btn("More nutrients", () => {
    const open = moreWrap.classList.toggle("hidden");
    moreToggle.textContent = open ? "More nutrients" : "Fewer nutrients";
  }, "subtle sm");

  const unitSel = h("select.select",
    ["serving", "piece", "slice", "katori", "bowl", "glass", "cup", "tbsp", "tsp"].map((u) =>
      h("option", { value: u }, u)
    )
  );
  const unitGrams = h("input.input.tnum", { type: "number", step: "any", min: "1", max: "2000", placeholder: "Grams (optional)" });
  const errEl = h("p.err-text");

  const form = h("form.stack", {
    onsubmit: async (e) => {
      e.preventDefault();
      errEl.textContent = "";
      const name = nameInput.value.trim();
      const kcalRaw = perInputs.kcal.value.trim();
      if (!name) { errEl.textContent = "Enter a name for this food."; return; }
      if (kcalRaw === "" || Number.isNaN(Number(kcalRaw))) {
        errEl.textContent = "Calories per 100 g are required.";
        return;
      }

      const per100 = { kcal: Number(kcalRaw) };
      for (const [key, inp] of Object.entries(perInputs)) {
        if (key === "kcal") continue;
        const v = inp.value.trim();
        if (v !== "") per100[key] = Number(v);
      }

      const aliases = aliasInput.value.split(",").map((s) => s.trim()).filter(Boolean);
      const submitBtn = form.querySelector('button[type="submit"]');
      if (submitBtn) submitBtn.disabled = true;

      try {
        const res = await post("/foods", {
          name,
          aliases,
          diet: dietSel.value,
          per100,
        });
        let created = res.data;
        const gVal = unitGrams.value.trim();
        if (gVal !== "" && Number(gVal) >= 1) {
          await put("/portions", { food: created.id, unit: unitSel.value, grams: Number(gVal) }).catch(() => {});
        }
        dlg.close();
        notifyChange(`Saved "${created.name}".`, res.changeId);
        emit("foods");
        onCreated?.(created);
      } catch (err) {
        errEl.textContent = err.message;
      } finally {
        if (submitBtn) submitBtn.disabled = false;
      }
    },
  },
    h("label.field", h("span", "Name"), nameInput),
    h("div.stack-sm",
      h("div.between",
        h("strong", "Per 100 g"),
        h("span.hint", "Leave empty what the label doesn't say."),
      ),
      h("div.form-grid", coreFields),
      h("div", moreToggle),
      moreWrap,
    ),
    h("div.stack-sm",
      h("span.field-label", "Weight of one piece or serving (optional)"),
      h("div.form-grid",
        h("label.field", h("span", "Unit"), unitSel),
        h("label.field", h("span", "Grams"), unitGrams),
      ),
    ),
    h("div.form-grid",
      h("label.field", h("span", "Diet"), dietSel),
      h("label.field", h("span", "Barcode or aliases"), aliasInput),
    ),
    errEl,
    h("div.row", { style: { justifyContent: "flex-end" } },
      btn("Cancel", () => dlg.close(), "ghost"),
      h("button.btn.primary", { type: "submit" }, "Save"),
    ),
  );

  const dlg = dialog({ title: "New food from a label", body: form, wide: true });
  return dlg;
}

export function openMakeVersionModal(food, { onCreated } = {}) {
  const nameInput = h("input.input", {
    type: "text",
    value: `Home ${food.name.toLowerCase()}`,
    required: true,
  });
  const slider = h("input.range-input", {
    type: "range",
    min: "0.5",
    max: "1.5",
    step: "0.05",
    value: "1",
    "aria-label": "Richness relative to the table",
  });
  const factorVal = h("strong.tnum", "1.0× (as in the table)");
  const previewBox = h("div.macro-strip");
  const errEl = h("p.err-text");

  const renderPreview = (per100, partial = []) => {
    const pSet = new Set(partial || []);
    previewBox.replaceChildren(
      ...["kcal", "protein_g", "carbs_g", "fat_g"].map((key) => {
        const meta = NUTRIENTS.find((n) => n.key === key);
        return h("div.macro-box",
          h("span.lbl", meta.label),
          h("span.val.tnum", formatNutrient(key, per100?.[key], pSet.has(key) ? 1 : 0)),
        );
      })
    );
  };
  renderPreview(food.per100, food.partial);

  const runDry = debounce(async () => {
    const s = Number(slider.value);
    const label = s === 1 ? "1.0× (as in the table)" : s < 1 ? `${num(s)}× (thinner)` : `${num(s)}× (richer)`;
    factorVal.textContent = label;
    try {
      const res = await post("/foods?dry=1", {
        name: nameInput.value.trim() || food.name,
        based_on: food.id,
        strength: s,
      });
      renderPreview(res.data.per100, res.data.partial);
      errEl.textContent = "";
    } catch (err) {
      errEl.textContent = err.message;
    }
  }, 140);

  slider.addEventListener("input", runDry);

  const form = h("form.stack", {
    onsubmit: async (e) => {
      e.preventDefault();
      errEl.textContent = "";
      const name = nameInput.value.trim();
      if (!name) { errEl.textContent = "Enter a name."; return; }
      const sub = form.querySelector('button[type="submit"]');
      if (sub) sub.disabled = true;
      try {
        const res = await post("/foods", {
          name,
          based_on: food.id,
          strength: Number(slider.value),
        });
        dlg.close();
        notifyChange(`Saved "${res.data.name}".`, res.changeId);
        emit("foods");
        onCreated?.(res.data);
      } catch (err) {
        errEl.textContent = err.message;
      } finally {
        if (sub) sub.disabled = false;
      }
    },
  },
    h("label.field", h("span", "Name"), nameInput),
    h("div.stack-sm",
      h("div.between", h("span.field-label", "Compared to the table"), factorVal),
      slider,
      h("div.between.hint", h("span", "Thinner"), h("span", "As in the table"), h("span", "Richer")),
    ),
    h("div.stack-sm",
      h("span.field-label", "Per 100 g"),
      previewBox,
    ),
    errEl,
    h("div.row", { style: { justifyContent: "flex-end" } },
      btn("Cancel", () => dlg.close(), "ghost"),
      h("button.btn.primary", { type: "submit" }, "Save"),
    ),
  );

  const dlg = dialog({ title: `Make my version of ${food.name}`, body: form });
  return dlg;
}

export function openNutrientsSheet({ title, nutrients, unknownMap = {}, unknownList = [], targets = [], meals = null, tz = "UTC" }) {
  const tMap = Object.fromEntries((targets || []).map((t) => [t.nutrient, t]));
  const uSet = new Set(unknownList || []);

  const rows = NUTRIENTS.map((meta) => {
    const val = nutrients?.[meta.key] ?? null;
    const unkCount = unknownMap?.[meta.key] ?? (uSet.has(meta.key) ? 1 : 0);
    const target = tMap[meta.key] || null;

    let statusEl = null;
    if (unkCount > 0) {
      const txt = meals
        ? `unknown in ${unkCount} ${unkCount === 1 ? "food" : "foods"}`
        : "unknown";
      statusEl = h("span.hint", txt);
    } else if (target && val != null) {
      const diff = val - target.value;
      if (diff > 0) {
        if (target.kind === "max") {
          statusEl = h("span.warn-text", `${amountWithUnit(meta.key, diff)} over the limit`);
        } else {
          statusEl = h("span.hint", `${amountWithUnit(meta.key, diff)} over`);
        }
      } else if (diff === 0 && target.kind === "aim") {
        statusEl = h("span.ok-text", "Reached");
      }
    }

    const contribRows = [];
    if (meals && meals.length) {
      for (const m of meals) {
        const mv = m.totals?.[meta.key];
        const mu = m.unknown?.[meta.key] || 0;
        if ((mv != null && mv > 0) || mu > 0) {
          contribRows.push(
            h("div.between.hint",
              h("span", `${SLOT_LABEL[m.slot] || m.slot} · ${clockTime(m.eaten_at, tz)} — ${m.title}`),
              h("span.tnum", formatNutrient(meta.key, mv, mu)),
            )
          );
        }
      }
    }

    return h("div.list-row", { style: { flexDirection: "column", alignItems: "stretch", gap: "4px" } },
      h("div.between",
        h("div",
          h("strong", meta.label),
          target ? h("span.hint", ` · ${target.kind === "max" ? "limit " : "target "}${amountWithUnit(meta.key, target.value)}`) : null,
        ),
        h("div.num-col", h("strong", formatNutrient(meta.key, val, unkCount))),
      ),
      statusEl,
      contribRows.length ? h("div.stack-sm", { style: { marginTop: "4px", gap: "2px" } }, contribRows) : null,
    );
  });

  return dialog({
    title,
    wide: true,
    body: h("div.list-panel", rows),
  });
}

export function unitOptionsForFood(food) {
  const seen = new Set();
  const out = [];
  for (const p of food?.portions || []) {
    if (!seen.has(p.unit)) { seen.add(p.unit); out.push({ unit: p.unit, grams: p.grams, mine: !!p.mine }); }
  }
  for (const u of ALL_UNITS) {
    if (!seen.has(u)) { seen.add(u); out.push({ unit: u, grams: null, mine: false }); }
  }
  return out;
}
