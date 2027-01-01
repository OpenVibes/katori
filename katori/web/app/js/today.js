// Today screen: day line, big whole-number remaining protein & kcal, compact 4 rings, meals first, then suggestions & water.

import { get } from "./api.js";
import { h, btn, ibtn, icon, dialog, clear } from "./ui.js";
import {
  NUTRIENT_MAP, todayIso, shiftDate, dayLabel, wholeNum, kcalText, proteinText,
  formatNutrient, analysingMessage, ringSvg,
} from "./fmt.js";
import { state, targetMap, hasTargets, onState, may } from "./state.js";
import { openAddMeal } from "./add_meal.js";
import { openNutrientsSheet } from "./food_form.js";
import { renderMealCard, renderGapAndSuggestions, renderWaterBar } from "./today_cards.js";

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
        h("div.skel", { style: { height: "42px", width: "58%", marginBottom: "14px" } }),
        h("div.rings-grid",
          [0, 1, 2, 3].map(() => h("div.ring-btn",
            h("div.skel-ring"),
            h("div.skel", { style: { height: "13px", width: "52px" } }),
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
  const tMap = targetMap(day.targets || []);
  const showTargets = hasTargets(day.targets) && (tMap.protein_g || tMap.kcal);

  if (!showTargets) {
    return h("section.panel.between", { style: { flexWrap: "wrap" } },
      h("div.stack-sm",
        h("strong", "Tell Katori your weight and height to see what's left."),
        day.meals.length
          ? h("span.hint.tnum", `Eaten: ${kcalText(day.totals?.kcal, day.unknown?.kcal)} · ${proteinText(day.totals?.protein_g, day.unknown?.protein_g, { whole: true })}`)
          : null,
      ),
      may("log") ? btn("Set targets", () => go("#/profile"), "primary") : null,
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
        primaryText = `Protein reached · at least ${wholeNum(pTot)} of ${wholeNum(pt.value)} g`;
      } else if (pTot === null) {
        primaryText = "Protein unknown";
        metaText = `of ${wholeNum(pt.value)} g · ${pUnk} ${pUnk === 1 ? "food" : "foods"} unknown`;
      } else {
        primaryText = `At least ${wholeNum(pTot)} g protein eaten`;
        metaText = `of ${wholeNum(pt.value)} g · ${pUnk} ${pUnk === 1 ? "food" : "foods"} unknown`;
      }
    } else if (pLeft <= 0) {
      primaryText = `Protein reached · ${wholeNum(pTot)} of ${wholeNum(pt.value)} g`;
      if (pLeft < 0) metaText = `${wholeNum(Math.abs(pLeft))} g over`;
    } else {
      primaryText = `${wholeNum(pLeft)} g protein left`;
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
    const valStr = val === null ? "unknown" : wholeNum(val);
    const tStr = target ? wholeNum(target.value) : null;

    let statText = "";
    if (val === null) {
      statText = tStr ? `unknown of ${tStr}${meta.unit === "kcal" ? "" : " " + meta.unit}` : "unknown";
    } else if (tStr) {
      const prefix = unk > 0 ? "at least " : "";
      statText = `${prefix}${valStr} of ${tStr}${meta.unit === "kcal" ? "" : " " + meta.unit}`;
    } else {
      statText = formatNutrient(key, val, unk, { whole: true });
    }

    let overEl = null;
    if (isOver && unk === 0) {
      const overAmt = wholeNum(val - target.value);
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
      ringSvg({ value: val ?? 0, max: target?.value || 1, beet: key === "protein_g", size: 72 }),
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
          may("log")
            ? (isToday
                ? btn("Add meal", () => openAddMeal({ targetDay: dateIso, onAdded: () => load() }), "primary")
                : btn("Add meal to this day", () => openAddMeal({ targetDay: dateIso, onAdded: () => load() }), "ghost"))
            : null,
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
        mealsSection,
        renderGapAndSuggestions(day, load),
        renderWaterBar(day, load),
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
      if (dayData) { draw(); return; }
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
