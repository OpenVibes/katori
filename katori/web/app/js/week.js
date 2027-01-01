// Week & Month screen: daily averages, interactive bar chart with target line, streak, weight chart, eaten most.

import { get, post, del } from "./api.js";
import { h, btn, ibtn, icon, dialog, clear, fail, uuid } from "./ui.js";
import {
  NUTRIENT_MAP, todayIso, shiftDate, shortDayTick, shortDate, num, formatNutrient, amountWithUnit,
} from "./fmt.js";
import { state, targetMap, refreshProfile, notifyChange, onState, may } from "./state.js";

const CHART_NUTRIENTS = [
  { key: "protein_g", label: "Protein", unit: "g", beet: true },
  { key: "kcal", label: "Calories", unit: "kcal", beet: false },
  { key: "carbs_g", label: "Carbs", unit: "g", beet: false },
  { key: "fat_g", label: "Fat", unit: "g", beet: false },
];

function renderBarChart(range, activeKey, go, onSelectInfo) {
  const ns = "http://www.w3.org/2000/svg";
  const days = range.days || [];
  const tMap = targetMap(range.targets || state.targets);
  const targetVal = tMap[activeKey]?.value ?? null;
  const meta = CHART_NUTRIENTS.find((c) => c.key === activeKey) || CHART_NUTRIENTS[0];

  const vals = days.map((d) => (d.logged ? d[activeKey] : null)).filter((v) => v != null);
  const maxVal = Math.max(targetVal || 0, ...vals, 10) * 1.15;

  const w = 720;
  const hPx = 220;
  const padL = 8;
  const padR = 8;
  const padT = 18;
  const padB = 34;
  const plotW = w - padL - padR;
  const plotH = hPx - padT - padB;
  const count = Math.max(days.length, 1);
  const slotW = plotW / count;
  const barW = Math.max(6, Math.min(44, slotW * 0.62));

  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${w} ${hPx}`);
  svg.setAttribute("class", "bars-svg");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `Daily ${meta.label.toLowerCase()} bars`);

  // Baseline
  const baseLine = document.createElementNS(ns, "line");
  baseLine.setAttribute("x1", String(padL));
  baseLine.setAttribute("x2", String(w - padR));
  baseLine.setAttribute("y1", String(padT + plotH));
  baseLine.setAttribute("y2", String(padT + plotH));
  baseLine.setAttribute("stroke", "var(--line)");
  baseLine.setAttribute("stroke-width", "1");
  svg.append(baseLine);

  // Target dashed line
  if (targetVal != null && targetVal > 0) {
    const ty = padT + plotH - (targetVal / maxVal) * plotH;
    const tLine = document.createElementNS(ns, "line");
    tLine.setAttribute("x1", String(padL));
    tLine.setAttribute("x2", String(w - padR));
    tLine.setAttribute("y1", ty.toFixed(1));
    tLine.setAttribute("y2", ty.toFixed(1));
    tLine.setAttribute("stroke", meta.beet ? "var(--beet)" : "var(--line-strong)");
    tLine.setAttribute("stroke-width", "1.5");
    tLine.setAttribute("stroke-dasharray", "5 5");
    svg.append(tLine);
  }

  days.forEach((d, idx) => {
    const cx = padL + idx * slotW + slotW / 2;
    const x = cx - barW / 2;
    const val = d.logged ? d[activeKey] : null;
    const barH = val != null && val > 0 ? Math.max(4, (val / maxVal) * plotH) : 0;
    const y = padT + plotH - barH;

    const g = document.createElementNS(ns, "g");
    g.setAttribute("class", "bar-hit");
    g.setAttribute("tabindex", "0");
    g.setAttribute("role", "button");
    const desc = d.logged
      ? `${shortDate(d.day)}: ${val != null ? amountWithUnit(activeKey, val) : "unknown"}${d.estimates > 0 ? `, ${d.estimates} estimate` : ""}`
      : `${shortDate(d.day)}: nothing logged`;
    g.setAttribute("aria-label", desc);

    // Invisible wide hit area
    const hit = document.createElementNS(ns, "rect");
    hit.setAttribute("x", (padL + idx * slotW).toFixed(1));
    hit.setAttribute("y", String(padT));
    hit.setAttribute("width", slotW.toFixed(1));
    hit.setAttribute("height", String(plotH + padB));
    hit.setAttribute("fill", "transparent");
    hit.setAttribute("class", "bar-focus");
    g.append(hit);

    if (d.logged && barH > 0) {
      const rect = document.createElementNS(ns, "rect");
      rect.setAttribute("x", x.toFixed(1));
      rect.setAttribute("y", y.toFixed(1));
      rect.setAttribute("width", barW.toFixed(1));
      rect.setAttribute("height", barH.toFixed(1));
      rect.setAttribute("rx", "4");
      rect.setAttribute("fill", meta.beet ? "var(--beet)" : "var(--text)");
      if (d.estimates > 0) rect.setAttribute("fill-opacity", "0.78");
      g.append(rect);

      // PRODUCT.md: Days with estimates have a dashed top
      if (d.estimates > 0) {
        const cap = document.createElementNS(ns, "line");
        cap.setAttribute("x1", (x + 1).toFixed(1));
        cap.setAttribute("x2", (x + barW - 1).toFixed(1));
        cap.setAttribute("y1", (y + 1).toFixed(1));
        cap.setAttribute("y2", (y + 1).toFixed(1));
        cap.setAttribute("stroke", "var(--ground)");
        cap.setAttribute("stroke-width", "3");
        cap.setAttribute("stroke-dasharray", "4 3");
        g.append(cap);
      }
    }

    // X-axis tick label (every day for 7d, every 5th day for 30d)
    const showTick = count <= 10 || idx === 0 || idx === count - 1 || idx % 5 === 0;
    if (showTick) {
      const lbl = document.createElementNS(ns, "text");
      lbl.setAttribute("x", cx.toFixed(1));
      lbl.setAttribute("y", String(hPx - 10));
      lbl.setAttribute("text-anchor", "middle");
      lbl.setAttribute("fill", "var(--quiet)");
      lbl.setAttribute("font-size", "13");
      lbl.textContent = count <= 10 ? shortDayTick(d.day) : shortDate(d.day);
      g.append(lbl);
    }

    const report = () => onSelectInfo(d, desc);
    g.addEventListener("mouseenter", report);
    g.addEventListener("focus", report);
    g.addEventListener("click", () => {
      onSelectInfo(d, desc);
      if (d.logged) go(`#/today/${d.day}`);
    });
    g.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        onSelectInfo(d, desc);
        if (d.logged) go(`#/today/${d.day}`);
      }
    });

    svg.append(g);
  });

  return svg;
}

function renderWeightChart(weights) {
  if (!weights || !weights.length) return null;
  const sorted = [...weights].sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
  const ns = "http://www.w3.org/2000/svg";
  const w = 720;
  const hPx = 150;
  const padL = 46;
  const padR = 16;
  const padT = 16;
  const padB = 26;
  const plotW = w - padL - padR;
  const plotH = hPx - padT - padB;

  const kgs = sorted.flatMap((x) => [x.kg, x.average_7d]).filter((v) => v != null);
  const minK = Math.floor(Math.min(...kgs) - 0.5);
  const maxK = Math.ceil(Math.max(...kgs) + 0.5);
  const spanK = Math.max(1, maxK - minK);

  const times = sorted.map((x) => Date.parse(x.at));
  const minT = Math.min(...times);
  const maxT = Math.max(...times);
  const spanT = Math.max(1, maxT - minT);

  const px = (t, idx) => (sorted.length === 1 ? padL + plotW / 2 : padL + ((t - minT) / spanT) * plotW);
  const py = (kg) => padT + plotH - ((kg - minK) / spanK) * plotH;

  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${w} ${hPx}`);
  svg.setAttribute("class", "bars-svg");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", "Weight trend");

  for (const tick of [minK, (minK + maxK) / 2, maxK]) {
    const y = py(tick);
    const gl = document.createElementNS(ns, "line");
    gl.setAttribute("x1", String(padL));
    gl.setAttribute("x2", String(w - padR));
    gl.setAttribute("y1", y.toFixed(1));
    gl.setAttribute("y2", y.toFixed(1));
    gl.setAttribute("stroke", "var(--line)");
    gl.setAttribute("stroke-width", "1");
    svg.append(gl);

    const tx = document.createElementNS(ns, "text");
    tx.setAttribute("x", String(padL - 8));
    tx.setAttribute("y", (y + 4).toFixed(1));
    tx.setAttribute("text-anchor", "end");
    tx.setAttribute("fill", "var(--quiet)");
    tx.setAttribute("font-size", "13");
    tx.textContent = num(tick);
    svg.append(tx);
  }

  // 7-day average line
  if (sorted.length > 1) {
    const pts = sorted.map((x, i) => `${px(Date.parse(x.at), i).toFixed(1)},${py(x.average_7d ?? x.kg).toFixed(1)}`).join(" ");
    const poly = document.createElementNS(ns, "polyline");
    poly.setAttribute("points", pts);
    poly.setAttribute("fill", "none");
    poly.setAttribute("stroke", "var(--beet)");
    poly.setAttribute("stroke-width", "2.5");
    poly.setAttribute("stroke-linejoin", "round");
    poly.setAttribute("stroke-linecap", "round");
    svg.append(poly);
  }

  // Individual weighing dots
  sorted.forEach((x, i) => {
    const c = document.createElementNS(ns, "circle");
    c.setAttribute("cx", px(Date.parse(x.at), i).toFixed(1));
    c.setAttribute("cy", py(x.kg).toFixed(1));
    c.setAttribute("r", "4.5");
    c.setAttribute("fill", "var(--text)");
    c.setAttribute("stroke", "var(--panel)");
    c.setAttribute("stroke-width", "1.5");
    svg.append(c);
  });

  return svg;
}

export async function weekPage(main, go) {
  const tz = state.settings.tz || "UTC";
  const today = todayIso(tz);
  let alive = true;
  let mode = "week"; // "week" | "month"
  let endDate = today;
  let activeKey = "protein_g";
  let rangeData = null;

  const spanDays = () => (mode === "week" ? 7 : 30);
  const fromDate = () => shiftDate(endDate, -(spanDays() - 1));

  const openAddWeight = () => {
    const latest = rangeData?.weights?.[0]?.kg ?? state.profile?.weight_kg ?? 70;
    const inp = h("input.input.tnum", {
      type: "number",
      step: "0.1",
      min: "20",
      max: "400",
      value: Number(latest).toFixed(1),
    });
    dialog({
      title: "Add weight",
      body: h("label.field", h("span", "Weight (kg)"), inp),
      actions: [
        { label: "Cancel" },
        {
          label: "Save",
          cls: "primary",
          fn: async () => {
            const kg = Number(inp.value);
            if (!kg || kg < 20 || kg > 400) throw new Error("Enter a weight between 20 and 400 kg.");
            const res = await post("/weights", { kg, client_id: uuid() });
            const prof = await refreshProfile().catch(() => null);
            const tMap = targetMap(prof?.targets || state.targets);
            const msg = tMap.kcal && tMap.protein_g
              ? `Targets updated: ${Math.round(tMap.kcal.value)} kcal, ${num(tMap.protein_g.value)} g protein.`
              : `Saved ${kg.toFixed(1)} kg.`;
            notifyChange(msg, res.changeId);
            load();
          },
        },
      ],
    });
  };

  function draw() {
    if (!alive || !rangeData) return;
    const r = rangeData;
    const tMap = targetMap(r.targets || state.targets);
    const canForward = endDate < today;

    const prevBtn = ibtn("left", "Earlier", () => { endDate = shiftDate(endDate, -spanDays()); load(); });
    const nextBtn = ibtn("right", "Later", () => {
      const next = shiftDate(endDate, spanDays());
      endDate = next > today ? today : next;
      load();
    });
    nextBtn.disabled = !canForward;

    const header = h("div.day-bar",
      h("div.seg",
        h("button.seg-btn", {
          type: "button",
          "aria-pressed": String(mode === "week"),
          onclick: () => { mode = "week"; endDate = today; load(); },
        }, "Week"),
        h("button.seg-btn", {
          type: "button",
          "aria-pressed": String(mode === "month"),
          onclick: () => { mode = "month"; endDate = today; load(); },
        }, "Month"),
      ),
      h("div.day-nav",
        prevBtn,
        h("span.tnum", { style: { fontWeight: "600", minWidth: "130px", textAlign: "center" } },
          `${shortDate(r.from)} – ${shortDate(r.to)}`
        ),
        nextBtn,
      ),
    );

    const latestWeight = r.weights?.[0] || null;
    const weightPanel = h("section.panel.stack-sm",
      h("div.between", { style: { flexWrap: "wrap" } },
        h("div",
          h("h2.sec-title", "Weight"),
          latestWeight
            ? h("p.hint.tnum", `${Number(latestWeight.kg).toFixed(1)} kg · 7-day average ${Number(latestWeight.average_7d).toFixed(1)} kg`)
            : h("p.hint", "No weight entries in this period."),
        ),
        may("log") ? btn("Add weight", openAddWeight, "primary sm", "plus") : null,
      ),
      renderWeightChart(r.weights),
    );

    if (r.days_counted === 0) {
      clear(main).append(
        h("div.stack",
          !state.online ? h("div.offline-bar", icon("wifiOff"), "Can't reach the server. Trying again…") : null,
          header,
          h("section.empty-box",
            h("p", "Log a few meals and your averages show up here."),
          ),
          weightPanel,
        )
      );
      return;
    }

    // Averages cards (clicking switches active chart nutrient)
    const avgCards = CHART_NUTRIENTS.map((c) => {
      const val = r.averages?.[c.key];
      const unk = r.unknown?.[c.key] || 0;
      const target = tMap[c.key];
      return h("button.avg-card-btn" + (activeKey === c.key ? ".active" : ""), {
        type: "button",
        "aria-pressed": String(activeKey === c.key),
        onclick: () => { activeKey = c.key; draw(); },
      },
        h("div.hint", c.label),
        h("div.tnum", { style: { fontSize: "20px", fontWeight: "600", marginTop: "2px" } },
          formatNutrient(c.key, val, unk)
        ),
        target ? h("div.hint.tnum", `target ${amountWithUnit(c.key, target.value)}`) : null,
      );
    });

    const infoLine = h("p.hint.tnum", { style: { minHeight: "20px" } },
      tMap[activeKey]
        ? `Dashed line: today's target (${amountWithUnit(activeKey, tMap[activeKey].value)}). Dashed bar top = includes estimates.`
        : "Dashed bar top = includes estimates."
    );

    const chartSvg = renderBarChart(r, activeKey, go, (d, desc) => {
      infoLine.textContent = desc;
    });

    const streakBanner = r.protein_streak > 0
      ? h("section.panel.between",
          h("strong.tnum", `${r.protein_streak} ${r.protein_streak === 1 ? "day" : "days"} in a row with enough protein`),
          h("span.hint", "At least 90% of target"),
        )
      : null;

    const topFoods = r.top_foods?.length
      ? h("section.stack-sm",
          h("h2.sec-title", "Eaten most"),
          h("div.list-panel", r.top_foods.slice(0, 5).map((tf) =>
            h("button.list-row-btn", {
              type: "button",
              onclick: () => go(`#/foods/${encodeURIComponent(tf.food)}`),
            },
              h("strong", tf.name),
              h("span.hint.tnum", `${tf.times} ${tf.times === 1 ? "time" : "times"} · ${num(tf.grams)} g`),
            )
          )),
        )
      : null;

    clear(main).append(
      h("div.stack",
        !state.online ? h("div.offline-bar", icon("wifiOff"), "Can't reach the server. Trying again…") : null,
        header,
        h("section.panel.stack-sm",
          h("div.between", { style: { flexWrap: "wrap" } },
            h("div",
              h("h1.sec-title", "Average a day"),
              h("p.hint.tnum", `from ${r.days_counted} ${r.days_counted === 1 ? "day" : "days"} with meals${r.today_left_out ? " · Today isn't counted yet." : ""}`),
            ),
          ),
          h("div.avg-grid", avgCards),
          h("div", { style: { marginTop: "8px" } }, chartSvg),
          infoLine,
        ),
        streakBanner,
        weightPanel,
        topFoods,
      )
    );
  }

  async function load() {
    clear(main).append(
      h("div.stack",
        h("div.skel", { style: { height: "44px", width: "260px" } }),
        h("div.panel", h("div.skel", { style: { height: "220px", width: "100%" } })),
      )
    );
    try {
      rangeData = await get(`/range?from=${encodeURIComponent(fromDate())}&to=${encodeURIComponent(endDate)}`);
      if (alive) draw();
    } catch (err) {
      if (!alive || err.status === 401) return;
      clear(main).append(
        h("div.empty-box",
          h("strong", "Couldn't load averages."),
          h("p", err.message),
          btn("Try again", () => load(), "primary"),
        )
      );
    }
  }

  await load();
  const unsub = onState((kind) => {
    if (!alive) return;
    if (["refresh", "meal", "profile", "online"].includes(kind)) load();
    else if (kind === "offline") draw();
  });

  return () => { alive = false; unsub(); };
}
