// Foods directory (search, my portions, my foods, favourites) and Food detail page.

import { get, post, put, del } from "./api.js";
import { h, btn, icon, dialog, confirmBox, clear, fail, debounce, uuid } from "./ui.js";
import { NUTRIENTS, ALL_UNITS, num, formatNutrient, kcalText, proteinText } from "./fmt.js";
import { state, notifyChange, emit, onState, may } from "./state.js";
import { openNewFoodModal, openMakeVersionModal } from "./food_form.js";

function openPortionEditor(portion, onSaved) {
  const inp = h("input.input.tnum", {
    type: "number",
    step: "any",
    min: "1",
    max: "2000",
    value: num(portion.grams),
  });
  dialog({
    title: `${portion.name}, ${portion.unit}`,
    body: h("label.field", h("span", "Grams"), inp),
    actions: [
      { label: "Cancel" },
      {
        label: "Save",
        cls: "primary",
        fn: async () => {
          const g = Number(inp.value);
          if (!g || g < 1 || g > 2000) throw new Error("Enter grams between 1 and 2000.");
          const res = await put("/portions", { food: portion.food, unit: portion.unit, grams: g });
          notifyChange(`Saved ${portion.name}, ${portion.unit} = ${num(g)} g.`, res.changeId);
          onSaved();
        },
      },
    ],
  });
}

export async function foodsPage(main, go) {
  let alive = true;
  let query = "";
  let portions = [];
  let myFoods = [];
  let favourites = [];
  let searchResults = null;

  const searchInput = h("input.input", {
    type: "search",
    placeholder: "Search foods…",
    "aria-label": "Search foods",
  });
  const contentWrap = h("div.stack");

  const runSearch = debounce(async () => {
    const q = searchInput.value.trim();
    query = q;
    if (!q) {
      searchResults = null;
      drawBody();
      return;
    }
    try {
      const res = await get(`/foods?q=${encodeURIComponent(q)}&limit=30`);
      if (!alive || query !== q) return;
      searchResults = res.foods || [];
      drawBody();
    } catch (err) {
      fail(err);
    }
  }, 150);

  searchInput.addEventListener("input", runSearch);

  function drawBody() {
    if (!alive) return;
    if (query) {
      if (!searchResults || !searchResults.length) {
        contentWrap.replaceChildren(
          h("div.empty-box",
            h("p", `No food called '${query}'.`),
            may("log") ? btn("Make it a food", () => openNewFoodModal({
              initialName: query,
              onCreated: (created) => go(`#/foods/${encodeURIComponent(created.id)}`),
            }), "primary") : null,
          )
        );
        return;
      }
      contentWrap.replaceChildren(
        h("div.list-panel", searchResults.map((f) => {
          const u = f.usual || f.portions?.[0];
          const sub = u ? `${u.unit} (${num(u.grams)} g)` : "per 100 g";
          return h("button.list-row-btn", {
            type: "button",
            onclick: () => go(`#/foods/${encodeURIComponent(f.id)}`),
          },
            h("div.grow",
              h("strong", f.name),
              h("div.hint", `${f.kind === "mine" ? "My food · " : ""}${sub}`),
            ),
            h("span.hint.tnum", `${kcalText(f.per100?.kcal)} · ${proteinText(f.per100?.protein_g)} / 100 g`),
          );
        }))
      );
      return;
    }

    const portionsSec = h("section.stack-sm",
      h("h2.sec-title", "My portions"),
      portions.length
        ? h("div.list-panel", portions.map((p) =>
            h("div.list-row",
              h("button.btn.subtle.grow", {
                type: "button",
                style: { justifyContent: "flex-start", paddingLeft: "4px", color: "var(--text)" },
                disabled: !state.online || !may("log"),
                onclick: () => openPortionEditor(p, load),
              }, `${p.name}, ${p.unit}: ${num(p.grams)} g`),
              may("log") ? btn("Forget", async () => {
                try {
                  const res = await del(`/portions/${p.id}`);
                  notifyChange(`Forgot portion for ${p.name}.`, res.changeId);
                  load();
                } catch (err) { fail(err); }
              }, "subtle sm") : null,
            )
          ))
        : h("div.panel", h("p.hint", { style: { margin: 0 } }, "Correct a weight once and it shows up here.")),
    );

    const myFoodsSec = h("section.stack-sm",
      h("h2.sec-title", "My foods"),
      myFoods.length
        ? h("div.list-panel", myFoods.map((f) =>
            h("button.list-row-btn", {
              type: "button",
              onclick: () => go(`#/foods/${encodeURIComponent(f.id)}`),
            },
              h("div.grow",
                h("strong", f.name),
                f.based_on && f.strength ? h("div.hint", `${num(f.strength)}× custom version`) : h("div.hint", "Custom label"),
              ),
              h("span.hint.tnum", `${kcalText(f.per100?.kcal)} · ${proteinText(f.per100?.protein_g)}`),
            )
          ))
        : h("div.panel", h("p.hint", { style: { margin: 0 } }, "Add a food from a packet label or make your own version of any dish.")),
    );

    const favSec = h("section.stack-sm",
      h("h2.sec-title", "Favourites"),
      favourites.length
        ? h("div.list-panel", favourites.map((fav) =>
            h("div.list-row", { style: { flexWrap: "wrap" } },
              h("div.grow",
                h("strong", fav.name),
                h("div.hint.tnum",
                  `${fav.kcal != null ? Math.round(fav.kcal) + " kcal" : "kcal unknown"} · ${fav.protein_g != null ? num(fav.protein_g) + " g protein" : "protein unknown"}`
                ),
              ),
              may("log") ? h("div.row", { style: { gap: "8px" } },
                btn("Log now", async () => {
                  try {
                    const res = await post("/meals", { favourite_id: fav.id, client_id: uuid() });
                    notifyChange(`Logged ${fav.name}.`, res.changeId);
                    emit("meal", { meal: res.data });
                    go("#/today");
                  } catch (err) { fail(err); }
                }, "primary sm"),
                btn("Delete", async () => {
                  try {
                    const res = await del(`/favourites/${fav.id}`);
                    notifyChange(`Deleted favourite "${fav.name}".`, res.changeId);
                    load();
                  } catch (err) { fail(err); }
                }, "danger-outline sm"),
              ) : null,
            )
          ))
        : h("div.panel", h("p.hint", { style: { margin: 0 } }, "Save any meal as a favourite from its menu to log it in one tap.")),
    );

    contentWrap.replaceChildren(portionsSec, myFoodsSec, favSec);
  }

  async function load() {
    try {
      const [pRes, mfRes, fRes] = await Promise.all([
        get("/portions"),
        get("/foods?kind=mine&limit=50"),
        get("/favourites"),
      ]);
      if (!alive) return;
      portions = pRes.portions || [];
      myFoods = mfRes.foods || [];
      favourites = fRes.favourites || [];
      drawBody();
    } catch (err) {
      if (!alive || err.status === 401) return;
      contentWrap.replaceChildren(
        h("div.empty-box",
          h("strong", "Couldn't load foods."),
          h("p", err.message),
          btn("Try again", () => load(), "primary"),
        )
      );
    }
  }

  clear(main).append(
    h("div.stack",
      !state.online ? h("div.offline-bar", icon("wifiOff"), "Can't reach the server. Trying again…") : null,
      h("div.between", { style: { flexWrap: "wrap" } },
        h("h1.page-title", "Foods"),
        may("log") ? btn("New food from a label", () => openNewFoodModal({
          onCreated: (created) => go(`#/foods/${encodeURIComponent(created.id)}`),
        }), "primary sm", "plus") : null,
      ),
      searchInput,
      contentWrap,
    )
  );

  await load();
  const unsub = onState((kind) => {
    if (!alive) return;
    if (["refresh", "foods", "online"].includes(kind)) load();
  });
  return () => { alive = false; unsub(); };
}

export async function foodDetailPage(main, foodId, go) {
  let alive = true;
  let food = null;

  clear(main).append(
    h("div.stack",
      h("div.skel", { style: { height: "44px", width: "160px" } }),
      h("div.panel", h("div.skel", { style: { height: "240px", width: "100%" } })),
    )
  );

  function openAddPortion() {
    const uSel = h("select.select", ALL_UNITS.filter((u) => u !== "g").map((u) => h("option", { value: u }, u)));
    const gInp = h("input.input.tnum", { type: "number", step: "any", min: "1", max: "2000", placeholder: "e.g. 40" });
    dialog({
      title: `My portion for ${food.name}`,
      body: h("div.form-grid",
        h("label.field", h("span", "Unit"), uSel),
        h("label.field", h("span", "Grams"), gInp),
      ),
      actions: [
        { label: "Cancel" },
        {
          label: "Save",
          cls: "primary",
          fn: async () => {
            const g = Number(gInp.value);
            if (!g || g < 1 || g > 2000) throw new Error("Enter grams between 1 and 2000.");
            const res = await put("/portions", { food: food.id, unit: uSel.value, grams: g });
            notifyChange(`Saved ${uSel.value} = ${num(g)} g.`, res.changeId);
            load();
          },
        },
      ],
    });
  }

  function draw() {
    if (!alive || !food) return;
    const partialSet = new Set(food.partial || []);
    const usual = food.usual || (food.portions?.[0] ? { count: 1, unit: food.portions[0].unit, grams: food.portions[0].grams } : null);
    const usualLabel = usual ? (usual.count ? `${num(usual.count)} ${usual.unit} (${num(usual.grams)} g)` : `${num(usual.grams)} g`) : null;

    const nutrientRows = NUTRIENTS.map((meta) => {
      const p100 = food.per100?.[meta.key] ?? null;
      const isPartial = partialSet.has(meta.key) ? 1 : 0;
      const perUsual = usual && p100 != null ? (p100 * usual.grams) / 100 : null;
      return h("div.list-row",
        h("span.grow", meta.label),
        usual ? h("span.num-col.quiet", formatNutrient(meta.key, perUsual, isPartial)) : null,
        h("span.num-col", h("strong", formatNutrient(meta.key, p100, isPartial))),
      );
    });

    const sourceLine = [food.source, food.basis].filter(Boolean).join(": ");
    const minePortions = (food.portions || []).filter((p) => p.mine);
    const tablePortions = (food.portions || []).filter((p) => !p.mine);

    clear(main).append(
      h("div.meal-detail-wrap.stack",
        h("div.between", { style: { flexWrap: "wrap" } },
          btn("Foods", () => go("#/foods"), "subtle", "left"),
          may("log") ? h("div.row", { style: { gap: "8px" } },
            btn("Make my version", () => openMakeVersionModal(food, {
              onCreated: (created) => go(`#/foods/${encodeURIComponent(created.id)}`),
            }), "primary sm"),
            food.kind === "mine"
              ? btn("Delete", async () => {
                  const ok = await confirmBox("Delete this food?", "Past meals that used it keep their numbers.", "Delete", "danger");
                  if (!ok) return;
                  try {
                    const res = await del(`/foods/${encodeURIComponent(food.id)}`);
                    notifyChange(`Deleted "${food.name}".`, res.changeId);
                    emit("foods");
                    go("#/foods");
                  } catch (err) { fail(err); }
                }, "danger-outline sm")
              : null,
          ) : null,
        ),
        h("div.stack-sm",
          h("h1.page-title", food.name),
          h("p.hint", [
            food.diet,
            food.state,
            food.group,
            food.aliases?.length ? `also: ${food.aliases.join(", ")}` : "",
          ].filter(Boolean).join(" · ")),
        ),
        h("section.stack-sm",
          h("div.list-panel",
            h("div.list-row", { style: { background: "var(--ground)" } },
              h("span.grow.hint", "Nutrient"),
              usualLabel ? h("span.num-col.hint", usualLabel) : null,
              h("span.num-col.hint", "Per 100 g"),
            ),
            nutrientRows,
          ),
          sourceLine ? h("p.hint", sourceLine) : null,
        ),
        h("section.panel.stack-sm",
          h("div.between",
            h("h2.sec-title", "Portions"),
            btn("Set my portion", openAddPortion, "ghost sm"),
          ),
          minePortions.length || tablePortions.length
            ? h("div.stack-sm",
                minePortions.map((p) => h("div.between",
                  h("span", `${p.unit} (yours)`),
                  h("strong.tnum", `${num(p.grams)} g`),
                )),
                tablePortions.map((p) => h("div.between.quiet",
                  h("span", `${p.unit} (table)`),
                  h("span.tnum", `${num(p.grams)} g`),
                )),
              )
            : h("p.hint", "No portion sizes recorded yet."),
        ),
      )
    );
  }

  async function load() {
    try {
      food = await get(`/foods/${encodeURIComponent(foodId)}`);
      if (alive) draw();
    } catch (err) {
      if (!alive || err.status === 401) return;
      clear(main).append(
        h("div.empty-box",
          h("strong", "Couldn't load this food."),
          h("p", err.message),
          btn("Back to Foods", () => go("#/foods"), "primary"),
        )
      );
    }
  }

  await load();
  return () => { alive = false; };
}
