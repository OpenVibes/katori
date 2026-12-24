// Today screen: day navigation, big protein/calories left, 4 bowl rings, fill-the-gap, meal cards, water.

import { get, post, del, photoUrl } from "./api.js";
import { h, btn, ibtn, icon, dialog, menu, clear, fail, uuid } from "./ui.js";
import {
  NUTRIENT_MAP, SLOT_LABEL, todayIso, shiftDate, dayLabel, clockTime,
  num, kcalText, proteinText, amountWithUnit, formatNutrient,
  mealFoodsSummary, mealNutrientsSummary, mealStatusInfo, analysingMessage,
  failedReasonCopy, ringSvg,
} from "./fmt.js";
import { state, targetMap, hasTargets, notifyChange, emit, onState } from "./state.js";
import { openAddMeal } from "./add_meal.js";
import { openNutrientsSheet, openNewFoodModal } from "./food_form.js";

function renderSkeleton(root, dateIso) {
  const tz = state.settings.tz || "UTC";
  clear(root).append(
    h("div.stack",
      h("div.day-bar",
        h("div.day-nav",
          ibtn("left", "Previous day", () => {}, ""),
          h("span.day-title-btn", dayLabel(dateIso, tz)),
          ibtn("right", "Next day", () => {}, ""),
        ),
      ),
      h("div.hero-panel",
        h("div.skel", { style: { height: "46px", width: "62%", marginBottom: "18px" } }),
        h("div.rings-grid",
          [0, 1, 2, 3].map(() => h("div.ring-btn",
            h("div.skel-ring"),
            h("div.skel", { style: { height: "14px", width: "64px" } }),
          ))
        ),
      ),
      h("div.meals-grid",
        [0, 1].map(() => h("div.meal-card",
          h("div.meal-photo-wrap", h("div.skel", { style: { width: "100%", aspectRatio: "4 / 3", borderRadius: "12px" } })),
          h("div.meal-body",
            h("div.skel", { style: { height: "14px", width: "40%" } }),
            h("div.skel", { style: { height: "18px", width: "78%" } }),
            h("div.skel", { style: { height: "14px", width: "55%" } }),
          ),
        ))
      ),
    )
  );
}

function renderHero(day, go) {
  const tMap = targetMap(day.targets?.length ? day.targets : state.targets);
  const showTargets = hasTargets(day.targets) && (tMap.protein_g || tMap.kcal);

  if (!showTargets) {
    return h("section.panel.between", { style: { flexWrap: "wrap" } },
      h("div.stack-sm",
        h("strong", "Tell Katori your weight and height to see what's left."),
        day.meals.length
          ? h("span.hint.tnum", `Eaten: ${kcalText(day.totals?.kcal, day.unknown?.kcal)} · ${proteinText(day.totals?.protein_g, day.unknown?.protein_g)}`)
          : null,
      ),
      btn("Set targets", () => go("#/profile"), "primary"),
    );
  }

  const pt = tMap.protein_g;
  const kt = tMap.kcal;
  const pTot = day.totals?.protein_g;
  const kTot = day.totals?.kcal;
  const pUnk = day.unknown?.protein_g || 0;
  const kUnk = day.unknown?.kcal || 0;
  const pLeft = day.left?.protein_g;
  const kLeft = day.left?.kcal;

  let primaryText = "";
  let metaText = "";
  if (pt) {
    if (pLeft === null) {
      if (pTot != null && pTot >= pt.value) {
        primaryText = `Protein reached · at least ${num(pTot)} of ${num(pt.value)} g`;
      } else if (pTot === null) {
        primaryText = "Protein unknown";
        metaText = `of ${num(pt.value)} g · ${pUnk} ${pUnk === 1 ? "food" : "foods"} unknown`;
      } else {
        primaryText = `At least ${num(pTot)} g protein eaten`;
        metaText = `of ${num(pt.value)} g · ${pUnk} ${pUnk === 1 ? "food" : "foods"} unknown`;
      }
    } else if (pLeft <= 0) {
      primaryText = `Protein reached · ${num(pTot)} of ${num(pt.value)} g`;
      if (pLeft < 0) metaText = `${num(Math.abs(pLeft))} g over`;
    } else {
      primaryText = `${num(pLeft)} g protein left`;
    }
  } else if (kt) {
    primaryText = kLeft != null && kLeft > 0 ? `${Math.round(kLeft)} kcal left` : `${kcalText(kTot, kUnk)} eaten`;
  }

  let secondaryText = "";
  if (kt && pt) {
    if (kLeft === null) {
      secondaryText = kTot != null ? `At least ${Math.round(kTot)} kcal eaten` : "Calories unknown";
    } else if (kLeft < 0) {
      secondaryText = `${Math.round(Math.abs(kLeft))} kcal over`;
    } else {
      secondaryText = `${Math.round(kLeft)} kcal left`;
    }
  }

  const openAll = () => openNutrientsSheet({
    title: `${dayLabel(day.day, state.settings.tz)} · All nutrients`,
    nutrients: day.totals,
    unknownMap: day.unknown,
    targets: day.targets,
    meals: day.meals,
    tz: state.settings.tz,
  });

  const ringKeys = ["kcal", "protein_g", "carbs_g", "fat_g"];
  const rings = ringKeys.map((key) => {
    const meta = NUTRIENT_MAP[key];
    const target = tMap[key];
    const val = day.totals?.[key];
    const unk = day.unknown?.[key] || 0;
    const isOver = target && val != null && val > target.value;
    const valStr = val === null ? "unknown" : (meta.whole ? String(Math.round(val)) : num(val));
    const tStr = target ? (meta.whole ? String(Math.round(target.value)) : num(target.value)) : null;

    let statText = "";
    if (val === null) {
      statText = tStr ? `unknown of ${tStr}${meta.unit === "kcal" ? "" : " " + meta.unit}` : "unknown";
    } else if (tStr) {
      const prefix = unk > 0 ? "at least " : "";
      statText = `${prefix}${valStr} of ${tStr}${meta.unit === "kcal" ? "" : " " + meta.unit}`;
    } else {
      statText = formatNutrient(key, val, unk);
    }

    let overEl = null;
    if (isOver && unk === 0) {
      const overAmt = meta.whole ? Math.round(val - target.value) : num(val - target.value);
      const u = meta.unit === "kcal" ? "" : ` ${meta.unit}`;
      overEl = h("span.ring-over.tnum" + (target.kind === "max" ? ".warn-text" : ".quiet"),
        `${overAmt}${u} over`
      );
    }

    return h("button.ring-btn", {
      type: "button",
      onclick: openAll,
      "aria-label": `${meta.label}: ${statText}. Show all nutrients`,
    },
      ringSvg({ value: val ?? 0, max: target?.value || 1, beet: key === "protein_g", size: 84 }),
      h("span.ring-name", meta.label),
      h("span.ring-stat.tnum", statText),
      overEl,
    );
  });

  return h("section.hero-panel",
    h("div.hero-top",
      h("h1.hero-primary.tnum", primaryText),
      secondaryText ? h("span.hero-secondary.tnum", secondaryText) : null,
      metaText ? h("p.hero-meta.tnum", metaText) : null,
    ),
    h("div.rings-grid", rings),
  );
}

function renderGapAndSuggestions(day, reload) {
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
      h("p.dlg-copy", `${opt.name} · ${num(opt.protein_g)} g protein · ${Math.round(opt.kcal)} kcal`),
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
            const res = await post("/meals", {
              items: [item],
              client_id: uuid(),
            });
            notifyChange(`Added ${opt.name}.`, res.changeId);
            reload();
          },
        },
      ],
    });
  };

  const gapSection = hasGap
    ? h("div",
        h("h2.sec-title", "To reach your protein"),
        h("p.hint", { style: { marginTop: "2px" } }, day.gap.text),
        h("div.gap-list", day.gap.options.map((opt) => {
          const amt = opt.count != null && opt.unit && opt.unit !== "g"
            ? (opt.unit === "piece" ? `${num(opt.count)} ${opt.name.toLowerCase()}, ${num(opt.grams)} g` : `${opt.name}, ${num(opt.count)} ${opt.unit} (${num(opt.grams)} g)`)
            : `${opt.name}, ${num(opt.grams)} g`;
          return h("button.gap-row", {
            type: "button",
            disabled: !state.online,
            onclick: () => openGapAdd(opt),
          },
            h("span.gap-row-name", amt),
            h("span.gap-row-meta.tnum", `${num(opt.protein_g)} g protein · ${Math.round(opt.kcal)} kcal`),
          );
        })),
      )
    : null;

  const sugSection = hasSug
    ? h("div.sug-block" + (hasGap ? "" : ".solo"), day.suggestions.map((sug) =>
        h("div.sug-card",
          h("div.between",
            h("p.sug-text", `${sug.by}: ${sug.text}`),
            btn("Dismiss", async () => {
              try {
                const res = await del(`/suggestions/${sug.id}`);
                notifyChange("Suggestion dismissed.", res.changeId);
                reload();
              } catch (err) { fail(err); }
            }, "subtle sm"),
          ),
          sug.foods?.length
            ? h("div.chips", sug.foods.map((f) =>
                h("button.chip", {
                  type: "button",
                  disabled: !state.online,
                  onclick: () => openGapAdd({
                    food: f.food,
                    name: f.name,
                    grams: f.grams,
                    protein_g: f.protein_g ?? 0,
                    kcal: f.kcal ?? 0,
                  }),
                }, `${f.name} · ${num(f.grams)} g`)
              ))
            : null,
        )
      ))
    : null;

  return h("section.panel", gapSection, sugSection);
}

export function failedActionsForMeal(meal, { onType, onAfter, onDeleted }) {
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
        onCreated: async () => {
          await retry()();
        },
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

function renderMealCard(meal, go, reload, analysingNodes) {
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
      meal.items?.length ? h("div.meal-nums.tnum", mealNutrientsSummary(meal)) : null,
    ];
  } else {
    middle = [
      h("div.meal-foods", mealFoodsSummary(meal)),
      h("div.meal-nums.tnum", mealNutrientsSummary(meal)),
    ];
  }

  const card = h("article.meal-card" + (src ? "" : ".no-photo"), {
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
  return card;
}

function renderWater(day, reload) {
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
    h("div.row", { style: { gap: "6px" } }, plusGlass, moreWater),
  );
}

export async function todayPage(main, dateArg, go) {
  const tz = state.settings.tz || "UTC";
  const today = todayIso(tz);
  const dateIso = dateArg && /^\d{4}-\d{2}-\d{2}$/.test(dateArg) ? dateArg : today;
  const isToday = dateIso === today;

  let alive = true;
  let tickTimer = null;
  let dayData = null;

  renderSkeleton(main, dateIso);

  const openCalendarJump = () => {
    const inp = h("input.input", { type: "date", value: dateIso, max: today });
    const d = dialog({
      title: "Jump to a day",
      body: h("label.field", h("span", "Date"), inp),
      actions: [
        { label: "Today", cls: "ghost", fn: () => go("#/today") },
        { label: "Go", cls: "primary", fn: () => { if (inp.value) go(`#/today/${inp.value}`); } },
      ],
    });
    inp.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && inp.value) { e.preventDefault(); d.close(); go(`#/today/${inp.value}`); }
    });
  };

  function draw() {
    if (!alive || !dayData) return;
    clearTimeout(tickTimer);
    const analysingNodes = [];
    const day = dayData;
    const estCount = day.counts?.estimates || 0;

    const prevBtn = ibtn("left", "Previous day", () => go(`#/today/${shiftDate(dateIso, -1)}`));
    const nextBtn = ibtn("right", "Next day", () => {
      const next = shiftDate(dateIso, 1);
      if (next <= today) go(next === today ? "#/today" : `#/today/${next}`);
    });
    nextBtn.disabled = isToday;

    const estJump = estCount > 0
      ? h("button.est-jump.tnum", {
          type: "button",
          onclick: () => {
            const first = main.querySelector('.meal-card[data-status="estimate"]');
            if (first) {
              first.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "center" });
              first.classList.add("highlight");
              first.querySelector("button")?.focus();
              setTimeout(() => first.classList.remove("highlight"), 1400);
            }
          },
        }, `${estCount} ${estCount === 1 ? "estimate" : "estimates"}`)
      : null;

    const offlineBar = !state.online
      ? h("div.offline-bar", { role: "status" }, icon("wifiOff"), "Can't reach the server. Trying again…")
      : null;

    const mealsSection = day.meals?.length
      ? h("section.stack-sm",
          h("h2.sr-only", "Meals"),
          h("div.meals-grid", day.meals.map((m) => renderMealCard(m, go, load, analysingNodes))),
        )
      : h("section.empty-box",
          h("p", isToday ? "Nothing yet today." : "Nothing logged on this day."),
          isToday
            ? btn("Add meal", () => openAddMeal({ targetDay: dateIso, onAdded: () => load() }), "primary")
            : btn("Add meal to this day", () => openAddMeal({ targetDay: dateIso, onAdded: () => load() }), "ghost"),
        );

    clear(main).append(
      h("div.stack",
        offlineBar,
        h("div.day-bar",
          h("div.day-nav",
            prevBtn,
            h("button.day-title-btn", {
              type: "button",
              onclick: openCalendarJump,
              "aria-label": `${dayLabel(dateIso, tz)}, choose date`,
            }, dayLabel(dateIso, tz), icon("cal")),
            nextBtn,
            !isToday ? btn("Today", () => go("#/today"), "subtle sm") : null,
          ),
          estJump,
        ),
        renderHero(day, go),
        renderGapAndSuggestions(day, load),
        mealsSection,
        renderWater(day, load),
      )
    );

    if (analysingNodes.length) {
      tickTimer = setInterval(() => {
        for (const item of analysingNodes) {
          item.el.textContent = analysingMessage(item.meal, tz);
        }
      }, 5000);
    }
  }

  async function load() {
    try {
      dayData = await get(`/day?date=${encodeURIComponent(dateIso)}`);
      if (alive) draw();
    } catch (err) {
      if (!alive || err.status === 401) return;
      if (dayData) {
        draw(); // keep rendered day visible with offline banner
        return;
      }
      clear(main).append(
        h("div.stack",
          !state.online ? h("div.offline-bar", icon("wifiOff"), "Can't reach the server. Trying again…") : null,
          h("div.empty-box",
            h("strong", "Couldn't load this day."),
            h("p", err.message),
            btn("Try again", () => load(), "primary"),
          ),
        )
      );
    }
  }

  await load();

  const unsub = onState((kind) => {
    if (!alive) return;
    if (["refresh", "meal", "day", "profile", "online"].includes(kind)) load();
    else if (kind === "offline") draw();
  });

  const onKey = (e) => {
    if (e.target.closest?.("input,textarea,select,[contenteditable]") || document.querySelector("dialog[open]")) return;
    if (e.key === "ArrowLeft") {
      e.preventDefault();
      go(`#/today/${shiftDate(dateIso, -1)}`);
    } else if (e.key === "ArrowRight" && !isToday) {
      e.preventDefault();
      const next = shiftDate(dateIso, 1);
      go(next === today ? "#/today" : `#/today/${next}`);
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
