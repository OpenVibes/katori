// Joins the page and the scene: the scroll position goes in, words, labels and switches come out.
import { lunch, onPlate, plate, share, toggle } from "./plate.js";

const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const ramp = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
// when each text is there: it comes, stays, goes (in rests of the story)
const WHEN = { snap: [0.6, 0.85, 1.4, 1.52], apart: [1.68, 1.9, 2.35, 2.55], weigh: [2.66, 2.88, 3.3, 3.48], dial: [3.6, 3.85, 4.3, 4.46], lid: [4.62, 4.85, 5.4, 5.56], rest: [5.82, 6.05, 90, 99] };
const REST = { top: 0, snap: 1.02, apart: 2.1, weigh: 3.06, dial: 4.06, lid: 5.1, rest: 6.15 };
const LENGTH = 6.45, SCREENS = 7.1;          // the story in its own measure, and in screens of scrolling

/** `lost` is called when the graphics card takes the picture away: the page goes on as the still one. */
export async function startStory(lost) {
  const story = $(".story"), stage = $(".stage"), hero = $(".hero"), canvas = $("#scene"), root = document.documentElement, end = $(".end-stage");
  const steps = Object.keys(WHEN).map((id) => [document.getElementById(id), ...WHEN[id]]), tags = $$("[data-tag]"), dial = $$("[data-n]"), hub = $(".hub");
  const { createScene } = await import("./scene/scene.js");
  const small = Math.min(screen.width, screen.height) < 700;
  const scene = createScene({ canvas, small, dpr: Math.min(devicePixelRatio || 1, small ? 1.75 : 2) });
  let screenH = 1, top = 0, layout = "wide", at = "story", full = false, local = true;

  function measure() {
    const w = stage.clientWidth, h = stage.clientHeight, s = stage.getBoundingClientRect(), keep = hero.style.transform;
    screenH = h; top = story.offsetTop; layout = h < 520 && w > h ? "low" : w / h < 0.95 || w < 700 ? "tall" : "wide"; root.dataset.layout = layout;
    if (at === "end") { const e = end.getBoundingClientRect(); scene.resize(e.width, e.height, "end", [0.02, 0.03, 0.98, 0.97]); return; }
    hero.style.transform = "none";
    const head = $("h1").getBoundingClientRect(), wide = Math.max($("h1 span").getBoundingClientRect().right, $(".foods").getBoundingClientRect().right);
    hero.style.transform = keep;
    scene.resize(w, h, layout, layout === "tall" ? [0.01, 52 / h, 0.99, (head.top - s.top) / h - 0.004] : [Math.min(0.62, (wide - s.left) / w + 0.012), 0.075, 0.985, 0.985]);
  }

  const serve = (jump) => { const p = full ? lunch() : plate; scene.serve(p, plate.weight / 35, share(p), jump); };
  const show = (el, o, y) => { el.style.opacity = o.toFixed(3); el.style.transform = `translateY(${y.toFixed(1)}px)`; };
  const p = { x: 0, y: 0 };
  scene.onFrame = (u) => {
    if (at !== "story") return;
    const leave = ramp(0.12, 0.5, u); show(hero, 1 - leave, -u * screenH * 0.3); hero.classList.toggle("here", leave < 0.4);
    if (full !== u > 0.14) { full = u > 0.14; serve(); }               // for the photo the plate is full
    for (const [el, a, b, c, d] of steps) { const i = ramp(a, b, u), o = ramp(c, d, u); show(el, i * (1 - o), (1 - i) * 56 - o * 56); el.classList.toggle("here", i * (1 - o) > 0.6); }
    const lit = ramp(1.86, 2.05, u) * (1 - ramp(2.32, 2.45, u));
    tags.forEach((t, i) => { const o = clamp(lit * 1.6 - i * 0.12); t.style.opacity = o.toFixed(3); if (o > 0) { scene.spot(t.dataset.tag, p); t.style.transform = `translate(${Math.round(p.x)}px, ${Math.round(p.y)}px) translateX(-50%)`; } });
    const on = ramp(3.7, 3.9, u) * (1 - ramp(4.26, 4.4, u)); hub.style.opacity = on.toFixed(3);
    if (on > 0) { dial.forEach((d, i) => { scene.dial(i / 12, 2.08, p); d.style.opacity = clamp(on * 1.7 - i * 0.05).toFixed(3); d.style.transform = `translate(${Math.round(p.x)}px, ${Math.round(p.y)}px) translate(-50%, -50%)`; }); scene.dial(0, 0, p); hub.style.transform = `translate(${Math.round(p.x)}px, ${Math.round(p.y)}px) translate(-50%, -50%)`; }
  };
  onPlate(() => serve());

  // ------------------------------------------------------------------ the plate itself can be touched
  const spot = (e) => { const s = canvas.getBoundingClientRect(); return [e.clientX - s.left, e.clientY - s.top, e.clientY < s.bottom && e.clientY > s.top]; };
  addEventListener("pointermove", (e) => {
    if (e.pointerType === "touch") return; const [x, y, inside] = spot(e); scene.pointer(x, y, inside);
    if (at === "story" && hero.classList.contains("here")) stage.style.cursor = scene.hover(e.target.closest("a, button, .try") ? null : x, y) ? "pointer" : ""; else if (stage.style.cursor) stage.style.cursor = "";
  }, { passive: true });
  root.addEventListener("pointerleave", () => { scene.pointer(0, 0, false); scene.hover(null); });
  stage.addEventListener("click", (e) => { if (!hero.classList.contains("here") || e.target.closest("a, button, .try")) return; const [x, y] = spot(e), id = scene.pick(x, y); if (id) toggle(id); });

  // the keyboard walks through the story too: what gets the focus is scrolled to
  stage.addEventListener("focusin", (e) => {
    const part = e.target.closest(".step, .hero"); if (at === "dead" || !part || part.classList.contains("here")) return;
    scrollTo({ top: part === hero ? 0 : api.places[part.id], behavior: "smooth" });
  });

  // ------------------------------------------------------------------ one canvas, two places: the story and the last picture
  const place = (y) => clamp(((y - top) / screenH) * (LENGTH / SCREENS), 0, LENGTH);
  const seen = new Map();
  function move(to) {
    if (at === to) return; at = to; root.dataset.canvas = to;
    if (to === "end") { end.append(canvas); full = true; serve(true); measure(); scene.scroll(9, true); } else { stage.prepend(canvas); measure(); scene.scroll(place(scrollY), true); full = place(scrollY) > 0.14; serve(true); }
  }
  const run = () => { if (at === "dead") return; if (seen.get(story)) move("story"); else if (seen.get(end)) move("end"); if ((seen.get(story) || seen.get(end)) && !document.hidden) scene.start(); else scene.stop(); };
  const watch = new IntersectionObserver((list) => { for (const e of list) seen.set(e.target, e.isIntersecting); run(); }, { rootMargin: "80px" });
  canvas.addEventListener("webglcontextlost", () => {
    const where = place(scrollY), near = Object.entries(REST).filter(([, u]) => u <= where + 0.5).pop()[0], after = seen.get(story) && near !== "top" ? near : null;
    at = "dead"; watch.disconnect(); size.disconnect(); scene.stop(); canvas.remove();
    for (const el of [hero, hub, ...tags, ...dial, ...steps.map((s) => s[0])]) el.removeAttribute("style");
    root.classList.remove("live", "ready"); lost(after);
  });
  watch.observe(story); watch.observe(end); document.addEventListener("visibilitychange", run);

  measure(); scene.serve({ roti: 0 }, 1, 0, true); scene.scroll(place(scrollY), true); scene.draw(0);
  const size = new ResizeObserver(() => { measure(); if (at === "story") scene.scroll(place(scrollY)); }); size.observe(stage);
  await new Promise((r) => requestAnimationFrame(r));
  root.classList.add("ready"); setTimeout(() => serve(), 240);        // the first two foods land while the picture fades in

  const api = {
    scroll(y) { if (at === "story") scene.scroll(place(y)); },
    who(isLocal) { local = isLocal; scene.lid(local); },
    /** Clear the rotis away and bring new ones. */
    next() { const l = lunch(); scene.serve({ ...l, roti: 0 }, plate.weight / 35, share(l)); setTimeout(() => serve(), 620); },
    get places() { return Object.fromEntries(Object.entries(REST).map(([k, v]) => [k, top + v * (SCREENS / LENGTH) * screenH])); },
  };
  return api;
}
