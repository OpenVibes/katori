// Meal cards, failed-analysis action buttons, fill-the-gap rows, and water strip for Today.

import { post, del, photoUrl } from "./api.js";
import { h, btn, ibtn, icon, dialog, menu, fail, uuid } from "./ui.js";
import {
  SLOT_LABEL, clockTime, num, wholeNum, pluralizeUnit, pluralizeFoodName,
  mealFoodsSummary, mealNutrientsSummary, mealStatusInfo, analysingMessage, failedReasonCopy,
} from "./fmt.js";
import { state, notifyChange, may } from "./state.js";
import { openNewFoodModal } from "./food_form.js";

export function failedActionsForMeal(meal, { onType, onAfter, onDeleted }) {
  if (!may("log")) return [];
  const reason = meal.analysis?.reason;
  const works = state.settings.works_now || {};
  const mode = state.settings.analysis || "agent_then_local";
  const localOnly = mode === "local";
  const canAgent = !localOnly && (works.agent_hook || works.alerts);
  const canLocal = Boolean(works.local);

  const retry = (path) => async () => {
    try {
      const body = path ? { path } : {};
      const res = await post(`/meals/${meal.id}/analyse`, body);
      notifyChange("Analysing again…", res.changeId);
      onAfter?.(res.data);
    } catch (err) { fail(err); }
  };

  const remove = async () => {
    try {
      const res = await del(`/meals/${meal.id}`);
      notifyChange("Moved to trash. It stays in the trash for 30 days.", res.changeId);
      onDeleted?.();
    } catch (err) { fail(err); }
  };

  const btns = [];
  if (reason === "not_food" || reason === "unreadable") {
    btns.push(btn("Type it", onType, "primary sm"));
    btns.push(btn("Try again", retry(), "ghost sm"));
    btns.push(btn("Delete", remove, "danger-outline sm"));
  } else if (reason === "no_answer") {
    if (canLocal) btns.push(btn("Use the model on my server", retry("local"), "primary sm"));
    if (!localOnly) btns.push(btn("Ask again", retry("agent"), canLocal ? "ghost sm" : "primary sm"));
    btns.push(btn("Type it", onType, "ghost sm"));
  } else if (reason === "local_unavailable" || reason === "local_failed") {
    btns.push(btn("Try again", retry("local"), "primary sm"));
    if (canAgent) btns.push(btn("Ask an agent", retry("agent"), "ghost sm"));
    btns.push(btn("Type it", onType, "ghost sm"));
  } else if (reason === "barcode_unknown") {
    btns.push(btn("Add it from the label", () => {
      openNewFoodModal({
        alias: meal.barcode || "",
        onCreated: async () => { await retry()(); },
      });
    }, "primary sm"));
    btns.push(btn("Type it", onType, "ghost sm"));
    btns.push(btn("Delete", remove, "danger-outline sm"));
  } else if (reason === "barcode_unreachable") {
    btns.push(btn("Try again", retry(), "primary sm"));
    btns.push(btn("Delete", remove, "danger-outline sm"));
  } else {
    btns.push(btn("Type it", onType, "primary sm"));
    btns.push(btn("Try again", retry(), "ghost sm"));
  }

  for (const b of btns) b.disabled = !state.online;
  return btns;
}

export function renderMealCard(meal, go, reload, analysingNodes) {
  const tz = state.settings.tz || "UTC";
  const st = mealStatusInfo(meal);
  const src = photoUrl(meal.photo, "card");
  const when = `${SLOT_LABEL[meal.slot] || meal.slot} · ${clockTime(meal.eaten_at, tz)}`;

  const statusBadge = h("span.status-tag." + st.cls,
    meal.status === "confirmed" ? icon("check") : null,
    st.label,
  );

  let middle;
  if (meal.status === "analysing") {
    const line = h("div.meal-nums", analysingMessage(meal, tz));
    analysingNodes.push({ meal, el: line });
    middle = [
      meal.words ? h("div.meal-foods", meal.words) : null,
      line,
    ];
  } else if (meal.status === "failed") {
    middle = [
      meal.items?.length ? h("div.meal-foods", mealFoodsSummary(meal)) : (meal.words ? h("div.meal-foods", meal.words) : null),
      meal.items?.length ? h("div.meal-nums.tnum", mealNutrientsSummary(meal, { whole: true })) : null,
    ];
  } else {
    middle = [
      h("div.meal-foods", mealFoodsSummary(meal)),
      h("div.meal-nums.tnum", mealNutrientsSummary(meal, { whole: true })),
    ];
  }

  return h("article.meal-card" + (src ? "" : ".no-photo"), {
    "data-meal-id": String(meal.id),
    "data-status": meal.status,
  },
    h("button.meal-card-open", {
      type: "button",
      onclick: () => go(`#/meal/${meal.id}`),
    },
      src ? h("div.meal-photo-wrap", h("img.meal-photo", { src, alt: meal.title || "Meal photo", loading: "lazy" })) : null,
      h("div.meal-body",
        h("div.meal-meta-row", h("span.tnum", when), statusBadge),
        middle,
      ),
    ),
    meal.status === "failed"
      ? [
          h("div.meal-fail-msg", failedReasonCopy(meal.analysis?.reason)),
          h("div.meal-fail-actions", failedActionsForMeal(meal, {
            onType: () => go(`#/meal/${meal.id}?add=1`),
            onAfter: () => reload(),
            onDeleted: () => reload(),
          })),
        ]
      : null,
  );
}

export function renderGapAndSuggestions(day, reload) {
  const hasGap = Boolean(day.gap && day.gap.options?.length);
  const hasSug = Boolean(day.suggestions?.length);
  if (!hasGap && !hasSug) return null;

  const openGapAdd = (opt) => {
    const gramsInp = h("input.input.tnum", {
      type: "number",
      step: "any",
      min: "1",
      max: "5000",
      value: String(num(opt.grams)),
    });
    const body = h("div.stack-sm",
      h("p.dlg-copy", `${opt.name} · ${wholeNum(opt.protein_g)} g protein · ${Math.round(opt.kcal)} kcal`),
      h("label.field", h("span", "Amount (g)"), gramsInp),
    );
    dialog({
      title: "Add to today?",
      body,
      actions: [
        { label: "Cancel" },
        {
          label: "Add",
          cls: "primary",
          fn: async () => {
            const g = Number(gramsInp.value);
            if (!g || g < 1) throw new Error("Enter grams.");
            const sameAmount = Math.abs(g - opt.grams) < 0.01;
            const item = sameAmount && opt.count != null && opt.unit
              ? { food: opt.food, count: opt.count, unit: opt.unit, grams: g }
              : { food: opt.food, grams: g };
            const res = await post("/meals", { items: [item], client_id: uuid() });
            notifyChange(`Added ${opt.name}.`, res.changeId);
            reload();
          },
        },
      ],
    });
  };

  // Avoid repeating "53 g protein left" that already sits in the hero; show only the caveat when at_most.
  const gapSub = day.gap?.at_most
    ? h("p.hint", { style: { marginTop: "2px" } }, `At most ${wholeNum(day.gap.left)} g left`)
    : null;

  const gapSection = hasGap
    ? h("div",
        h("h2.sec-title", "To reach your protein"),
        gapSub,
        h("div.gap-list", day.gap.options.map((opt) => {
          let amt;
          if (opt.count != null && opt.unit && opt.unit !== "g") {
            if (opt.unit === "piece") {
              amt = `${num(opt.count)} ${pluralizeFoodName(opt.name, opt.count)}, ${wholeNum(opt.grams)} g`;
            } else {
              amt = `${opt.name}, ${num(opt.count)} ${pluralizeUnit(opt.unit, opt.count)} (${wholeNum(opt.grams)} g)`;
            }
          } else {
            amt = `${opt.name}, ${wholeNum(opt.grams)} g`;
          }
          return h("button.gap-row", {
            type: "button",
            disabled: !state.online || !may("log"),
            onclick: () => openGapAdd(opt),
          },
            h("span.gap-row-name", amt),
            h("span.gap-row-meta.tnum", `${wholeNum(opt.protein_g)} g protein · ${Math.round(opt.kcal)} kcal`),
          );
        })),
      )
    : null;

  const sugSection = hasSug
    ? h("div.sug-block" + (hasGap ? "" : ".solo"), day.suggestions.map((sug) =>
        h("div.sug-card",
          h("div.between",
            h("p.sug-text", `${sug.by}: ${sug.text}`),
            may("log") ? btn("Dismiss", async () => {
              try {
                const res = await del(`/suggestions/${sug.id}`);
                notifyChange("Suggestion dismissed.", res.changeId);
                reload();
              } catch (err) { fail(err); }
            }, "subtle sm") : null,
          ),
          sug.foods?.length
            ? h("div.chips", sug.foods.map((f) =>
                h("button.chip", {
                  type: "button",
                  disabled: !state.online || !may("log"),
                  onclick: () => openGapAdd({
                    food: f.food,
                    name: f.name,
                    grams: f.grams,
                    protein_g: f.protein_g ?? 0,
                    kcal: f.kcal ?? 0,
                  }),
                }, `${f.name} · ${wholeNum(f.grams)} g`)
              ))
            : null,
        )
      ))
    : null;

  return h("section.panel", gapSection, sugSection);
}

export function renderWaterBar(day, reload) {
  const drunk = day.water?.drunk_ml ?? 0;

  const logWater = async (ml) => {
    try {
      const res = await post("/water", { ml, client_id: uuid() });
      notifyChange(`Added ${ml} ml water.`, res.changeId);
      reload();
    } catch (err) { fail(err); }
  };

  const openOtherWater = () => {
    const inp = h("input.input.tnum", { type: "number", min: "10", max: "3000", step: "10", value: "300" });
    dialog({
      title: "Add water",
      body: h("label.field", h("span", "Amount (ml)"), inp),
      actions: [
        { label: "Cancel" },
        {
          label: "Add",
          cls: "primary",
          fn: async () => {
            const v = Math.round(Number(inp.value));
            if (v < 10 || v > 3000) throw new Error("Enter between 10 and 3000 ml.");
            await logWater(v);
          },
        },
      ],
    });
  };

  const openWaterMenu = (anchor) => {
    menu(anchor, [
      { label: "Small 150 ml", fn: () => logWater(150) },
      { label: "Bottle 500 ml", fn: () => logWater(500) },
      { label: "Other…", fn: () => openOtherWater() },
    ]);
  };

  let holdTimer = null;
  let held = false;
  const plusGlass = h("button.btn", {
    type: "button",
    disabled: !state.online,
    onclick: () => { if (held) { held = false; return; } logWater(250); },
    oncontextmenu: (e) => { e.preventDefault(); openWaterMenu(plusGlass); },
    onpointerdown: (e) => {
      if (e.pointerType !== "touch") return;
      held = false;
      holdTimer = setTimeout(() => { held = true; openWaterMenu(plusGlass); }, 450);
    },
    onpointerup: () => clearTimeout(holdTimer),
    onpointercancel: () => clearTimeout(holdTimer),
  }, icon("water"), "+ Glass");

  const moreWater = ibtn("down", "Other water amounts", () => openWaterMenu(moreWater));
  moreWater.disabled = !state.online;

  return h("section.panel.water-bar",
    h("div.stack-sm", { style: { gap: "2px" } },
      h("span.water-val.tnum", `${Math.round(drunk)} ml drunk`),
      day.totals?.water_g != null
        ? h("span.hint.tnum", `${Math.round(day.totals.water_g)} ml total with food`)
        : null,
    ),
    may("log") ? h("div.row", { style: { gap: "6px" } }, plusGlass, moreWater) : null,
  );
}
