// Eight small bowls. The one you press grows into its details, from where it stands, and folds back into its place.
const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
const calm = matchMedia("(prefers-reduced-motion: reduce)");

/** A spring as a CSS easing: `bounce` 0 settles without going past the end. */
function spring(bounce, points = 40) {
  const z = 1 - bounce, w = 9.2 / z, d = w * Math.sqrt(1 - Math.min(0.9999, z) ** 2);
  return `linear(${Array.from({ length: points + 1 }, (_, i) => { const t = i / points; return (i === points ? 1 : 1 - Math.exp(-z * w * t) * (Math.cos(d * t) + ((z * w) / d) * Math.sin(d * t))).toFixed(4); }).join(",")})`;
}

export function startBowls() {
  const sheet = $(".sheet"), cover = $(".cover", sheet), inside = $(".inside", sheet), title = $("#sheet-title"), body = $(".body", sheet), bowls = $$(".bowl"), shelf = $(".shelf");
  if (!sheet.showModal) return;
  const open = spring(0.18), shut = spring(0);
  let now = -1, running = [];

  const steel = (i) => $(".steel", bowls[i]);
  /** The bowl's circle, as a cut-out of the sheet. */
  function hole(i) {
    const s = sheet.getBoundingClientRect(), b = steel(i).getBoundingClientRect(), x = b.left + b.width / 2, y = b.top + b.height / 2, tx = x - (s.left + s.width / 2), ty = y - (s.top + s.height / 2);
    return { transform: `translate(${tx}px, ${ty}px)`, clipPath: `inset(${(s.height - b.height) / 2}px ${(s.width - b.width) / 2}px round ${b.width / 2}px)` };
  }
  const OPEN = { transform: "none", clipPath: "inset(0px 0px round 18px)" };
  const stop = () => { running.forEach((a) => a.cancel()); running = []; };

  function fill(i) {
    const b = bowls[i], detail = $(".detail", b);
    title.textContent = $("b", b).textContent; body.replaceChildren(...[...detail.children].map((c) => c.cloneNode(true)));
    body.querySelectorAll("img").forEach((im) => { im.loading = "eager"; });
    const bowl = steel(i).cloneNode(true); bowl.style.width = `${steel(i).offsetWidth}px`; cover.replaceChildren(bowl); now = i;
    history.replaceState(null, "", `#${b.id}`);
  }
  function enter(i) {
    const from = { transform: getComputedStyle(sheet).transform, clipPath: getComputedStyle(sheet).clipPath }, midway = sheet.open && running.length > 0;
    stop(); fill(i); if (!sheet.open) sheet.showModal(); sheet.classList.remove("closing"); shelf.style.setProperty("--n", i); bowls.forEach((b, k) => b.classList.toggle("gone", k === i));
    title.focus({ preventScroll: true });
    if (calm.matches) return;
    push(i);
    running = [
      sheet.animate([midway ? from : hole(i), OPEN], { duration: 720, easing: open }),
      cover.animate([{ opacity: 1 }, { opacity: 1, offset: 0.16 }, { opacity: 0 }], { duration: 420, easing: "ease-out", fill: "both" }),
      ...[title, ...$$(".words > p, .words li", body)].map((el, k) => el.animate([{ opacity: 0, transform: "translateY(14px)" }, { opacity: 1, transform: "none" }], { duration: 420, delay: 130 + k * 32, easing: "cubic-bezier(.2,.8,.2,1)", fill: "backwards" })),
      ...$$(".pics img", body).map((el, k) => el.animate([{ opacity: 0, transform: `translateY(${40 + k * 40}px) rotate(${k ? 5 : -2}deg)` }, { opacity: 1, transform: "none" }], { duration: 640, delay: 140 + k * 70, easing: "cubic-bezier(.16,1,.3,1)", fill: "backwards" })),
    ];
    running[0].onfinish = () => { running = []; };
  }
  /** The neighbours make room, the near ones more. */
  function push(i) {
    const o = steel(i).getBoundingClientRect(), dim = shelf.getBoundingClientRect().width;
    bowls.forEach((b, k) => { if (k === i) { b.style.translate = ""; return; } const r = steel(k).getBoundingClientRect(), dx = r.left - o.left, dy = r.top - o.top, d = Math.hypot(dx, dy) || 1, f = 34 * Math.exp((-d / dim) * 2.2); b.style.translate = `${(dx / d) * f}px ${(dy / d) * f}px`; });
  }
  function leave() {
    if (!sheet.open || sheet.classList.contains("closing")) return;
    const i = now, back = () => { sheet.close(); sheet.classList.remove("closing"); stop(); bowls[i].classList.remove("gone"); $(".open", bowls[i]).focus({ preventScroll: true }); };
    history.replaceState(null, "", location.pathname + location.search); bowls.forEach((b) => { b.style.translate = ""; });
    if (calm.matches) { back(); return; }
    const from = { transform: getComputedStyle(sheet).transform, clipPath: getComputedStyle(sheet).clipPath };
    stop(); sheet.classList.add("closing");
    const r = steel(i).getBoundingClientRect(); if (r.bottom < 0 || r.top > innerHeight) steel(i).scrollIntoView({ block: "center", behavior: "instant" });
    running = [sheet.animate([from.clipPath === "none" ? OPEN : from, hole(i)], { duration: 420, easing: shut, fill: "forwards" }), cover.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 150, fill: "forwards" })];
    running[0].onfinish = back;
  }
  function turn(d) {
    const old = now, i = (now + d + bowls.length) % bowls.length; stop(); fill(i); bowls.forEach((b, k) => b.classList.toggle("gone", k === i)); bowls[old].style.translate = "";
    if (!calm.matches) running = [title, ...body.children].map((el) => el.animate([{ opacity: 0, transform: `translateX(${d * 44}px)` }, { opacity: 1, transform: "none" }], { duration: 380, easing: "cubic-bezier(.2,.8,.2,1)" }));
    inside.scrollTop = 0;
  }
  bowls.forEach((b, i) => $(".open", b).addEventListener("click", () => enter(i)));
  $("[data-close]").addEventListener("click", leave); $("[data-prev]").addEventListener("click", () => turn(-1)); $("[data-following]").addEventListener("click", () => turn(1));
  sheet.addEventListener("cancel", (e) => { e.preventDefault(); leave(); });
  sheet.addEventListener("click", (e) => { if (e.target === sheet) leave(); });
  sheet.addEventListener("keydown", (e) => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (d) { e.preventDefault(); turn(d); } });
  const asked = bowls.findIndex((b) => `#${b.id}` === location.hash);
  if (asked >= 0) requestAnimationFrame(() => { bowls[asked].scrollIntoView({ block: "center", behavior: "instant" }); setTimeout(() => enter(asked), 500); });
}
