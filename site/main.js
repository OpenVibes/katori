// Katori's page. This file starts everything: the plate, the story (or the still page), the bowls, the talk with an agent.
import { startPlate } from "./plate.js";
import { startBowls } from "./bowls.js";

const root = document.documentElement, $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
const calm = matchMedia("(prefers-reduced-motion: reduce)");
let story = null;

// ------------------------------------------------------------------ copy buttons
async function copy(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch { /* plain http has no clipboard API */ }
  const t = Object.assign(document.createElement("textarea"), { value: text }); t.style.cssText = "position:fixed;opacity:0";
  document.body.append(t); t.select(); const ok = document.execCommand("copy"); t.remove(); return ok;
}
for (const b of $$(".copy")) b.addEventListener("click", async () => {
  const pre = b.previousElementSibling, ok = await copy(pre.textContent); b.textContent = ok ? "Copied" : "Select it";
  if (!ok) getSelection().selectAllChildren(pre);
  clearTimeout(b.timer); b.timer = setTimeout(() => { b.textContent = "Copy"; }, 1800);
});

// ------------------------------------------------------------------ two switches: who looks, and what an agent says
function choose(name, then) {
  const all = $$(`[data-${name}]`).filter((b) => b.tagName === "BUTTON");
  const set = (value) => { all.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset[name] === value))); then(value); };
  all.forEach((b) => b.addEventListener("click", () => set(b.dataset[name])));
  return set;
}
choose("who", (v) => { $$("[data-who-text]").forEach((p) => { p.hidden = p.dataset.whoText !== v; }); story?.who(v === "local"); })("local");
choose("say", (v) => { $$("[data-said]").forEach((p) => { p.hidden = p.dataset.said !== v; }); $$("[data-reply]").forEach((p) => { p.hidden = p.dataset.reply !== v; }); });

startPlate({ next: () => story?.next() });
startBowls();

// ------------------------------------------------------------------ the top bar, and jumps
const nav = $(".nav"), theme = $("meta[name=theme-color]"), light = $(".film"), last = $(".end");
let lastY = scrollY;
function onScroll() {
  const y = scrollY, dark = light.getBoundingClientRect().top > 40 || last.getBoundingClientRect().top < 40;
  if (Math.abs(y - lastY) > 6) { nav.classList.toggle("away", y > lastY && y > innerHeight * 0.3); lastY = y; }
  const at = dark ? "dark" : "light"; if (root.dataset.at !== at) { root.dataset.at = at; theme.content = dark ? "#131718" : "#eef1f0"; }
  nav.classList.toggle("over", !dark);
  story?.scroll(y);
}
addEventListener("scroll", onScroll, { passive: true });
function jump(id, smooth = true) {
  const where = id === "top" ? 0 : story?.places[id], behavior = smooth && !calm.matches ? "smooth" : "instant";
  if (where !== undefined) scrollTo({ top: where, behavior }); else document.getElementById(id)?.scrollIntoView({ behavior });
}
document.addEventListener("click", (e) => {
  const a = e.target.closest('a[href^="#"]'); if (!a) return;
  e.preventDefault(); const id = a.getAttribute("href").slice(1);
  history.replaceState(null, "", id === "top" ? location.pathname : `#${id}`); jump(id);
  if (a.classList.contains("skip")) $("video").focus({ preventScroll: true });
});

if (root.classList.contains("live")) {
  const { startStory } = await import("./story.js");
  story = await startStory(async (part) => {
    story = null; (await import("./still.js")).startStill(); if (part) document.getElementById(part).scrollIntoView({ behavior: "instant" });
  }).catch((err) => { console.warn("3D is off:", err); root.classList.remove("live", "ready"); return null; });
}
if (!story) (await import("./still.js")).startStill();
onScroll();
if (location.hash.length > 1) { const id = location.hash.slice(1); if (!id.startsWith("bowl-")) jump(id, false); }
