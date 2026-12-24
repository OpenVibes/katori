// Katori web app shell: auth, onboarding, top bar + mobile bottom bar, global photo drop, SSE stream, and shortcuts.

import { get, post, live, setApiHooks } from "./api.js";
import { h, btn, icon, clear, menu, $, debounce } from "./ui.js";
import { state, loadBasics, setOnline, emit } from "./state.js";
import { todayPage } from "./today.js";
import { mealPage } from "./meal.js";
import { weekPage } from "./week.js";
import { foodsPage, foodDetailPage } from "./foods.js";
import { profilePage, onboardingPage } from "./profile.js";
import { settingsPage } from "./settings.js";
import { openAddMeal } from "./add_meal.js";
import { openPalette } from "./palette.js";

const appRoot = document.getElementById("app");
const NAV_ITEMS = [
  ["today", "Today", "today"],
  ["week", "Week", "week"],
  ["foods", "Foods", "foods"],
];

let cleanup = null;
let routeTurn = 0;
let booting = null;

export function go(hash) {
  if (location.hash !== hash) location.hash = hash;
  else route();
}

setApiHooks({
  authLost: () => {
    state.me = null;
    live.stop();
    if (!location.hash.startsWith("#/login")) location.hash = "#/login";
  },
  reachable: (ok) => setOnline(ok),
});

async function authPage() {
  cleanup?.();
  cleanup = null;
  live.stop();

  let needsOwner = false;
  try {
    const st = await get("/auth/state");
    needsOwner = Boolean(st.needs_owner);
  } catch {
    needsOwner = false;
  }

  const nameInp = h("input.input", { type: "text", autocomplete: "name", placeholder: "Your name" });
  const emailInp = h("input.input", { type: "email", autocomplete: "username", required: true, placeholder: "you@example.com" });
  const passInp = h("input.input", {
    type: "password",
    autocomplete: needsOwner ? "new-password" : "current-password",
    required: true,
    minlength: 10,
    placeholder: needsOwner ? "At least 10 characters" : "Password",
  });
  const errEl = h("p.err-text", { role: "alert" });
  const submitBtn = h("button.btn.primary.wide", { type: "submit" }, needsOwner ? "Make account" : "Sign in");

  const form = h("form.stack", {
    onsubmit: async (e) => {
      e.preventDefault();
      errEl.textContent = "";
      if (needsOwner && passInp.value.length < 10) {
        errEl.textContent = "At least 10 characters.";
        return;
      }
      submitBtn.disabled = true;
      try {
        const body = needsOwner
          ? { email: emailInp.value.trim(), password: passInp.value, name: nameInp.value.trim(), client: "web" }
          : { email: emailInp.value.trim(), password: passInp.value, client: "web" };
        await post(needsOwner ? "/auth/register" : "/auth/login", body);
        state.me = null;
        location.hash = "#/today";
        route();
      } catch (err) {
        errEl.textContent = err.status === 401 ? "Email or password is wrong." : err.message;
      } finally {
        submitBtn.disabled = false;
      }
    },
  },
    needsOwner ? h("label.field", h("span", "Name"), nameInp) : null,
    h("label.field", h("span", "Email"), emailInp),
    h("label.field", h("span", "Password"), passInp),
    needsOwner ? h("p.hint", "At least 10 characters.") : null,
    errEl,
    submitBtn,
  );

  clear(appRoot).append(
    h("div.auth-wrap",
      h("div.auth-card",
        h("div.auth-head",
          h("img", { src: "/app/icon.svg", alt: "" }),
          h("h1", needsOwner ? "Make your account" : "Sign in"),
          h("p", "Snap the plate, see what's left."),
        ),
        form,
      ),
    )
  );
  setTimeout(() => (needsOwner ? nameInp : emailInp).focus(), 20);
}

function buildShell() {
  const initial = ((state.me?.name || state.me?.email || "K")[0] || "K").toUpperCase();
  const avBtn = h("button.avatar-btn", {
    type: "button",
    "aria-label": "Account menu",
    title: state.me?.email || "Account",
    onclick: () => menu(avBtn, [
      { label: "Profile", icon: "user", fn: () => go("#/profile") },
      { label: "Settings", icon: "gear", fn: () => go("#/settings") },
      "-",
      {
        label: "Sign out",
        icon: "out",
        fn: async () => {
          await post("/auth/logout", {}).catch(() => {});
          state.me = null;
          live.stop();
          location.hash = "#/login";
        },
      },
    ]),
  }, initial);

  const addBtn = btn("Add meal", () => openAddMeal(), "primary sm", "plus");

  const topbar = h("header#topbar",
    h("div.topbar-in",
      h("a.brand-link", { href: "#/today" },
        h("img", { src: "/app/icon.svg", alt: "" }),
        h("span", "Katori"),
      ),
      h("nav.topnav", { "aria-label": "Main" }, NAV_ITEMS.map(([id, label]) =>
        h("a", { href: `#/${id}`, "data-nav": id }, label)
      )),
      h("div.top-actions", addBtn, avBtn),
    ),
  );

  const bottomNav = h("nav.bottomnav", { "aria-label": "Main" }, NAV_ITEMS.map(([id, label, ic]) =>
    h("a", { href: `#/${id}`, "data-nav": id }, icon(ic), h("span", label))
  ));

  clear(appRoot).append(
    h("div.shell", topbar, h("main#main"), bottomNav)
  );
}

async function boot() {
  if (booting) return booting;
  booting = (async () => {
    try {
      await loadBasics();
    } catch (err) {
      if (err.status === 401) {
        state.me = null;
        if (!location.hash.startsWith("#/login")) location.hash = "#/login";
        else await authPage();
        return;
      }
      clear(appRoot).append(
        h("div.auth-wrap",
          h("div.auth-card.stack",
            h("h1", { style: { margin: 0, fontSize: "22px" } }, "Can't reach the server"),
            h("p.hint", err.message),
            btn("Try again", () => location.reload(), "primary"),
          )
        )
      );
      return;
    }
    buildShell();
    live.start();
    route();
  })().finally(() => { booting = null; });
  return booting;
}

async function route() {
  const rawHash = location.hash.replace(/^#/, "") || "/today";
  const [pathPart, queryPart = ""] = rawHash.split("?");
  if (pathPart === "/login") return authPage();
  if (!state.me || !$("#main")) return boot();

  // First start onboarding when note_seen is false
  if (state.settings && state.settings.note_seen === false && pathPart !== "/onboarding") {
    location.hash = "#/onboarding";
    return;
  }

  document.querySelector(".popup-menu")?.remove();
  const mine = ++routeTurn;
  cleanup?.();
  cleanup = null;

  const parts = pathPart.split("/").filter(Boolean);
  const view = parts[0] || "today";
  const arg = parts[1] ? decodeURIComponent(parts[1]) : "";
  const params = new URLSearchParams(queryPart);

  const activeNav = view === "meal" ? "today" : view;
  document.querySelectorAll("[data-nav]").forEach((a) => {
    a.classList.toggle("on", a.dataset.nav === activeNav);
    if (a.dataset.nav === activeNav) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });

  const main = $("#main");
  try {
    let teardown = null;
    if (view === "today") teardown = await todayPage(main, arg, go);
    else if (view === "meal" && arg) teardown = await mealPage(main, arg, go, { focusAdd: params.get("add") === "1" });
    else if (view === "week") teardown = await weekPage(main, go);
    else if (view === "foods" && arg) teardown = await foodDetailPage(main, arg, go);
    else if (view === "foods") teardown = await foodsPage(main, go);
    else if (view === "profile") teardown = await profilePage(main, go);
    else if (view === "onboarding") teardown = await onboardingPage(main, go);
    else if (view === "settings") teardown = await settingsPage(main, go);
    else {
      clear(main).append(
        h("div.empty-box",
          h("strong", "Nothing here."),
          btn("Back to Today", () => go("#/today"), "primary"),
        )
      );
    }
    if (mine === routeTurn) cleanup = typeof teardown === "function" ? teardown : null;
    else teardown?.();
  } catch (err) {
    if (err.status === 401) return;
    console.error(err);
    clear(main).append(
      h("div.empty-box",
        h("strong", "Something went wrong."),
        h("p", err.message),
        btn("Try again", () => route(), "primary"),
      )
    );
  }
}

// ---- Live stream handlers
const onStreamEvent = debounce((ev) => {
  if (ev.seq) state.seq = Math.max(state.seq, ev.seq);
  emit(ev.type || "refresh", ev);
}, 120);

live.on("meal", onStreamEvent);
live.on("day", onStreamEvent);
live.on("foods", onStreamEvent);
live.on("profile", onStreamEvent);
live.on("settings", onStreamEvent);
live.on("disconnected", () => setOnline(false));
live.on("reconnected", async () => {
  setOnline(true);
  await loadBasics().catch(() => {});
  emit("refresh");
});

window.addEventListener("offline", () => setOnline(false));
window.addEventListener("online", () => { setOnline(true); emit("refresh"); });

// ---- Global drag-and-drop photo anywhere on any authenticated page (PRODUCT.md)
let dragDepth = 0;
let dropOverlay = null;
function hideOverlay() {
  dragDepth = 0;
  dropOverlay?.remove();
  dropOverlay = null;
}

window.addEventListener("dragenter", (e) => {
  if (!state.me || !e.dataTransfer?.types?.includes("Files")) return;
  dragDepth++;
  if (!dropOverlay) {
    dropOverlay = h("div.drop-overlay", h("div.drop-overlay-box", "Drop a photo of your plate to add a meal"));
    document.body.append(dropOverlay);
  }
});
window.addEventListener("dragover", (e) => {
  if (!state.me || !e.dataTransfer?.types?.includes("Files")) return;
  e.preventDefault();
});
window.addEventListener("dragleave", () => {
  if (!dropOverlay) return;
  dragDepth = Math.max(0, dragDepth - 1);
  if (dragDepth === 0) hideOverlay();
});
window.addEventListener("drop", (e) => {
  if (!state.me || !e.dataTransfer?.files?.length) return;
  e.preventDefault();
  hideOverlay();
  const file = e.dataTransfer.files[0];
  if (file) openAddMeal({ initialFile: file });
});

// ---- Global keyboard shortcuts (PRODUCT.md: A add meal, Cmd+K / Ctrl+K jump)
window.addEventListener("keydown", (e) => {
  if (!state.me) return;
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    if (!document.querySelector("dialog[open]")) openPalette(go);
    return;
  }
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.target.closest?.("input,textarea,select,[contenteditable]") || document.querySelector("dialog[open]")) return;
  if (e.key.toLowerCase() === "a") {
    e.preventDefault();
    openAddMeal();
  }
});

window.addEventListener("hashchange", route);
route();
