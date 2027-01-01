// Meal detail screen: photo lightbox, slot/time editor, foods list, Looks right, and meal actions menu.

import { get, post, patch, del, photoUrl } from "./api.js";
import { h, btn, ibtn, icon, dialog, confirmBox, menu, clear, fail, uuid } from "./ui.js";
import {
  NUTRIENT_MAP, SLOTS, formatNutrient, mealWhenLabel, mealStatusInfo,
  analysingMessage, failedReasonCopy, toLocalDateTimeInput, dayLabel,
} from "./fmt.js";
import { state, notifyChange, emit, onState, may } from "./state.js";
import { openNutrientsSheet } from "./food_form.js";
import { failedActionsForMeal } from "./today_cards.js";
import { renderFoodItemRow, renderAddFoodBox } from "./meal_items.js";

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
    } catch { return null; }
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

  function handleMealChange(nextMeal, { preserveFocus = false, closeItem = false } = {}) {
    meal = nextMeal;
    if (closeItem) openItemId = null;
    draw({ preserveFocus });
  }

  function draw({ preserveFocus = false } = {}) {
    if (!alive || !meal) return;
    clearTimeout(tickTimer);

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
    const moreBtn = may("log") ? ibtn("more", "Meal options", () => openMealMenu(moreBtn)) : h("span");

    const unknownExtras = Object.entries(meal.unknown || {})
      .filter(([, cnt]) => cnt > 0)
      .map(([k, cnt]) => {
        const meta = NUTRIENT_MAP[k];
        if (!meta) return null;
        const val = meal.totals?.[k];
        const foodWord = cnt === 1 ? "food" : "foods";
        if (val != null) return `${formatNutrient(k, val, cnt)} ${meta.inlineLabel} (${cnt} ${foodWord} unknown)`;
        return `${meta.inlineLabel} unknown (${cnt} ${foodWord} unknown)`;
      })
      .filter(Boolean);

    let analysingBanner = null;
    if (meal.status === "analysing") {
      const msgEl = h("strong", analysingMessage(meal, tz));
      tickTimer = setInterval(() => { msgEl.textContent = analysingMessage(meal, tz); }, 5000);
      analysingBanner = h("section.panel.between", { style: { flexWrap: "wrap" } },
        msgEl,
        may("log") ? btn("Type it instead", () => addSearchInput?.focus(), "ghost sm") : null,
      );
    }

    let failedBanner = null;
    if (meal.status === "failed") {
      failedBanner = h("section.panel.stack-sm",
        h("strong.bad-text", failedReasonCopy(meal.analysis?.reason)),
        h("div.row-wrap", failedActionsForMeal(meal, {
          onType: () => addSearchInput?.focus(),
          onAfter: (updated) => handleMealChange(updated),
          onDeleted: () => go(backHref),
        })),
      );
    }

    const macroBoxes = ["kcal", "protein_g", "carbs_g", "fat_g"].map((key) => {
      const meta = NUTRIENT_MAP[key];
      return h("div.macro-box",
        h("span.lbl", meta.label),
        h("span.val.tnum", formatNutrient(key, meal.totals?.[key], meal.unknown?.[key] || 0)),
      );
    });

    const addBox = may("log") ? renderAddFoodBox(meal, handleMealChange) : { el: null, input: null };
    addSearchInput = addBox.input;

    const looksRightBtn = may("log") && meal.status === "estimate" && meal.items?.length
      ? btn("Looks right", confirmMeal, "primary wide", "check")
      : null;
    if (looksRightBtn) looksRightBtn.disabled = !state.online;

    clear(main).append(
      h("div.meal-detail-wrap.stack",
        !state.online ? h("div.offline-bar", icon("wifiOff"), "Can't reach the server. Trying again…") : null,
        h("div.between", btn(backLabel, () => go(backHref), "subtle", "left"), moreBtn),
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
            disabled: !state.online || !may("log"),
            onclick: openWhenEditor,
          }, mealWhenLabel(meal, tz)),
          h("span.status-tag." + st.cls, meal.status === "confirmed" ? icon("check") : null, st.label),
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
              meal.items.map((item) => renderFoodItemRow(meal, item, {
                isOpen: openItemId === item.id,
                onToggle: () => { openItemId = openItemId === item.id ? null : item.id; draw(); },
                onMealChange: handleMealChange,
                ensureFoodDetails,
              })),
            )
          : null,
        meal.note ? h("p.hint", `"${meal.analysis?.by || "Analyser"}: ${meal.note}"`) : null,
        addBox.el,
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
      if (opts.focusAdd && !fromEvent) setTimeout(() => addSearchInput?.focus(), 40);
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
