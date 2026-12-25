// What is on the plate, and every number that follows from it. The sums are done the way Katori's server does them.
import { FOODS, NUTRIENTS, TARGET } from "./data.js";

const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
const NAMES = { roti: "Roti", dal: "Dal tadka", palak: "Palak paneer", curd: "Curd", rice: "Rice" };
const KEYS = NUTRIENTS.map(([k]) => k), P = KEYS.indexOf("protein_g"), K = KEYS.indexOf("kcal");
const USUAL = FOODS.roti.grams, MIN = 20, MAX = 60;

/** Rounded half up, without ".0". */
const tidy = (v, d = 1) => String(+(Math.round((v + 1e-9) * 10 ** d) / 10 ** d).toFixed(d));

export const plate = { roti: 2, dal: true, palak: true, curd: false, rice: false, weight: USUAL };
const listeners = [];
export const onPlate = (f) => { listeners.push(f); };

/** The plate as it is photographed: everything on it, and the rotis the visitor chose. */
export const lunch = () => ({ ...plate, roti: Math.max(1, plate.roti), dal: true, palak: true, curd: true, rice: true });
const grams = (p, id) => (id === "roti" ? p.roti * p.weight : p[id] ? FOODS[id].grams : 0);
function sum(p, n) {
  let total = 0; const parts = [], open = [];
  for (const id in FOODS) {
    const g = grams(p, id); if (!g) continue;
    const v = FOODS[id].per100[n], partly = FOODS[id].partly.includes(KEYS[n]);
    if (v !== null) total += (v * g) / 100;
    if (partly) open.push(id);
    parts.push([id, v === null ? null : (v * g) / 100, partly]);
  }
  return { total, parts, open };
}
export const share = (p) => sum(p, P).total / TARGET.protein_g;
const left = (p) => Math.max(0, TARGET.protein_g - sum(p, P).total);

// ------------------------------------------------------------------ the hero
/** The big number runs to its new value while the ring does; what is read aloud changes once. */
let shown = null, run = 0;
function count(el, to) {
  cancelAnimationFrame(run); const from = shown ?? to, begin = performance.now(), last = matchMedia("(prefers-reduced-motion: reduce)").matches || from === to ? 1 : 620;
  const tick = (now) => { const t = Math.min(1, Math.max(0, now - begin) / last), v = from + (to - from) * (1 - (1 - t) ** 3); shown = v; el.textContent = `${Math.round(v)} g`; if (t < 1) run = requestAnimationFrame(tick); };
  if (last === 1) { shown = to; el.textContent = `${to} g`; } else run = requestAnimationFrame(tick);
}
function hero() {
  const g = +tidy(left(plate), 0); $("[data-left-say]").textContent = `${g} g`; count($("[data-left]"), g);
  $("[data-rotis]").textContent = plate.roti;
  $("[data-less]").disabled = plate.roti === 0; $("[data-more]").disabled = plate.roti === 4;
  $('[data-protein="roti"]').textContent = `${tidy((FOODS.roti.per100[P] * plate.weight) / 100)} g`;
  $$("button.food").forEach((b) => b.setAttribute("aria-pressed", String(!!plate[b.dataset.food])));
}
export function toggle(id) { if (id === "roti") plate.roti = plate.roti < 4 ? plate.roti + 1 : 0; else plate[id] = !plate[id]; change(); }

// ------------------------------------------------------------------ the scale
const own = () => plate.weight !== USUAL;
let known = false;                                    // the next lunch has come, and it knew
function scale() {
  const l = lunch(), g = l.roti * l.weight, many = `${l.roti} ${l.roti === 1 ? "piece" : "pieces"} · ${tidy(g)} g`, protein = (FOODS.roti.per100[P] * g) / 100;
  $("[data-grams]").textContent = `${plate.weight} g`;
  $("[data-lighter]").disabled = plate.weight <= MIN; $("[data-heavier]").disabled = plate.weight >= MAX;
  $("[data-scale-sum]").textContent = `${many} · ${tidy(protein)} g protein`; $("[data-roti-line]").textContent = many;
  const sure = own() ? '<i class="tick"></i>your weight' : '<i class="dot"></i>not sure';
  for (const el of $$("[data-scale-sure], [data-roti-sure]")) if (el.innerHTML !== sure) el.innerHTML = sure;
  $("[data-learned]").textContent = !own() ? "Is yours thicker? Say so." : known ? `The next lunch knows: a roti here is ${plate.weight} g.` : `From now on your roti is ${plate.weight} g.`;
  $(".after").classList.toggle("on", own());
}
export const weigh = (g) => { plate.weight = Math.min(MAX, Math.max(MIN, g)); known = false; change(); };

// ------------------------------------------------------------------ the twelve
let picked = KEYS.indexOf("iron_mg");
function twelve() {
  const l = lunch();
  $$("[data-n]").forEach((li, i) => {
    const [, , unit, d] = NUTRIENTS[i], { total, open } = sum(l, i), b = $("b", li);
    b.innerHTML = `${open.length ? "<i>at least</i> " : ""}${tidy(total, d)} ${unit}`;
    li.classList.toggle("partly", open.length > 0); $("button", li).setAttribute("aria-pressed", String(i === picked));
  });
  const [key, name, unit, d] = NUTRIENTS[picked], { total, parts, open } = sum(l, picked);
  $("[data-hub-name]").textContent = open.length ? `${name}, at least` : name; $("[data-hub]").textContent = `${tidy(total, d)} ${unit}`;
  const word = (s) => (key === "kcal" || /^[A-Z]\d/.test(s) ? s : s.toLowerCase().replace("vitamin d", "vitamin D"));
  const known_ = parts.filter(([, v]) => v !== null && +tidy(v, d) > 0).sort((a, b) => b[1] - a[1]).slice(0, 3).map(([id, v, partly]) => `${NAMES[id]} ${tidy(v, d)}${partly ? " or more" : ""}`);
  $("[data-behind]").textContent = `${name}: ${known_.join(", ") || "nothing to speak of"}.${open.length ? ` Not fully known in ${open.map((id) => NAMES[id].toLowerCase()).join(" and ")}.` : ` Every food on the plate has a ${word(name)} value.`}`;
  $("[data-iron]").textContent = `${tidy(sum(l, KEYS.indexOf("iron_mg")).total)} mg`;
  $("[data-left-lunch]").textContent = `${tidy(left(l), 0)} g`; $("[data-kcal-lunch]").textContent = `and ${tidy(Math.max(0, TARGET.kcal - sum(l, K).total), 0)} kcal`;
}

function change() { hero(); scale(); twelve(); for (const f of listeners) f(); }

export function startPlate({ next }) {
  $$("button.food").forEach((b) => b.addEventListener("click", () => toggle(b.dataset.food)));
  $("[data-less]").addEventListener("click", () => { plate.roti = Math.max(0, plate.roti - 1); change(); });
  $("[data-more]").addEventListener("click", () => { plate.roti = Math.min(4, plate.roti + 1); change(); });
  $("[data-lighter]").addEventListener("click", () => weigh(plate.weight - 5));
  $("[data-heavier]").addEventListener("click", () => weigh(plate.weight + 5));
  $("[data-forget]").addEventListener("click", () => { weigh(USUAL); $("[data-heavier]").focus({ preventScroll: true }); });
  $("[data-next]").addEventListener("click", () => { known = true; scale(); next(); });
  $$("[data-n] button").forEach((b, i) => b.addEventListener("click", () => { picked = i; twelve(); }));
  change();
}
