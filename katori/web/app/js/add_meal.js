// Add a meal dialog sheet: Photo (with drop + resize fallback), Type (with chips), and Scan (barcode).

import { get, post, postForm } from "./api.js";
import { h, btn, icon, dialog, toast, fail, uuid } from "./ui.js";
import {
  SLOTS, SLOT_LABEL, defaultSlot, toLocalDateTimeInput, todayIso, shiftDate,
  kcalText, proteinText, num,
} from "./fmt.js";
import { state, notifyChange, emit } from "./state.js";
import { openNewFoodModal } from "./food_form.js";

const VALID_IMAGE_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);
const MAX_PHOTO_BYTES = 15 * 1024 * 1024;

async function preparePhoto(file) {
  if (!VALID_IMAGE_TYPES.has(file.type)) {
    throw new Error("Use a JPEG, PNG or WebP photo.");
  }
  if (file.size <= MAX_PHOTO_BYTES) return file;

  // Attempt client-side resize to 2048 px JPEG so oversized camera photos still upload.
  try {
    const bmp = await createImageBitmap(file);
    const scale = Math.min(1, 2048 / Math.max(bmp.width, bmp.height));
    const w = Math.max(1, Math.round(bmp.width * scale));
    const hPx = Math.max(1, Math.round(bmp.height * scale));
    const canvas = document.createElement("canvas");
    canvas.width = w;
    canvas.height = hPx;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(bmp, 0, 0, w, hPx);
    bmp.close?.();
    const blob = await new Promise((res) => canvas.toBlob(res, "image/jpeg", 0.85));
    if (blob && blob.size <= MAX_PHOTO_BYTES) {
      return new File([blob], file.name.replace(/\.[^.]+$/, "") + ".jpg", { type: "image/jpeg" });
    }
  } catch {
    // fall through to size error
  }
  throw new Error("This photo is over 15 MB.");
}

export function openAddMeal({ initialTab = "photo", initialFile = null, targetDay = null, onAdded } = {}) {
  const tz = state.settings.tz || "UTC";
  let currentSlot = defaultSlot(tz);
  let activeTab = initialFile ? "photo" : initialTab;
  let selectedFile = null;
  let previewUrl = null;

  const whenInput = h("input.input.tnum", {
    type: "datetime-local",
    value: targetDay && targetDay !== todayIso(tz)
      ? `${targetDay}T13:00`
      : toLocalDateTimeInput(null, tz),
    "aria-label": "Meal time",
  });

  const slotSel = h("select.select", {
    "aria-label": "Meal slot",
    onchange: () => { currentSlot = slotSel.value; loadChips(); },
  }, SLOTS.map(([val, lbl]) => h("option", { value: val, selected: val === currentSlot }, lbl)));

  const commonWhen = () => {
    const raw = whenInput.value;
    return raw ? raw : undefined;
  };

  // ---- Photo tab
  const photoErr = h("p.err-text");
  const photoPreview = h("img.meal-photo.hidden", { alt: "Selected plate photo" });
  const photoMeta = h("div.between.hidden");
  const photoName = h("span.hint");
  const fileInput = h("input.sr-only", {
    type: "file",
    accept: "image/jpeg,image/png,image/webp",
    onchange: () => {
      if (fileInput.files?.[0]) handleFile(fileInput.files[0]);
    },
  });
  const dropzone = h("label.dropzone", {
    tabindex: "0",
    onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileInput.click(); } },
    ondragover: (e) => { e.preventDefault(); dropzone.classList.add("over"); },
    ondragleave: () => dropzone.classList.remove("over"),
    ondrop: (e) => {
      e.preventDefault();
      dropzone.classList.remove("over");
      const f = e.dataTransfer?.files?.[0];
      if (f) handleFile(f);
    },
  },
    icon("upload"),
    h("strong", "Drop a photo of your plate, or choose one"),
    h("span.hint", "JPEG, PNG or WebP, up to 15 MB"),
    fileInput,
  );

  const photoWords = h("input.input", {
    type: "text",
    maxlength: 500,
    placeholder: "Anything to add? 2 roti, dal, less oil",
  });
  const sendPhotoBtn = h("button.btn.primary.wide", { type: "submit", disabled: true }, "Send");

  async function handleFile(file) {
    photoErr.textContent = "";
    try {
      const ready = await preparePhoto(file);
      selectedFile = ready;
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      previewUrl = URL.createObjectURL(ready);
      photoPreview.src = previewUrl;
      photoPreview.classList.remove("hidden");
      photoName.textContent = ready.name;
      photoMeta.classList.remove("hidden");
      dropzone.classList.add("hidden");
      sendPhotoBtn.disabled = false;
    } catch (err) {
      photoErr.textContent = err.message;
      selectedFile = null;
      sendPhotoBtn.disabled = true;
    }
  }

  photoMeta.append(
    photoName,
    btn("Change photo", () => {
      selectedFile = null;
      photoPreview.classList.add("hidden");
      photoMeta.classList.add("hidden");
      dropzone.classList.remove("hidden");
      sendPhotoBtn.disabled = true;
      fileInput.value = "";
    }, "subtle sm"),
  );

  const photoPane = h("form.stack", {
    onsubmit: async (e) => {
      e.preventDefault();
      if (!selectedFile) { photoErr.textContent = "Choose a photo first."; return; }
      photoErr.textContent = "";
      sendPhotoBtn.disabled = true;
      try {
        const fd = new FormData();
        fd.append("photo", selectedFile);
        fd.append("slot", slotSel.value);
        fd.append("client_id", uuid());
        const eatenAt = commonWhen();
        if (eatenAt) fd.append("eaten_at", eatenAt);
        if (photoWords.value.trim()) fd.append("words", photoWords.value.trim());
        const res = await postForm("/meals", fd);
        dlg.close();
        notifyChange("Sent. Looking at your photo…", res.changeId);
        emit("meal", { meal: res.data });
        onAdded?.(res.data);
      } catch (err) {
        photoErr.textContent = err.message;
        sendPhotoBtn.disabled = false;
      }
    },
  },
    dropzone,
    photoPreview,
    photoMeta,
    h("label.field", h("span", "Note for the analyser (optional)"), photoWords),
    photoErr,
    sendPhotoBtn,
  );

  // ---- Type tab
  const typeInput = h("input.input", {
    type: "text",
    maxlength: 500,
    placeholder: "1 banana, 1 glass milk",
  });
  const typeErr = h("p.err-text");
  const typeSubmit = h("button.btn.primary", { type: "submit" }, "Add");
  const chipsWrap = h("div.stack-sm");

  async function quickLog(payload, okMsg = "Meal added.") {
    try {
      const res = await post("/meals", {
        ...payload,
        slot: slotSel.value,
        eaten_at: commonWhen(),
        client_id: uuid(),
      });
      dlg.close();
      const msg = res.data.status === "analysing" ? "Looking up what you ate…" : okMsg;
      notifyChange(msg, res.changeId);
      emit("meal", { meal: res.data });
      onAdded?.(res.data);
    } catch (err) {
      typeErr.textContent = err.message;
    }
  }

  async function loadChips() {
    chipsWrap.replaceChildren(h("span.hint", "Loading suggestions…"));
    try {
      const yesterday = shiftDate(todayIso(tz), -1);
      const [yDay, favRes, foodRes] = await Promise.all([
        get(`/day?date=${encodeURIComponent(yesterday)}`).catch(() => null),
        get("/favourites").catch(() => ({ favourites: [] })),
        get("/foods?limit=8").catch(() => ({ foods: [] })),
      ]);

      const chips = [];
      const yMeal = (yDay?.meals || []).find((m) => m.slot === slotSel.value && m.items?.length);
      if (yMeal) {
        const lbl = `Yesterday's ${SLOT_LABEL[slotSel.value].toLowerCase()} · ${kcalText(yMeal.totals?.kcal, yMeal.unknown?.kcal)}`;
        chips.push(h("button.chip", {
          type: "button",
          onclick: () => quickLog({ copy_of: yMeal.id }, `Logged ${yMeal.title}.`),
        }, lbl));
      }

      for (const fav of (favRes.favourites || []).slice(0, 4)) {
        const sub = fav.kcal != null ? ` · ${Math.round(fav.kcal)} kcal` : "";
        chips.push(h("button.chip", {
          type: "button",
          onclick: () => quickLog({ favourite_id: fav.id }, `Logged ${fav.name}.`),
        }, icon("star"), `${fav.name}${sub}`));
      }

      const frequent = (foodRes.foods || []).filter((f) => f.times_eaten > 0).slice(0, 6);
      for (const f of frequent) {
        const u = f.usual || (f.portions?.[0] ? { count: 1, unit: f.portions[0].unit, grams: f.portions[0].grams } : { count: null, unit: null, grams: 100 });
        chips.push(h("button.chip", {
          type: "button",
          onclick: () => quickLog({
            items: [{ food: f.id, count: u.count, unit: u.unit, grams: u.grams }],
          }, `Logged ${f.name}.`),
        }, f.name));
      }

      if (chips.length) {
        chipsWrap.replaceChildren(
          h("span.field-label", "Quick add"),
          h("div.chips", chips),
        );
      } else {
        chipsWrap.replaceChildren();
      }
    } catch {
      chipsWrap.replaceChildren();
    }
  }

  const typePane = h("div.stack",
    h("form.row", {
      onsubmit: async (e) => {
        e.preventDefault();
        const words = typeInput.value.trim();
        if (!words) { typeErr.textContent = "Type what you ate."; return; }
        typeErr.textContent = "";
        typeSubmit.disabled = true;
        try {
          await quickLog({ words }, "Meal added.");
        } finally {
          typeSubmit.disabled = false;
        }
      },
    }, h("div.grow", typeInput), typeSubmit),
    typeErr,
    chipsWrap,
  );

  // ---- Scan (barcode) tab
  const codeInput = h("input.input.tnum", {
    type: "text",
    inputmode: "numeric",
    pattern: "[0-9]{8,14}",
    maxlength: 14,
    placeholder: "8 to 14 barcode digits",
  });
  const scanResult = h("div.stack-sm");
  const scanErr = h("p.err-text");
  const lookupBtn = h("button.btn", { type: "submit" }, "Look up");

  const scanPane = h("div.stack",
    h("form.row", {
      onsubmit: async (e) => {
        e.preventDefault();
        const digits = codeInput.value.replace(/\s+/g, "");
        scanErr.textContent = "";
        scanResult.replaceChildren();
        if (!/^\d{8,14}$/.test(digits)) {
          scanErr.textContent = "Enter 8 to 14 barcode digits.";
          return;
        }
        lookupBtn.disabled = true;
        try {
          const food = await get(`/barcode/${encodeURIComponent(digits)}`);
          const gramsInp = h("input.input.tnum", {
            type: "number",
            step: "any",
            min: "1",
            max: "5000",
            value: food.serving_g != null ? String(num(food.serving_g)) : "",
            placeholder: "Amount in g (optional)",
          });
          const addBtn = btn("Add", async () => {
            addBtn.disabled = true;
            try {
              const payload = { barcode: digits };
              if (gramsInp.value.trim() !== "") payload.grams = Number(gramsInp.value);
              await quickLog(payload, `Added ${food.name}.`);
            } finally {
              addBtn.disabled = false;
            }
          }, "primary");

          scanResult.replaceChildren(
            h("div.panel.stack-sm",
              h("strong", food.name),
              h("p.hint.tnum", `Per 100 g: ${kcalText(food.per100?.kcal)}, ${proteinText(food.per100?.protein_g)}`),
              h("label.field", h("span", food.serving_g ? `Amount (packet serving: ${num(food.serving_g)} g)` : "Amount in grams"), gramsInp),
              addBtn,
            )
          );
        } catch (err) {
          if (err.code === "barcode_unknown" || err.status === 404) {
            scanResult.replaceChildren(
              h("div.panel.stack-sm",
                h("p", { style: { margin: 0 } }, "This packet isn't in Open Food Facts."),
                h("div.row-wrap",
                  btn("Add it from the label", () => {
                    dlg.close();
                    openNewFoodModal({
                      alias: digits,
                      onCreated: async (created) => {
                        await post("/meals", {
                          items: [{ food: created.id, grams: 100 }],
                          slot: slotSel.value,
                          eaten_at: commonWhen(),
                          client_id: uuid(),
                        }).then((r) => {
                          notifyChange(`Added ${created.name}.`, r.changeId);
                          emit("meal", { meal: r.data });
                          onAdded?.(r.data);
                        }).catch(fail);
                      },
                    });
                  }, "primary"),
                  btn("Take a photo instead", () => switchTab("photo"), "ghost"),
                ),
              )
            );
          } else if (err.code === "barcode_unreachable" || err.status === 503) {
            scanResult.replaceChildren(
              h("div.panel.stack-sm",
                h("p", { style: { margin: 0 } }, "Couldn't reach Open Food Facts. Try again later."),
                btn("Save barcode for later", () => quickLog({ barcode: digits }, "Barcode saved."), "ghost"),
              )
            );
          } else {
            scanErr.textContent = err.message;
          }
        } finally {
          lookupBtn.disabled = false;
        }
      },
    }, h("div.grow", codeInput), lookupBtn),
    scanErr,
    scanResult,
  );

  // ---- Tabs switcher
  const tabDefs = [
    ["photo", "Photo", "camera", photoPane],
    ["type", "Type", "type", typePane],
    ["scan", "Scan", "barcode", scanPane],
  ];
  const tabBtns = {};
  const tabBar = h("div.tabs", { role: "tablist" }, tabDefs.map(([id, label, ic]) => {
    const b = h("button.tab", {
      type: "button",
      role: "tab",
      "aria-selected": String(id === activeTab),
      onclick: () => switchTab(id),
    }, icon(ic), label);
    tabBtns[id] = b;
    return b;
  }));

  function switchTab(id) {
    activeTab = id;
    for (const [tid, , , pane] of tabDefs) {
      tabBtns[tid].setAttribute("aria-selected", String(tid === id));
      pane.classList.toggle("hidden", tid !== id);
    }
    if (id === "type") setTimeout(() => typeInput.focus(), 20);
    if (id === "scan") setTimeout(() => codeInput.focus(), 20);
  }

  const body = h("div.stack",
    h("div.form-grid",
      h("label.field", h("span", "Slot"), slotSel),
      h("label.field", h("span", "Time"), whenInput),
    ),
    tabBar,
    photoPane,
    typePane,
    scanPane,
  );

  const dlg = dialog({
    title: "Add meal",
    body,
    onclose: () => { if (previewUrl) URL.revokeObjectURL(previewUrl); },
    initialFocus: () => (activeTab === "type" ? typeInput : activeTab === "scan" ? codeInput : dropzone),
  });

  switchTab(activeTab);
  loadChips();
  if (initialFile) handleFile(initialFile);
  return dlg;
}
