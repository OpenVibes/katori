// In-place 2-tap food item editor, swap food modal, and live add-food search for the Meal screen.

import { get, post, patch, del } from "./api.js";
import { h, btn, ibtn, dialog, menu, toast, fail, debounce } from "./ui.js";
import {
  HALF_STEP_UNITS, num, pluralizeUnit, itemSubtitle, confidenceDot, kcalText, proteinText,
} from "./fmt.js";
import { state, notifyChange, undoChange, emit, may } from "./state.js";
import { openNutrientsSheet, openNewFoodModal, unitOptionsForFood } from "./food_form.js";

function showLearnedToast(learned, changeId) {
  if (!learned) {
    if (changeId) notifyChange("Updated.", changeId);
    return;
  }
  const p = learned.portion;
  const nm = (p.name || "food").toLowerCase();
  const msg = learned.was != null
    ? `Your ${nm} is now ${num(p.grams)} g, was ${num(learned.was)} g.`
    : `From now on your ${nm} is ${num(p.grams)} g.`;
  const actions = [];
  if (learned.change_id) actions.push({ label: "Just this time", fn: () => undoChange(learned.change_id) });
  if (changeId) actions.push({ label: "Undo", fn: () => undoChange(changeId) });
  toast(msg, { actions });
}

export function openSwapModal(meal, item, onUpdated) {
  const qInp = h("input.input", { type: "search", value: item.name || "", placeholder: "Search foods" });
  const results = h("div.stack-sm");
  let seq = 0;

  const search = debounce(async () => {
    const mine = ++seq;
    try {
      const res = await get(`/foods?q=${encodeURIComponent(qInp.value.trim())}&limit=12`);
      if (mine !== seq) return;
      const list = res.foods || [];
      if (!list.length) {
        results.replaceChildren(
          h("p.hint", qInp.value.trim() ? `No food called '${qInp.value.trim()}'.` : "No foods found."),
          btn("Make it a food", () => {
            dlg.close();
            openNewFoodModal({
              initialName: qInp.value.trim() || item.name,
              onCreated: async (created) => {
                const r = await patch(`/meals/${meal.id}/items/${item.id}`, { food: created.id });
                notifyChange(`Swapped to ${created.name}.`, r.changeId);
                onUpdated(r.data.meal);
              },
            });
          }, "ghost sm"),
        );
        return;
      }
      results.replaceChildren(
        h("div.search-results", list.map((f) => {
          const u = f.usual || f.portions?.[0];
          const per = u ? `${num(u.grams)} g` : "per 100 g";
          return h("button.search-row", {
            type: "button",
            onclick: async () => {
              try {
                const r = await patch(`/meals/${meal.id}/items/${item.id}`, { food: f.id });
                dlg.close();
                notifyChange(`Swapped to ${f.name}.`, r.changeId);
                emit("meal", { meal: r.data.meal });
                onUpdated(r.data.meal);
              } catch (err) { fail(err); }
            },
          },
            h("div", h("strong", f.name), h("div.hint", per)),
            h("span.hint.tnum", `${kcalText(f.per100?.kcal)} · ${proteinText(f.per100?.protein_g)}`),
          );
        }))
      );
    } catch (err) {
      results.replaceChildren(h("p.err-text", err.message));
    }
  }, 150);

  qInp.addEventListener("input", search);
  const dlg = dialog({ title: `Swap ${item.name}`, body: h("div.stack", qInp, results) });
  search();
}

export function renderFoodItemRow(meal, item, { isOpen, onToggle, onMealChange, ensureFoodDetails }) {
  if (item.food === null) {
    return h("div.food-item", { "data-item-id": String(item.id) },
      h("div.list-row", { style: { flexWrap: "wrap" } },
        h("div.grow",
          h("div.food-item-name", `${item.name} · ${num(item.grams)} g · nutrients unknown`),
          h("div.food-item-sub", "Not in food tables yet"),
        ),
        h("div.row", { style: { gap: "8px" } },
          btn("Find it", () => openSwapModal(meal, item, onMealChange), "primary sm"),
          btn("Make it a food", () => openNewFoodModal({
            initialName: item.name,
            onCreated: async (created) => {
              const r = await patch(`/meals/${meal.id}/items/${item.id}`, { food: created.id });
              notifyChange(`Matched ${created.name}.`, r.changeId);
              onMealChange(r.data.meal);
            },
          }), "ghost sm"),
          ibtn("trash", `Delete ${item.name}`, async () => {
            try {
              const r = await del(`/meals/${meal.id}/items/${item.id}`);
              notifyChange(`Removed ${item.name}.`, r.changeId);
              onMealChange(r.data);
            } catch (err) { fail(err); }
          }),
        ),
      ),
    );
  }

  const headSub = h("div.food-item-sub.tnum", itemSubtitle(item));
  const kcalLine = item.nutrients?.kcal != null ? `${Math.round(item.nutrients.kcal)} kcal` : "kcal unknown";
  const protLine = item.nutrients?.protein_g != null ? `${num(item.nutrients.protein_g)} g protein` : "protein unknown";
  const rightEl = h("div.food-item-right.tnum", h("strong", kcalLine), h("span", protLine));

  const headBtn = h("button.food-item-head", {
    type: "button",
    "aria-expanded": String(isOpen),
    onclick: () => { if (may("log")) onToggle(); },
  },
    confidenceDot(item.confidence),
    h("div.food-item-main", h("div.food-item-name", item.name), headSub),
    rightEl,
  );

  if (!isOpen) return h("div.food-item", { "data-item-id": String(item.id) }, headBtn);

  let localCount = item.count;
  let localGrams = item.grams;
  const step = HALF_STEP_UNITS.has(item.unit) ? 0.5 : 1;

  const countDisplay = h("span.stepper-val.tnum", localCount != null ? num(localCount) : "");
  const gramsInput = h("input.input.grams-input.tnum", {
    type: "number",
    step: "any",
    min: "1",
    max: "5000",
    value: num(localGrams),
    "aria-label": `Weight of ${item.name} in grams`,
    "data-item-grams": String(item.id),
  });
  const eachHint = h("span.hint.tnum",
    item.unit && item.unit !== "g" && item.unit_grams != null ? `${num(item.unit_grams)} g each` : ""
  );

  const savePatch = debounce(async (payload, prevSnapshot) => {
    try {
      const res = await patch(`/meals/${meal.id}/items/${item.id}`, payload);
      emit("meal", { meal: res.data.meal });
      showLearnedToast(res.data.learned, res.changeId);
      onMealChange(res.data.meal, { preserveFocus: true });
    } catch {
      localCount = prevSnapshot.count;
      localGrams = prevSnapshot.grams;
      countDisplay.textContent = localCount != null ? num(localCount) : "";
      gramsInput.value = num(localGrams);
      headSub.textContent = itemSubtitle(prevSnapshot);
      toast("Couldn't save that. Try again.", { bad: true });
    }
  }, 400);

  const openUnitPicker = async (anchor) => {
    const food = await ensureFoodDetails(item.food);
    const opts = unitOptionsForFood(food);
    menu(anchor, opts.map((o) => ({
      label: o.grams != null ? `${o.unit} (${num(o.grams)} g${o.mine ? ", yours" : ""})` : o.unit,
      fn: async () => {
        try {
          const payload = o.unit === "g" ? { unit: "g", grams: item.grams } : { unit: o.unit };
          const res = await patch(`/meals/${meal.id}/items/${item.id}`, payload);
          notifyChange(`Changed unit to ${o.unit}.`, res.changeId);
          emit("meal", { meal: res.data.meal });
          onMealChange(res.data.meal);
        } catch (err) { fail(err); }
      },
    })));
  };

  let qtyControl;
  if (item.unit && item.unit !== "g") {
    const unitBtn = btn(pluralizeUnit(item.unit, localCount), () => openUnitPicker(unitBtn), "ghost sm", "down");
    unitBtn.disabled = !state.online;

    const applyCount = (delta) => {
      const prev = { ...item, count: localCount, grams: localGrams };
      const next = Math.round((Number(localCount || 0) + delta) * 100) / 100;
      if (next <= 0) { toast("Delete the food instead."); return; }
      localCount = Math.min(100, next);
      countDisplay.textContent = num(localCount);
      unitBtn.lastChild.textContent = pluralizeUnit(item.unit, localCount);
      if (item.unit_grams) {
        localGrams = Math.round(localCount * item.unit_grams * 10) / 10;
        gramsInput.value = num(localGrams);
        headSub.textContent = `${num(localCount)} ${pluralizeUnit(item.unit, localCount)} · ${num(localGrams)} g`;
      }
      savePatch({ count: localCount }, prev);
    };

    const decBtn = h("button", { type: "button", "aria-label": `Decrease ${item.name}`, disabled: !state.online, onclick: () => applyCount(-step) }, "−");
    const incBtn = h("button", { type: "button", "aria-label": `Increase ${item.name}`, disabled: !state.online, onclick: () => applyCount(step) }, "+");
    qtyControl = h("div.stepper-row", h("div.stepper", decBtn, countDisplay, incBtn), unitBtn);
  } else {
    const chooseUnitBtn = btn("Choose a unit", () => openUnitPicker(chooseUnitBtn), "ghost sm", "down");
    chooseUnitBtn.disabled = !state.online;
    qtyControl = h("div.stepper-row", chooseUnitBtn);
  }

  gramsInput.addEventListener("input", () => {
    const v = Number(gramsInput.value);
    if (!v || v < 1 || v > 5000) return;
    const prev = { ...item, count: localCount, grams: localGrams };
    localGrams = v;
    if (item.unit && item.unit !== "g" && localCount) {
      eachHint.textContent = `${num(Math.round((v / localCount) * 10) / 10)} g each`;
    }
    savePatch({ grams: v }, prev);
  });

  gramsInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      const v = Number(gramsInput.value);
      if (v >= 1 && v <= 5000) savePatch.flush({ grams: v }, { ...item });
    }
  });

  const editor = h("div.food-editor",
    qtyControl,
    h("div.row-wrap",
      h("div.grams-inline", h("span.field-label", "Weight"), gramsInput, h("span.quiet", "g")),
      eachHint,
    ),
    h("div.row-wrap",
      btn("Swap", () => openSwapModal(meal, item, onMealChange), "ghost sm", "swap"),
      btn("All nutrients", () => openNutrientsSheet({
        title: `${item.name} (${num(item.grams)} g)`,
        nutrients: item.nutrients,
        unknownList: item.unknown,
      }), "ghost sm"),
      btn("Delete", async () => {
        try {
          const res = await del(`/meals/${meal.id}/items/${item.id}`);
          notifyChange(`Removed ${item.name}.`, res.changeId);
          emit("meal", { meal: res.data });
          onMealChange(res.data, { closeItem: true });
        } catch (err) { fail(err); }
      }, "danger-outline sm", "trash"),
    ),
  );

  if (!state.online) editor.querySelectorAll("button, input").forEach((el) => { el.disabled = true; });
  return h("div.food-item.open", { "data-item-id": String(item.id) }, headBtn, editor);
}

export function renderAddFoodBox(meal, onMealChange) {
  const inp = h("input.input", {
    type: "search",
    placeholder: "Add a food…",
    "aria-label": "Add a food",
    disabled: !state.online,
  });
  const resBox = h("div");
  let seq = 0;

  const doSearch = debounce(async () => {
    const q = inp.value.trim();
    const mine = ++seq;
    if (!q) { resBox.replaceChildren(); return; }
    try {
      const res = await get(`/foods?q=${encodeURIComponent(q)}&limit=8`);
      if (mine !== seq) return;
      const list = res.foods || [];
      if (!list.length) {
        resBox.replaceChildren(
          h("div.panel.between", { style: { marginTop: "8px", flexWrap: "wrap" } },
            h("span.hint", `No food called '${q}'.`),
            btn("Make it a food", () => openNewFoodModal({
              initialName: q,
              onCreated: async (created) => {
                const r = await post(`/meals/${meal.id}/items`, { food: created.id, grams: 100 });
                inp.value = "";
                resBox.replaceChildren();
                notifyChange(`Added ${created.name}.`, r.changeId);
                emit("meal", { meal: r.data });
                onMealChange(r.data);
              },
            }), "ghost sm"),
          )
        );
        return;
      }
      resBox.replaceChildren(
        h("div.search-results", list.map((f) => {
          const u = f.usual || (f.portions?.[0] ? { count: 1, unit: f.portions[0].unit, grams: f.portions[0].grams } : { count: null, unit: null, grams: 100 });
          const scale = (u.grams || 100) / 100;
          const k = f.per100?.kcal != null ? Math.round(f.per100.kcal * scale) : null;
          const p = f.per100?.protein_g != null ? Math.round(f.per100.protein_g * scale * 10) / 10 : null;
          const amtLabel = u.count && u.unit ? `${num(u.count)} ${pluralizeUnit(u.unit, u.count)} (${num(u.grams)} g)` : `${num(u.grams)} g`;
          return h("button.search-row", {
            type: "button",
            onclick: async () => {
              try {
                const payload = u.count && u.unit ? { food: f.id, count: u.count, unit: u.unit } : { food: f.id, grams: u.grams };
                const r = await post(`/meals/${meal.id}/items`, payload);
                inp.value = "";
                resBox.replaceChildren();
                notifyChange(`Added ${f.name}.`, r.changeId);
                emit("meal", { meal: r.data });
                onMealChange(r.data);
              } catch (err) { fail(err); }
            },
          },
            h("div", h("strong", f.name), h("div.hint", amtLabel)),
            h("span.hint.tnum", `${kcalText(k)} · ${proteinText(p)}`),
          );
        }))
      );
    } catch (err) {
      resBox.replaceChildren(h("p.err-text", err.message));
    }
  }, 150);

  inp.addEventListener("input", doSearch);
  return {
    el: h("section.stack-sm", h("label.field", h("span", "Add a food"), inp), resBox),
    input: inp,
  };
}
