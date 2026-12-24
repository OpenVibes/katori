// Safe DOM helpers, stroke icons, native <dialog> sheets/modals, menus, and one-at-a-time toasts.
// Never inserts external strings as HTML: all text goes through text nodes.

export function h(tag, attrs, ...kids) {
  const [head, ...cls] = tag.split(".");
  const [name, id] = head.split("#");
  const el = document.createElement(name || "div");
  if (id) el.id = id;
  if (cls.length) el.className = cls.join(" ");
  if (attrs && (typeof attrs !== "object" || attrs instanceof Node || Array.isArray(attrs))) {
    kids.unshift(attrs);
    attrs = null;
  }
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) {
      el.addEventListener(k.slice(2).toLowerCase(), v);
    } else if (k === "class") {
      el.className += (el.className ? " " : "") + v;
    } else if (k === "style" && typeof v === "object") {
      for (const [prop, val] of Object.entries(v)) {
        if (prop.startsWith("--")) el.style.setProperty(prop, val);
        else el.style[prop] = val;
      }
    } else if (k in el && typeof v !== "string" && k !== "list" && k !== "form") {
      el[k] = v;
    } else {
      el.setAttribute(k, v === true ? "" : String(v));
    }
  }
  appendKids(el, kids);
  return el;
}

function appendKids(el, kids) {
  for (const k of kids) {
    if (k === null || k === undefined || k === false) continue;
    if (Array.isArray(k)) appendKids(el, k);
    else el.append(k instanceof Node ? k : document.createTextNode(String(k)));
  }
}

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
export const clear = (el) => {
  while (el.firstChild) el.firstChild.remove();
  return el;
};

export function setChildren(el, ...kids) {
  clear(el);
  appendKids(el, kids);
  return el;
}

// Static SVG icon definitions built via createElementNS (never interpolated strings).
const ICON_SHAPES = {
  plus: [["path", { d: "M12 5v14M5 12h14" }]],
  minus: [["path", { d: "M5 12h14" }]],
  x: [["path", { d: "M6 6l12 12M18 6L6 18" }]],
  left: [["path", { d: "M15 5l-7 7 7 7" }]],
  right: [["path", { d: "M9 5l7 7-7 7" }]],
  down: [["path", { d: "M6 9l6 6 6-6" }]],
  check: [["path", { d: "M5 12.5l4.5 4.5L19 7.5" }]],
  more: [
    ["circle", { cx: "5", cy: "12", r: "1.5", fill: "currentColor", stroke: "none" }],
    ["circle", { cx: "12", cy: "12", r: "1.5", fill: "currentColor", stroke: "none" }],
    ["circle", { cx: "19", cy: "12", r: "1.5", fill: "currentColor", stroke: "none" }],
  ],
  search: [
    ["circle", { cx: "11", cy: "11", r: "6.5" }],
    ["path", { d: "M20 20l-4-4" }],
  ],
  camera: [
    ["path", { d: "M4 8.5A2.5 2.5 0 0 1 6.5 6h2l1.4-2h4.2l1.4 2h2A2.5 2.5 0 0 1 20 8.5v9A2.5 2.5 0 0 1 17.5 20h-11A2.5 2.5 0 0 1 4 17.5z" }],
    ["circle", { cx: "12", cy: "13", r: "3.5" }],
  ],
  barcode: [
    ["path", { d: "M4 6v12M7 6v12M10 6v12M14 6v12M17 6v12M20 6v12" }],
  ],
  type: [
    ["path", { d: "M4 7V5h16v2M12 5v14M9 19h6" }],
  ],
  water: [
    ["path", { d: "M12 3.5c-3.5 4.6-6 7.5-6 10.7a6 6 0 0 0 12 0c0-3.2-2.5-6.1-6-10.7z" }],
  ],
  today: [
    ["circle", { cx: "12", cy: "12", r: "8" }],
    ["path", { d: "M12 7a5 5 0 1 1-5 5" }],
  ],
  week: [
    ["path", { d: "M5 18V11M10 18V6M15 18v-4M20 18V9" }],
  ],
  foods: [
    ["rect", { x: "4", y: "5", width: "16", height: "14", rx: "2" }],
    ["path", { d: "M8 10h8M8 14h5" }],
  ],
  trash: [
    ["path", { d: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13" }],
  ],
  undo: [
    ["path", { d: "M9 14L4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3" }],
  ],
  refresh: [
    ["path", { d: "M20 12a8 8 0 1 1-2.3-5.7M20 4v4h-4" }],
  ],
  copy: [
    ["rect", { x: "8", y: "8", width: "12", height: "12", rx: "2" }],
    ["path", { d: "M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3" }],
  ],
  star: [
    ["path", { d: "M12 3.5l2.6 5.3 5.9.8-4.2 4.1 1 5.8-5.3-2.8-5.3 2.8 1-5.8-4.2-4.1 5.9-.8z" }],
  ],
  user: [
    ["circle", { cx: "12", cy: "8", r: "3.5" }],
    ["path", { d: "M5 20a7 7 0 0 1 14 0" }],
  ],
  gear: [
    ["circle", { cx: "12", cy: "12", r: "3" }],
    ["path", { d: "M12 2.5v2.5M12 19v2.5M4.5 4.5l1.8 1.8M17.7 17.7l1.8 1.8M2.5 12H5M19 12h2.5M4.5 19.5l1.8-1.8M17.7 6.3l1.8-1.8" }],
  ],
  cal: [
    ["rect", { x: "4", y: "5", width: "16", height: "15", rx: "2" }],
    ["path", { d: "M4 10h16M8 3v4M16 3v4" }],
  ],
  key: [
    ["circle", { cx: "8", cy: "15", r: "4" }],
    ["path", { d: "M11 12l9-9M17 6l3 3" }],
  ],
  out: [
    ["path", { d: "M10 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h5M15 8l4 4-4 4M19 12H9" }],
  ],
  swap: [
    ["path", { d: "M7 7h12l-3-3M17 17H5l3 3" }],
  ],
  upload: [
    ["path", { d: "M12 16V5M7 10l5-5 5 5M4 19h16" }],
  ],
  wifiOff: [
    ["path", { d: "M3 3l18 18M8.5 16.5a5 5 0 0 1 7 0M5 12.5a10 10 0 0 1 5.2-2.6M14.2 10.2A10 10 0 0 1 19 12.5M12 20h.01" }],
  ],
};

export function icon(name, cls = "") {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("width", "18");
  svg.setAttribute("height", "18");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.8");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  svg.setAttribute("aria-hidden", "true");
  if (cls) svg.setAttribute("class", cls);
  for (const [tag, attrs] of ICON_SHAPES[name] || []) {
    const node = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    svg.append(node);
  }
  return svg;
}

export const btn = (label, onclick, cls = "", ic = null) =>
  h("button.btn" + (cls ? "." + cls.trim().split(/\s+/).join(".") : ""), { type: "button", onclick }, ic ? icon(ic) : null, label);

export const ibtn = (ic, label, onclick, cls = "") =>
  h("button.iconbtn" + (cls ? "." + cls.trim().split(/\s+/).join(".") : ""), { type: "button", title: label, "aria-label": label, onclick }, icon(ic));

// ---- One toast at a time, 6 s default per PRODUCT.md
let toastTimer = null;
export function toast(msg, { bad = false, actions = [], ms = 6000 } = {}) {
  const root = document.getElementById("toasts");
  if (!root) return;
  clearTimeout(toastTimer);
  clear(root);

  const el = h(
    "div.toast" + (bad ? ".bad" : ""),
    h("span.toast-msg", msg),
    actions.length
      ? h("div.toast-acts", actions.map((a) =>
          h("button.btn.sm" + (a.cls ? "." + a.cls : ""), {
            type: "button",
            onclick: async () => {
              clearTimeout(toastTimer);
              el.remove();
              try { await a.fn(); } catch (err) { fail(err); }
            },
          }, a.label)
        ))
      : null,
  );
  root.append(el);
  toastTimer = setTimeout(() => { el.remove(); }, ms);
}

export function fail(err) {
  toast(err?.message || String(err), { bad: true });
}

// ---- Native <dialog> modal / sheet
export function dialog({ title, body, actions = [], wide = false, cls = "", onclose, initialFocus } = {}) {
  const prevFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  const closeBtn = ibtn("x", "Close", () => dlg.close(), "dlg-close");
  const head = title ? h("header.dlg-head", h("h2.dlg-title", title), closeBtn) : null;

  const foot = actions.length
    ? h("footer.dlg-foot", actions.map((a) => {
        const b = btn(a.label, async () => {
          if (!a.fn) { dlg.close(); return; }
          b.disabled = true;
          try {
            const keepOpen = (await a.fn(() => dlg.close())) === false;
            if (!keepOpen && dlg.open) dlg.close();
          } catch (err) {
            fail(err);
          } finally {
            b.disabled = false;
          }
        }, a.cls || "");
        if (a.type === "submit") b.type = "submit";
        return b;
      }))
    : null;

  const dlg = h(
    "dialog.dlg" + (wide ? ".wide" : "") + (cls ? "." + cls : ""),
    head,
    h("div.dlg-body", body),
    foot,
  );

  dlg.addEventListener("click", (e) => {
    if (e.target === dlg) dlg.close();
  });

  dlg.addEventListener("close", () => {
    dlg.remove();
    onclose?.();
    if (prevFocus && prevFocus.isConnected) prevFocus.focus();
  });

  document.body.append(dlg);
  dlg.showModal();

  const focusTarget = initialFocus?.() || dlg.querySelector("input:not([type=hidden]), textarea, select, .dlg-body button");
  if (focusTarget instanceof HTMLElement) focusTarget.focus();

  return {
    el: dlg,
    close: () => { if (dlg.open) dlg.close(); },
  };
}

export function confirmBox(title, text, okLabel = "Confirm", okCls = "danger") {
  return new Promise((resolve) => {
    let decided = false;
    dialog({
      title,
      body: h("p.dlg-copy", text),
      onclose: () => { if (!decided) resolve(false); },
      actions: [
        { label: "Cancel", fn: () => { decided = true; resolve(false); } },
        { label: okLabel, cls: okCls, fn: () => { decided = true; resolve(true); } },
      ],
    });
  });
}

// ---- Accessible popup menu anchored to a trigger button
export function menu(anchor, items) {
  document.querySelector(".popup-menu")?.remove();
  const prevFocus = anchor;
  const m = h("div.popup-menu", { role: "menu", tabindex: "-1" });
  const btns = [];

  const close = () => {
    m.remove();
    document.removeEventListener("mousedown", onOutside, true);
    document.removeEventListener("keydown", onKey, true);
    if (prevFocus instanceof HTMLElement && prevFocus.isConnected) prevFocus.focus();
  };

  for (const it of items) {
    if (it === "-") {
      m.append(h("hr.menu-sep"));
    } else {
      const b = h(
        "button.menu-item" + (it.danger ? ".danger" : ""),
        {
          type: "button",
          role: "menuitem",
          disabled: !!it.disabled,
          onclick: () => {
            m.remove();
            document.removeEventListener("mousedown", onOutside, true);
            document.removeEventListener("keydown", onKey, true);
            it.fn?.();
          },
        },
        it.icon ? icon(it.icon) : null,
        h("span.menu-lbl", it.label),
      );
      btns.push(b);
      m.append(b);
    }
  }

  document.body.append(m);
  const r = anchor.getBoundingClientRect();
  const w = m.offsetWidth;
  const hh = m.offsetHeight;
  const left = Math.max(8, Math.min(r.right - w, innerWidth - w - 8));
  const top = r.bottom + hh + 8 > innerHeight ? Math.max(8, r.top - hh - 4) : r.bottom + 6;
  m.style.left = `${left}px`;
  m.style.top = `${top}px`;

  const onOutside = (e) => {
    if (!m.contains(e.target) && !anchor.contains(e.target)) close();
  };
  const onKey = (e) => {
    if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); return; }
    const enabled = btns.filter((b) => !b.disabled);
    if (!enabled.length) return;
    const idx = enabled.indexOf(document.activeElement);
    if (e.key === "ArrowDown") {
      e.preventDefault();
      enabled[(idx + 1) % enabled.length].focus();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      enabled[(idx - 1 + enabled.length) % enabled.length].focus();
    }
  };
  setTimeout(() => {
    document.addEventListener("mousedown", onOutside, true);
    document.addEventListener("keydown", onKey, true);
    btns.find((b) => !b.disabled)?.focus();
  }, 0);
  return { close, el: m };
}

export function copy(text, what = "Copied") {
  navigator.clipboard?.writeText(text).then(
    () => toast(what),
    () => toast("Couldn't copy", { bad: true }),
  );
}

export function debounce(fn, ms) {
  let timer;
  const wrapped = (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
  wrapped.cancel = () => clearTimeout(timer);
  wrapped.flush = (...args) => { clearTimeout(timer); fn(...args); };
  return wrapped;
}

export function uuid() {
  if (crypto?.randomUUID) return crypto.randomUUID();
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    return (c === "x" ? r : (r & 0x3) | 0x8).toString(16);
  });
}
