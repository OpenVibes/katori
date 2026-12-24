// Meal detail screen: photo lightbox, slot/time editor, 2-tap in-place food fixes, learning toast, Looks right.

import { get, post, patch, del, photoUrl } from "./api.js";
import { h, btn, ibtn, icon, dialog, confirmBox, menu, clear, toast, fail, debounce, uuid } from "./ui.js";
import {
  NUTRIENT_MAP, SLOTS, HALF_STEP_UNITS, num, formatNutrient, itemSubtitle,
  mealWhenLabel, mealStatusInfo, analysingMessage, failedReasonCopy,
  confidenceDot, toLocalDateTimeInput, dayLabel, kcalText, proteinText,
} from "./fmt.js";
import { state, notifyChange, undoChange, emit, onState } from "./state.js";
import { openNutrientsSheet, openNewFoodModal, unitOptionsForFood } from "./food_form.js";
import { failedActionsForMeal } from "./today.js";

export async function mealPage(main, mealId, go, opts = {}) {
  const tz = state.settings.tz || "UTC";
  let alive = true;
  let meal = null;
  let openItemId = null;
  let tickTimer = null;
  const foodCache = new Map();
  let addSearchInput = null;

  clear(main).append(
    h("div.meal-detail-wrap.stack",
      h("div.skel", { style: { height: "44px", width: "160px" } }),
      h("div.skel", { style: { width: "100%", aspectRatio: "4 / 3", borderRadius: "12px" } }),
      h("div.skel", { style: { height: "72px", width: "100%" } }),
    )
  );

  async function ensureFoodDetails(foodId) {
    if (!foodId) return null;
    if (foodCache.has(foodId)) return foodCache.get(foodId);
    try {
      const f = await get(`/foods/${encodeURIComponent(foodId)}`);
      foodCache.set(foodId, f);
      return f;
    } catch {
      return null;
    }
  }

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
    if (learned.change_id) {
      actions.push({ label: "Just this time", fn: () => undoChange(learned.change_id) });
    }
    if (changeId) {
      actions.push({ label: "Undo", fn: () => undoChange(changeId) });
    }
    toast(msg, { actions });
  }

  function openPhotoLightbox() {
    const full = photoUrl(meal.photo, "full");
    if (!full) return;
    dialog({
      title: meal.title || "Meal photo",
      wide: true,
      body: h("img.lightbox-img", { src: full, alt: meal.title || "Meal photo" }),
    });
  }

  function openWhenEditor() {
    const slotSel = h("select.select", SLOTS.map(([val, lbl]) =>
      h("option", { value: val, selected: val === meal.slot }, lbl)
    ));
    const dtInput = h("input.input.tnum", {
      type: "datetime-local",
      value: toLocalDateTimeInput(meal.eaten_at, tz),
    });
    dialog({
      title: "Change slot or time",
      body: h("div.stack",
        h("label.field", h("span", "Slot"), slotSel),
        h("label.field", h("span", "Time"), dtInput),
      ),
      actions: [
        { label: "Cancel" },
        {
          label: "Save",
          cls: "primary",
          fn: async () => {
            const res = await patch(`/meals/${meal.id}`, {
              slot: slotSel.value,
              eaten_at: dtInput.value || undefined,
            });
            meal = res.data;
            notifyChange("Meal time updated.", res.changeId);
            emit("meal", { meal });
            draw();
          },
        },
      ],
    });
  }

  function openMealMenu(anchor) {
    const anyChecked = (meal.items || []).some((it) => it.checked);
    const canAnalyse = Boolean(meal.photo || meal.words || meal.barcode);
    menu(anchor, [
      {
        label: "Analyse again",
        icon: "refresh",
        disabled: !state.online || !canAnalyse,
        fn: async () => {
          if (anyChecked) {
            const ok = await confirmBox("Analyse again?", "This replaces your changes.", "Analyse again", "primary");
            if (!ok) return;
          }
          try {
            const res = await post(`/meals/${meal.id}/analyse`, {});
            meal = res.data;
            notifyChange("Analysing again…", res.changeId);
            draw();
          } catch (err) { fail(err); }
        },
      },
      {
        label: "Log this again",
        icon: "copy",
        disabled: !state.online || !(meal.items || []).length,
        fn: async () => {
          try {
            const res = await post("/meals", { copy_of: meal.id, client_id: uuid() });
            notifyChange("Logged again for today.", res.changeId);
            emit("meal", { meal: res.data });
            go(`#/meal/${res.data.id}`);
          } catch (err) { fail(err); }
        },
      },
      {
        label: "Save as favourite",
        icon: "star",
        disabled: !state.online || !(meal.items || []).length,
        fn: () => {
          const inp = h("input.input", { type: "text", value: meal.title || "", required: true });
          dialog({
            title: "Save as favourite",
            body: h("label.field", h("span", "Name"), inp),
            actions: [
              { label: "Cancel" },
              {
                label: "Save",
                cls: "primary",
                fn: async () => {
                  const name = inp.value.trim();
                  if (!name) throw new Error("Enter a name.");
                  const res = await post("/favourites", { meal_id: meal.id, name });
                  notifyChange(`Saved "${name}" to favourites.`, res.changeId);
                  emit("foods");
                },
              },
            ],
          });
        },
      },
      "-",
      {
        label: "Delete",
        icon: "trash",
        danger: true,
        disabled: !state.online,
        fn: async () => {
          try {
            const res = await del(`/meals/${meal.id}`);
            notifyChange("Moved to trash. It stays in the trash for 30 days.", res.changeId);
            emit("meal");
            go(meal.day ? `#/today/${meal.day}` : "#/today");
          } catch (err) { fail(err); }
        },
      },
    ]);
  }

  function openSwapModal(item) {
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
                  meal = r.data.meal;
                  notifyChange(`Swapped to ${created.name}.`, r.changeId);
                  draw();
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
                  meal = r.data.meal;
                  dlg.close();
                  notifyChange(`Swapped to ${f.name}.`, r.changeId);
                  emit("meal", { meal });
                  draw();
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
    const dlg = dialog({
      title: `Swap ${item.name}`,
      body: h("div.stack", qInp, results),
    });
    search();
  }

  function renderFoodItem(item) {
    const isOpen = openItemId === item.id;
    const isUnmatched = item.food === null;

    if (isUnmatched) {
      return h("div.food-item", { "data-item-id": String(item.id) },
        h("div.list-row", { style: { flexWrap: "wrap" } },
          h("div.grow",
            h("div.food-item-name", `${item.name} · ${num(item.grams)} g · nutrients unknown`),
            h("div.food-item-sub", "Not in food tables yet"),
          ),
          h("div.row", { style: { gap: "8px" } },
            btn("Find it", () => openSwapModal(item), "primary sm"),
            btn("Make it a food", () => openNewFoodModal({
              initialName: item.name,
              onCreated: async (created) => {
                const r = await patch(`/meals/${meal.id}/items/${item.id}`, { food: created.id });
                meal = r.data.meal;
                notifyChange(`Matched ${created.name}.`, r.changeId);
                draw();
              },
            }), "ghost sm"),
            ibtn("trash", `Delete ${item.name}`, async () => {
              try {
                const r = await del(`/meals/${meal.id}/items/${item.id}`);
                meal = r.data;
                notifyChange(`Removed ${item.name}.`, r.changeId);
                draw();
              } catch (err) { fail(err); }
            }),
          ),
        ),
      );
    }

    const headSub = h("div.food-item-sub.tnum", itemSubtitle(item));
    const kcalLine = item.nutrients?.kcal != null ? `${Math.round(item.nutrients.kcal)} kcal` : "kcal unknown";
    const protLine = item.nutrients?.protein_g != null ? `${num(item.nutrients.protein_g)} g protein` : "protein unknown";
    const rightEl = h("div.food-item-right.tnum",
      h("strong", kcalLine),
      h("span", protLine),
    );

    const headBtn = h("button.food-item-head", {
      type: "button",
      "aria-expanded": String(isOpen),
      onclick: () => {
        openItemId = isOpen ? null : item.id;
        draw();
      },
    },
      confidenceDot(item.confidence),
      h("div.food-item-main",
        h("div.food-item-name", item.name),
        headSub,
      ),
      rightEl,
    );

    if (!isOpen) {
      return h("div.food-item", { "data-item-id": String(item.id) }, headBtn);
    }

    // ---- Expanded in-place editor (2-tap correction!)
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
        meal = res.data.meal;
        emit("meal", { meal });
        showLearnedToast(res.data.learned, res.changeId);
        draw({ preserveFocus: true });
      } catch (err) {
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
            meal = res.data.meal;
            notifyChange(`Changed unit to ${o.unit}.`, res.changeId);
            emit("meal", { meal });
            draw();
          } catch (err) { fail(err); }
        },
      })));
    };

    let qtyControl;
    if (item.unit && item.unit !== "g") {
      const decBtn = h("button", {
        type: "button",
        "aria-label": `Decrease ${item.name}`,
        disabled: !state.online,
        onclick: () => {
          const prev = { ...item, count: localCount, grams: localGrams };
          const next = Math.round((Number(localCount || 1) - step) * 100) / 100;
          if (next <= 0) {
            toast("Delete the food instead.");
            return;
          }
          localCount = next;
          countDisplay.textContent = num(localCount);
          if (item.unit_grams) {
            localGrams = Math.round(localCount * item.unit_grams * 10) / 10;
            gramsInput.value = num(localGrams);
            headSub.textContent = `${num(localCount)} ${item.unit} · ${num(localGrams)} g`;
          }
          savePatch({ count: localCount }, prev);
        },
      }, "−");

      const incBtn = h("button", {
        type: "button",
        "aria-label": `Increase ${item.name}`,
        disabled: !state.online,
        onclick: () => {
          const prev = { ...item, count: localCount, grams: localGrams };
          const next = Math.min(100, Math.round((Number(localCount || 0) + step) * 100) / 100);
          localCount = next;
          countDisplay.textContent = num(localCount);
          if (item.unit_grams) {
            localGrams = Math.round(localCount * item.unit_grams * 10) / 10;
            gramsInput.value = num(localGrams);
            headSub.textContent = `${num(localCount)} ${item.unit} · ${num(localGrams)} g`;
          }
          savePatch({ count: localCount }, prev);
        },
      }, "+");

      const unitBtn = btn(item.unit, () => openUnitPicker(unitBtn), "ghost sm", "down");
      unitBtn.disabled = !state.online;
      qtyControl = h("div.stepper-row",
        h("div.stepper", decBtn, countDisplay, incBtn),
        unitBtn,
      );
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
        h("div.grams-inline",
          h("span.field-label", "Weight"),
          gramsInput,
          h("span.quiet", "g"),
        ),
        eachHint,
      ),
      h("div.row-wrap",
        btn("Swap", () => openSwapModal(item), "ghost sm", "swap"),
        btn("All nutrients", () => openNutrientsSheet({
          title: `${item.name} (${num(item.grams)} g)`,
          nutrients: item.nutrients,
          unknownList: item.unknown,
        }), "ghost sm"),
        btn("Delete", async () => {
          try {
            const res = await del(`/meals/${meal.id}/items/${item.id}`);
            meal = res.data;
            openItemId = null;
            notifyChange(`Removed ${item.name}.`, res.changeId);
            emit("meal", { meal });
            draw();
          } catch (err) { fail(err); }
        }, "danger-outline sm", "trash"),
      ),
    );

    if (!state.online) {
      editor.querySelectorAll("button, input").forEach((el) => { el.disabled = true; });
    }

    return h("div.food-item.open", { "data-item-id": String(item.id) }, headBtn, editor);
  }

  function renderAddFoodBox() {
    const inp = h("input.input", {
      type: "search",
      placeholder: "Add a food…",
      "aria-label": "Add a food",
      disabled: !state.online,
    });
    addSearchInput = inp;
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
                  meal = r.data;
                  inp.value = "";
                  resBox.replaceChildren();
                  notifyChange(`Added ${created.name}.`, r.changeId);
                  emit("meal", { meal });
                  draw();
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
            const amtLabel = u.count && u.unit ? `${num(u.count)} ${u.unit} (${num(u.grams)} g)` : `${num(u.grams)} g`;
            return h("button.search-row", {
              type: "button",
              onclick: async () => {
                try {
                  const payload = u.count && u.unit
                    ? { food: f.id, count: u.count, unit: u.unit }
                    : { food: f.id, grams: u.grams };
                  const r = await post(`/meals/${meal.id}/items`, payload);
                  meal = r.data;
                  inp.value = "";
                  resBox.replaceChildren();
                  notifyChange(`Added ${f.name}.`, r.changeId);
                  emit("meal", { meal });
                  draw();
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
    return h("section.stack-sm",
      h("label.field", h("span", "Add a food"), inp),
      resBox,
    );
  }

  async function confirmMeal() {
    if (!meal || meal.status !== "estimate" || !meal.items?.length) return;
    try {
      const res = await patch(`/meals/${meal.id}`, { confirmed: true });
      meal = res.data;
      notifyChange("Confirmed.", res.changeId);
      emit("meal", { meal });
      draw();
    } catch (err) { fail(err); }
  }

  function draw({ preserveFocus = false } = {}) {
    if (!alive || !meal) return;
    clearTimeout(tickTimer);

    // Keep any actively typed grams value if a live stream event arrives while editing.
    let activeGramsAttr = null;
    let activeGramsVal = null;
    const focused = document.activeElement;
    if (preserveFocus && focused instanceof HTMLInputElement && focused.dataset.itemGrams) {
      activeGramsAttr = focused.dataset.itemGrams;
      activeGramsVal = focused.value;
    }

    const st = mealStatusInfo(meal);
    const cardSrc = photoUrl(meal.photo, "card");
    const backHref = meal.day ? `#/today/${meal.day}` : "#/today";
    const backLabel = meal.day ? dayLabel(meal.day, tz) : "Today";
    const moreBtn = ibtn("more", "Meal options", () => openMealMenu(moreBtn));

    const unknownExtras = Object.entries(meal.unknown || {})
      .filter(([, cnt]) => cnt > 0)
      .map(([k, cnt]) => {
        const meta = NUTRIENT_MAP[k];
        if (!meta) return null;
        const val = meal.totals?.[k];
        const valText = val != null ? formatNutrient(k, val, cnt) : `${meta.label.toLowerCase()} unknown`;
        return `${valText} ${val != null ? meta.label.toLowerCase() + " " : ""}(${cnt} ${cnt === 1 ? "food" : "foods"} unknown)`;
      })
      .filter(Boolean);

    let analysingBanner = null;
    if (meal.status === "analysing") {
      const msgEl = h("strong", analysingMessage(meal, tz));
      tickTimer = setInterval(() => { msgEl.textContent = analysingMessage(meal, tz); }, 5000);
      analysingBanner = h("section.panel.between", { style: { flexWrap: "wrap" } },
        msgEl,
        btn("Type it instead", () => addSearchInput?.focus(), "ghost sm"),
      );
    }

    let failedBanner = null;
    if (meal.status === "failed") {
      failedBanner = h("section.panel.stack-sm",
        h("strong.bad-text", failedReasonCopy(meal.analysis?.reason)),
        h("div.row-wrap", failedActionsForMeal(meal, {
          onType: () => addSearchInput?.focus(),
          onAfter: (updated) => { meal = updated; draw(); },
          onDeleted: () => go(backHref),
        })),
      );
    }

    const macroBoxes = ["kcal", "protein_g", "carbs_g", "fat_g"].map((key) => {
      const meta = NUTRIENT_MAP[key];
      const val = meal.totals?.[key];
      const unk = meal.unknown?.[key] || 0;
      return h("div.macro-box",
        h("span.lbl", meta.label),
        h("span.val.tnum", formatNutrient(key, val, unk)),
      );
    });

    const looksRightBtn = meal.status === "estimate" && meal.items?.length
      ? btn("Looks right", confirmMeal, "primary wide", "check")
      : null;
    if (looksRightBtn) looksRightBtn.disabled = !state.online;

    clear(main).append(
      h("div.meal-detail-wrap.stack",
        !state.online ? h("div.offline-bar", icon("wifiOff"), "Can't reach the server. Trying again…") : null,
        h("div.between",
          btn(backLabel, () => go(backHref), "subtle", "left"),
          moreBtn,
        ),
        cardSrc
          ? h("button.meal-hero-photo-btn", {
              type: "button",
              onclick: openPhotoLightbox,
              "aria-label": "View full-size photo",
            }, h("img.meal-hero-photo", { src: cardSrc, alt: meal.title || "Meal photo" }))
          : null,
        h("div.between", { style: { flexWrap: "wrap" } },
          h("button.btn.subtle", {
            type: "button",
            style: { paddingLeft: "6px", fontSize: "19px", fontWeight: "600", color: "var(--text)" },
            disabled: !state.online,
            onclick: openWhenEditor,
          }, mealWhenLabel(meal, tz)),
          h("span.status-tag." + st.cls,
            meal.status === "confirmed" ? icon("check") : null,
            st.label,
          ),
        ),
        meal.words ? h("p.hint", `You said: ${meal.words}`) : null,
        analysingBanner,
        failedBanner,
        meal.items?.length
          ? h("section.stack-sm",
              h("div.macro-strip", macroBoxes),
              h("div.between", { style: { flexWrap: "wrap" } },
                unknownExtras.length ? h("span.hint", unknownExtras.slice(0, 2).join(" · ")) : h("span"),
                btn("All nutrients", () => openNutrientsSheet({
                  title: `${meal.title} · All nutrients`,
                  nutrients: meal.totals,
                  unknownMap: meal.unknown,
                }), "subtle sm"),
              ),
            )
          : null,
        meal.items?.length
          ? h("section.stack-sm",
              h("h2.sec-title", "Foods"),
              meal.items.map(renderFoodItem),
            )
          : null,
        meal.note ? h("p.hint", `"${meal.analysis?.by || "Analyser"}: ${meal.note}"`) : null,
        renderAddFoodBox(),
        looksRightBtn,
      )
    );

    if (activeGramsAttr) {
      const restored = main.querySelector(`input[data-item-grams="${activeGramsAttr}"]`);
      if (restored instanceof HTMLInputElement) {
        restored.value = activeGramsVal;
        restored.focus();
      }
    }
  }

  async function load(fromEvent = false) {
    try {
      meal = await get(`/meals/${encodeURIComponent(mealId)}`);
      if (!alive) return;
      draw({ preserveFocus: fromEvent });
      if (opts.focusAdd && !fromEvent) {
        setTimeout(() => addSearchInput?.focus(), 40);
      }
    } catch (err) {
      if (!alive || err.status === 401) return;
      if (meal) { draw({ preserveFocus: true }); return; }
      clear(main).append(
        h("div.empty-box",
          h("strong", "Couldn't load this meal."),
          h("p", err.message),
          btn("Back to Today", () => go("#/today"), "primary"),
        )
      );
    }
  }

  await load(false);

  const unsub = onState((kind, detail) => {
    if (!alive) return;
    if (kind === "meal" && (!detail?.id || String(detail.id) === String(mealId))) load(true);
    else if (kind === "refresh" || kind === "online") load(true);
    else if (kind === "offline") draw({ preserveFocus: true });
  });

  const onKey = (e) => {
    if (document.querySelector("dialog[open]")) return;
    if (e.key === "Escape" && openItemId != null) {
      e.preventDefault();
      openItemId = null;
      draw();
      return;
    }
    // PRODUCT.md: Enter in an open meal = "Looks right" (when not inside a form control or button)
    if (e.key === "Enter" && !e.target.closest?.("input,textarea,select,button,a,[contenteditable]")) {
      if (meal?.status === "estimate" && meal.items?.length) {
        e.preventDefault();
        confirmMeal();
      }
    }
  };
  addEventListener("keydown", onKey);

  return () => {
    alive = false;
    clearTimeout(tickTimer);
    unsub();
    removeEventListener("keydown", onKey);
  };
}
