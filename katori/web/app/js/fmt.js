// Formatting rules, nutrient metadata, natural pluralization, time/date helpers, confidence dots, and bowl rings.
// Matches PRODUCT.md and BRAND.md; never computes meal/day totals client-side.

export const NUTRIENTS = [
  { key: "kcal", label: "Calories", inlineLabel: "calories", unit: "kcal", whole: true, core: true },
  { key: "protein_g", label: "Protein", inlineLabel: "protein", unit: "g", whole: false, core: true },
  { key: "carbs_g", label: "Carbs", inlineLabel: "carbs", unit: "g", whole: false, core: true },
  { key: "fat_g", label: "Fat", inlineLabel: "fat", unit: "g", whole: false, core: true },
  { key: "fibre_g", label: "Fibre", inlineLabel: "fibre", unit: "g", whole: false },
  { key: "sugar_g", label: "Sugar", inlineLabel: "sugar", unit: "g", whole: false },
  { key: "sodium_mg", label: "Sodium", inlineLabel: "sodium", unit: "mg", whole: true },
  { key: "iron_mg", label: "Iron", inlineLabel: "iron", unit: "mg", whole: false },
  { key: "calcium_mg", label: "Calcium", inlineLabel: "calcium", unit: "mg", whole: true },
  { key: "b12_ug", label: "Vitamin B12", inlineLabel: "vitamin B12", unit: "µg", whole: false },
  { key: "vitd_ug", label: "Vitamin D", inlineLabel: "vitamin D", unit: "µg", whole: false },
  { key: "water_g", label: "Water", inlineLabel: "water", unit: "ml", whole: true },
];

export const NUTRIENT_MAP = Object.fromEntries(NUTRIENTS.map((n) => [n.key, n]));

export const ALL_UNITS = ["piece", "slice", "katori", "bowl", "glass", "cup", "plate", "tbsp", "tsp", "serving", "g"];
export const HALF_STEP_UNITS = new Set(["katori", "bowl", "glass", "cup", "plate"]);
export const SLOTS = [
  ["breakfast", "Breakfast"],
  ["lunch", "Lunch"],
  ["snack", "Snack"],
  ["dinner", "Dinner"],
];
export const SLOT_LABEL = Object.fromEntries(SLOTS);

const UNIT_PLURAL = {
  piece: "pieces",
  slice: "slices",
  katori: "katoris",
  bowl: "bowls",
  glass: "glasses",
  cup: "cups",
  plate: "plates",
  serving: "servings",
  tbsp: "tbsp",
  tsp: "tsp",
  g: "g",
};

// Indian kitchen dishes stay uninflected after a number per PRODUCT.md ("2 roti").
const INVARIANT_FOODS = new Set([
  "roti", "chapati", "phulka", "paratha", "puri", "poori", "naan", "kulcha", "bhakri",
  "thepla", "idli", "dosa", "uttapam", "vada", "samosa", "pakora", "kachori", "dhokla",
  "chilla", "cheela", "poha", "upma", "dal", "khichdi", "sabzi", "paneer", "tofu", "dahi",
]);

export function pluralizeUnit(unit, count) {
  if (!unit) return "";
  if (count == null || Number(count) === 1) return unit;
  return UNIT_PLURAL[unit] || unit;
}

function pluralizeWord(word) {
  const lower = word.toLowerCase();
  if (!lower || INVARIANT_FOODS.has(lower) || lower.endsWith("s")) return word;
  if (/(?:sh|ch|x|z)$/.test(lower)) return word + "es";
  if (/[^aeiou]y$/.test(lower)) return word.slice(0, -1) + "ies";
  return word + "s";
}

export function pluralizeFoodName(name, count, { preserveCase = false } = {}) {
  const raw = (name || "").trim();
  const base = preserveCase ? raw : raw.toLowerCase();
  if (!base || count == null || Number(count) === 1) return base;
  // Inverted USDA names like "Egg, boiled" -> "eggs, boiled"
  const commaIdx = base.indexOf(",");
  if (commaIdx > 0) {
    const head = base.slice(0, commaIdx).trim();
    const tail = base.slice(commaIdx);
    const parts = head.split(/\s+/);
    parts[parts.length - 1] = pluralizeWord(parts[parts.length - 1]);
    return parts.join(" ") + tail;
  }
  const parts = base.split(/\s+/);
  const last = parts[parts.length - 1];
  if (INVARIANT_FOODS.has(last.toLowerCase())) return base;
  parts[parts.length - 1] = pluralizeWord(last);
  return parts.join(" ");
}

export function num(v) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "";
  const n = Number(v);
  if (Number.isInteger(n)) return String(n);
  return String(Number(n.toFixed(2))).replace(/\.0+$/, "");
}

export function wholeNum(v) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "";
  return String(Math.round(Number(v)));
}

export function kcalText(v, unknownCount = 0) {
  if (v === null || v === undefined) return "kcal unknown";
  const base = `${Math.round(v)} kcal`;
  return unknownCount > 0 ? `at least ${base}` : base;
}

export function proteinText(v, unknownCount = 0, { whole = false } = {}) {
  if (v === null || v === undefined) return "protein unknown";
  const formatted = whole ? wholeNum(v) : num(v);
  const base = `${formatted} g protein`;
  return unknownCount > 0 ? `at least ${base}` : base;
}

export function amountWithUnit(key, val, { whole = false } = {}) {
  const meta = NUTRIENT_MAP[key];
  if (val === null || val === undefined) return "unknown";
  const formatted = (whole || meta?.whole) ? String(Math.round(val)) : num(val);
  return meta ? `${formatted} ${meta.unit}` : formatted;
}

export function formatNutrient(key, val, unknownCount = 0, opts = {}) {
  if (val === null || val === undefined) return "unknown";
  const base = amountWithUnit(key, val, opts);
  return unknownCount > 0 ? `at least ${base}` : base;
}

export function itemQtyInline(item) {
  const nm = item.name || "";
  if (item.count != null && item.unit) {
    if (item.unit === "piece") return `${num(item.count)} ${pluralizeFoodName(nm, item.count)}`;
    if (item.unit === "g") return `${num(item.grams)} g ${nm.toLowerCase()}`;
    return `${num(item.count)} ${pluralizeUnit(item.unit, item.count)} ${nm.toLowerCase()}`;
  }
  if (item.grams != null) return `${nm} (${num(item.grams)} g)`;
  return nm;
}

export function itemSubtitle(item) {
  if (item.count != null && item.unit && item.unit !== "g") {
    return `${num(item.count)} ${pluralizeUnit(item.unit, item.count)} · ${num(item.grams)} g`;
  }
  return `${num(item.grams)} g`;
}

export function mealFoodsSummary(meal) {
  if (meal.items && meal.items.length) {
    return meal.items.map(itemQtyInline).join(", ");
  }
  if (meal.words) return meal.words;
  return meal.title || SLOT_LABEL[meal.slot] || "Meal";
}

export function mealNutrientsSummary(meal, { whole = false } = {}) {
  const k = meal.totals?.kcal;
  const p = meal.totals?.protein_g;
  const uk = meal.unknown?.kcal || 0;
  const up = meal.unknown?.protein_g || 0;
  if (k === null && p === null) return "nutrients unknown";
  return `${kcalText(k, uk)} · ${proteinText(p, up, { whole })}`;
}

// ---- Time and date formatting in server timezone (settings.tz)
function tzParts(date, tz) {
  const fmt = new Intl.DateTimeFormat("en-CA", {
    timeZone: tz || "UTC",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
  const map = Object.fromEntries(fmt.formatToParts(date).map((p) => [p.type, p.value]));
  const hour = map.hour === "24" ? "00" : map.hour;
  return { ...map, hour };
}

export function todayIso(tz) {
  const p = tzParts(new Date(), tz);
  return `${p.year}-${p.month}-${p.day}`;
}

export function shiftDate(iso, deltaDays) {
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + deltaDays));
  return dt.toISOString().slice(0, 10);
}

export function dayLabel(iso, tz) {
  if (!iso) return "";
  const t = todayIso(tz);
  if (iso === t) return "Today";
  if (iso === shiftDate(t, -1)) return "Yesterday";
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d, 12, 0, 0));
  return new Intl.DateTimeFormat("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  }).format(dt);
}

export function shortDayTick(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d, 12, 0, 0));
  return new Intl.DateTimeFormat("en-GB", { weekday: "short", timeZone: "UTC" }).format(dt);
}

export function shortDate(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d, 12, 0, 0));
  return new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" }).format(dt);
}

export function clockTime(isoTs, tz) {
  if (!isoTs) return "";
  const dt = new Date(isoTs);
  if (Number.isNaN(dt.getTime())) return "";
  const p = tzParts(dt, tz);
  return `${p.hour}:${p.minute}`;
}

export function defaultSlot(tz) {
  const hr = Number(tzParts(new Date(), tz).hour);
  if (hr >= 4 && hr <= 10) return "breakfast";
  if (hr >= 11 && hr <= 15) return "lunch";
  if (hr >= 16 && hr <= 18) return "snack";
  return "dinner";
}

export function toLocalDateTimeInput(isoTs, tz) {
  const dt = isoTs ? new Date(isoTs) : new Date();
  const p = tzParts(dt, tz);
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
}

export function mealWhenLabel(meal, tz) {
  const slot = SLOT_LABEL[meal.slot] || meal.slot;
  const clk = clockTime(meal.eaten_at, tz);
  const day = dayLabel(meal.day, tz);
  return day === "Today" ? `${slot} · Today, ${clk}` : `${slot} · ${day}, ${clk}`;
}

// ---- Meal status & analysing progress copy (exact PRODUCT.md strings)
export function mealStatusInfo(meal) {
  switch (meal.status) {
    case "confirmed": return { label: "Confirmed", cls: "confirmed" };
    case "estimate": return { label: "Estimate", cls: "estimate" };
    case "analysing": return { label: "Looking at your photo…", cls: "analysing" };
    case "failed": return { label: "Couldn't analyse", cls: "failed" };
    default: return { label: meal.status || "", cls: "estimate" };
  }
}

export function analysingMessage(meal, tz) {
  const a = meal.analysis || {};
  if (a.step === "local_queue") return "In line for the model on your server";
  if (a.step === "local") return "The model on your server is looking…";
  if (a.step === "waiting" && a.local_at && a.asked_at) {
    const elapsed = (Date.now() - Date.parse(a.asked_at)) / 1000;
    if (elapsed >= 30) return `The model on your server takes over at ${clockTime(a.local_at, tz)}`;
  }
  return meal.photo ? "Looking at your photo…" : "Looking up what you ate…";
}

export function failedReasonCopy(reason) {
  switch (reason) {
    case "not_food": return "No food found in this photo.";
    case "unreadable": return "The photo is too dark or blurred.";
    case "no_answer": return "No agent answered.";
    case "local_unavailable": return "The model on your server isn't running.";
    case "local_failed": return "The model couldn't read this one.";
    case "barcode_unknown": return "This packet isn't in Open Food Facts.";
    case "barcode_unreachable": return "Couldn't reach Open Food Facts.";
    default: return "Couldn't analyse this meal.";
  }
}

// ---- Visual primitives: confidence dot (8px, text colour) & bowl ring (10px track, round caps)
const CONFIDENCE_LABELS = { high: "sure", medium: "fairly sure", low: "not sure" };

export function confidenceDot(level) {
  if (!level || !CONFIDENCE_LABELS[level]) return null;
  const ns = "http://www.w3.org/2000/svg";
  const wrap = document.createElement("span");
  wrap.className = "conf-wrap";
  wrap.title = CONFIDENCE_LABELS[level];

  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 12 12");
  svg.setAttribute("width", "10");
  svg.setAttribute("height", "10");
  svg.setAttribute("aria-hidden", "true");
  svg.classList.add("conf-dot");

  const ring = document.createElementNS(ns, "circle");
  ring.setAttribute("cx", "6");
  ring.setAttribute("cy", "6");
  ring.setAttribute("r", "4.5");
  ring.setAttribute("stroke", "currentColor");
  ring.setAttribute("stroke-width", "1.5");
  ring.setAttribute("fill", level === "high" ? "currentColor" : "none");
  svg.append(ring);

  if (level === "medium") {
    const half = document.createElementNS(ns, "path");
    half.setAttribute("d", "M6 1.5A4.5 4.5 0 0 0 6 10.5Z");
    half.setAttribute("fill", "currentColor");
    svg.append(half);
  }

  const sr = document.createElement("span");
  sr.className = "sr-only";
  sr.textContent = CONFIDENCE_LABELS[level];
  wrap.append(svg, sr);
  return wrap;
}

export function ringSvg({ value, max, beet = false, size = 76 }) {
  const ns = "http://www.w3.org/2000/svg";
  const vb = 104;
  const r = 42;
  const circ = 2 * Math.PI * r;
  const ratio = max > 0 && value != null ? Math.max(0, Math.min(1, value / max)) : 0;
  const targetOffset = circ * (1 - ratio);

  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${vb} ${vb}`);
  svg.setAttribute("width", String(size));
  svg.setAttribute("height", String(size));
  svg.setAttribute("aria-hidden", "true");
  svg.classList.add("bowl-ring");

  const track = document.createElementNS(ns, "circle");
  track.setAttribute("cx", String(vb / 2));
  track.setAttribute("cy", String(vb / 2));
  track.setAttribute("r", String(r));
  track.setAttribute("fill", "none");
  track.setAttribute("stroke", "var(--line)");
  track.setAttribute("stroke-width", "10");

  const arc = document.createElementNS(ns, "circle");
  arc.setAttribute("cx", String(vb / 2));
  arc.setAttribute("cy", String(vb / 2));
  arc.setAttribute("r", String(r));
  arc.setAttribute("fill", "none");
  arc.setAttribute("stroke", beet ? "var(--beet)" : "var(--text)");
  arc.setAttribute("stroke-width", "10");
  arc.setAttribute("stroke-linecap", "round");
  arc.setAttribute("stroke-dasharray", circ.toFixed(2));
  arc.setAttribute("transform", `rotate(-90 ${vb / 2} ${vb / 2})`);
  arc.classList.add("bowl-ring-arc");

  if (ratio <= 0) {
    arc.setAttribute("stroke-dashoffset", circ.toFixed(2));
    arc.style.opacity = "0";
  } else {
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (reduced) {
      arc.setAttribute("stroke-dashoffset", targetOffset.toFixed(2));
    } else {
      arc.setAttribute("stroke-dashoffset", circ.toFixed(2));
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          arc.setAttribute("stroke-dashoffset", targetOffset.toFixed(2));
        });
      });
    }
  }

  svg.append(track, arc);
  return svg;
}

export function scopeLabel(scope) {
  switch (scope) {
    case "read": return "Can read";
    case "analyse": return "Can analyse meals";
    case "full": return "Can do everything";
    default: return scope || "";
  }
}

export function actorLabel(actor) {
  if (!actor) return "";
  if (actor.type === "me") return actor.via ? `You, ${actor.via}` : "You";
  if (actor.type === "app") return "Katori";
  return actor.name || "Agent";
}
