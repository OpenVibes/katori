// Profile & First-start "About you" onboarding screen with live dry-run formula preview and own target overrides.

import { patch } from "./api.js";
import { h, btn, dialog, clear, setChildren, toast, fail, debounce } from "./ui.js";
import { NUTRIENTS, NUTRIENT_MAP, num, amountWithUnit } from "./fmt.js";
import { state, refreshProfile, refreshSettings, emit, may } from "./state.js";

const ACTIVITIES = [
  ["sitting", "Mostly sitting"],
  ["light", "Light: on your feet a bit"],
  ["moderate", "Moderate: sport 3–5 times a week"],
  ["active", "Active: sport most days"],
  ["very_active", "Very active: hard work or sport every day"],
];

const GOALS = [
  ["lose", "Lose"],
  ["keep", "Keep"],
  ["gain", "Gain"],
];

const RATES = [
  [0.25, "¼ kg"],
  [0.5, "½ kg"],
  [0.75, "¾ kg a week"],
];

const DIETS = [
  ["veg", "Veg"],
  ["egg", "Veg and egg"],
  ["non-veg", "Everything"],
];

const SEXES = [
  ["female", "Female"],
  ["male", "Male"],
  ["other", "Other"],
];

function buildAboutFields(draft, onFieldChange) {
  const mkSeg = (options, current, onPick) => {
    const wrap = h("div.seg");
    const btns = options.map(([val, label]) => {
      const b = h("button.seg-btn", {
        type: "button",
        "aria-pressed": String(current === val),
        onclick: () => {
          for (const x of btns) x.setAttribute("aria-pressed", "false");
          b.setAttribute("aria-pressed", "true");
          onPick(val);
        },
      }, label);
      return b;
    });
    wrap.append(...btns);
    return wrap;
  };

  const sexSeg = mkSeg(SEXES, draft.sex, (v) => { draft.sex = v; onFieldChange(); });
  const yearInp = h("input.input.tnum", {
    type: "number", min: "1910", max: String(new Date().getFullYear() - 5),
    value: draft.birth_year ?? "", placeholder: "1994",
    onchange: () => { draft.birth_year = yearInp.value ? Number(yearInp.value) : null; onFieldChange(); },
  });
  const heightInp = h("input.input.tnum", {
    type: "number", step: "any", min: "80", max: "250",
    value: draft.height_cm ?? "", placeholder: "165",
    onchange: () => { draft.height_cm = heightInp.value ? Number(heightInp.value) : null; onFieldChange(); },
  });
  const weightInp = h("input.input.tnum", {
    type: "number", step: "0.1", min: "20", max: "400",
    value: draft.weight_kg ?? "", placeholder: "61",
    onchange: () => { draft.weight_kg = weightInp.value ? Number(weightInp.value) : null; onFieldChange(); },
  });

  const actSel = h("select.select", {
    onchange: () => { draft.activity = actSel.value || null; onFieldChange(); },
  },
    h("option", { value: "", selected: !draft.activity }, "Choose activity…"),
    ACTIVITIES.map(([val, lbl]) => h("option", { value: val, selected: draft.activity === val }, lbl)),
  );

  const rateWrap = h("div.field" + (draft.goal === "keep" ? ".hidden" : ""));
  const rateSeg = mkSeg(RATES, draft.rate_kg_week ?? 0.5, (v) => { draft.rate_kg_week = v; onFieldChange(); });
  rateWrap.append(h("span", "Pace"), rateSeg);

  const goalSeg = mkSeg(GOALS, draft.goal || "keep", (v) => {
    draft.goal = v;
    rateWrap.classList.toggle("hidden", v === "keep");
    onFieldChange();
  });

  const dietSeg = mkSeg(DIETS, draft.diet || "veg", (v) => { draft.diet = v; onFieldChange(); });

  return h("div.stack",
    h("div.field",
      h("span", "Sex"),
      sexSeg,
      h("p.hint", "Used only for the energy formula"),
    ),
    h("div.form-grid",
      h("label.field", h("span", "Year of birth"), yearInp),
      h("label.field", h("span", "Height (cm)"), heightInp),
    ),
    h("div.form-grid",
      h("label.field", h("span", "Weight (kg)"), weightInp),
      h("label.field", h("span", "Activity"), actSel),
    ),
    h("div.field", h("span", "Goal"), goalSeg),
    rateWrap,
    h("div.field", h("span", "Diet"), dietSeg),
  );
}

export async function onboardingPage(main, go) {
  const draft = {
    sex: state.profile?.sex ?? null,
    birth_year: state.profile?.birth_year ?? null,
    height_cm: state.profile?.height_cm ?? null,
    weight_kg: state.profile?.weight_kg ?? null,
    activity: state.profile?.activity ?? null,
    goal: state.profile?.goal || "keep",
    rate_kg_week: state.profile?.rate_kg_week ?? 0.5,
    diet: state.profile?.diet || "veg",
  };

  const liveLine = h("strong.tnum", "Fill in your details to preview your daily targets.");
  const warnBox = h("div.stack-sm");
  const formulaList = h("ul.stack-sm", { style: { margin: "8px 0 0", paddingLeft: "18px" } });
  const formulaWrap = h("div.hidden", formulaList);
  const formulaBtn = btn("How this is worked out", () => {
    formulaWrap.classList.toggle("hidden");
  }, "subtle sm");
  formulaBtn.classList.add("hidden");

  const runPreview = debounce(async () => {
    try {
      const res = await patch("/profile?dry=1", draft);
      const d = res.data;
      const tMap = Object.fromEntries((d.targets || []).map((t) => [t.nutrient, t]));
      if (tMap.kcal && tMap.protein_g) {
        liveLine.textContent = `${Math.round(tMap.kcal.value)} kcal · ${num(tMap.protein_g.value)} g protein a day`;
      } else if (tMap.protein_g) {
        liveLine.textContent = `${num(tMap.protein_g.value)} g protein a day`;
      } else {
        liveLine.textContent = "Fill in all five fields above to work out your targets.";
      }
      warnBox.replaceChildren(...(d.warnings || []).map((w) => h("p.warn-text", { style: { margin: 0 } }, w)));
      if (d.formula?.length) {
        formulaBtn.classList.remove("hidden");
        formulaList.replaceChildren(...d.formula.map((line) => h("li.hint.tnum", line)));
      }
    } catch (err) {
      warnBox.replaceChildren(h("p.err-text", err.message));
    }
  }, 150);

  const finish = async (saveProfile) => {
    try {
      if (saveProfile) await patch("/profile", draft);
      await patch("/settings", { note_seen: true });
      await Promise.all([refreshProfile(), refreshSettings()]);
      go("#/today");
    } catch (err) {
      fail(err);
    }
  };

  clear(main).append(
    h("div.onboard-wrap.stack",
      h("div.stack-sm",
        h("h1.page-title", "About you"),
        h("p.hint", "Katori uses these to work out your daily energy and protein targets."),
      ),
      h("section.panel", buildAboutFields(draft, runPreview)),
      h("section.panel.stack-sm",
        liveLine,
        warnBox,
        h("div", formulaBtn),
        formulaWrap,
      ),
      h("p.hint", "These are estimates, not medical advice. You can set your own numbers at any time."),
      h("div.row",
        btn("Start", () => finish(true), "primary"),
        btn("Later", () => finish(false), "ghost"),
      ),
    )
  );
  runPreview();
}

export async function profilePage(main) {
  let alive = true;
  await refreshProfile().catch(() => {});
  if (!alive) return;

  function openOwnEditor(nutrientKey, existingTarget) {
    const meta = NUTRIENT_MAP[nutrientKey];
    const current = state.profile?.own?.[nutrientKey] ?? existingTarget?.value ?? "";
    const inp = h("input.input.tnum", {
      type: "number",
      step: "any",
      min: "0",
      value: current !== "" ? num(current) : "",
      placeholder: `Amount in ${meta.unit}`,
    });
    const errEl = h("p.err-text");

    const preview = debounce(async () => {
      const v = inp.value.trim();
      if (v === "") { errEl.textContent = ""; return; }
      try {
        await patch("/profile?dry=1", { own: { [nutrientKey]: Number(v) } });
        errEl.textContent = "";
      } catch (err) {
        errEl.textContent = err.message;
      }
    }, 150);
    inp.addEventListener("input", preview);

    const actions = [{ label: "Cancel" }];
    if (state.profile?.own?.[nutrientKey] != null) {
      actions.push({
        label: "Back to the formula",
        cls: "ghost",
        fn: async () => {
          await patch("/profile", { own: { [nutrientKey]: null } });
          await refreshProfile();
          toast("Targets updated from today.");
          draw();
        },
      });
    }
    actions.push({
      label: "Save",
      cls: "primary",
      fn: async () => {
        const v = Number(inp.value);
        if (inp.value.trim() === "" || Number.isNaN(v) || v < 0) {
          errEl.textContent = "Enter a valid number.";
          return false;
        }
        try {
          await patch("/profile", { own: { [nutrientKey]: v } });
          await refreshProfile();
          toast("Targets updated from today.");
          draw();
        } catch (err) {
          errEl.textContent = err.message;
          return false;
        }
      },
    });

    dialog({
      title: `Own target for ${meta.label}`,
      body: h("div.stack-sm",
        h("label.field", h("span", `${meta.label} (${meta.unit})`), inp),
        errEl,
      ),
      actions,
    });
  }

  function draw() {
    if (!alive || !state.profile) return;
    const p = state.profile;
    const draft = {
      sex: p.sex,
      birth_year: p.birth_year,
      height_cm: p.height_cm,
      weight_kg: p.weight_kg,
      activity: p.activity,
      goal: p.goal,
      rate_kg_week: p.rate_kg_week,
      diet: p.diet,
    };

    const saveDraft = debounce(async () => {
      try {
        const res = await patch("/profile", draft);
        state.profile = res.data.profile;
        state.targets = res.data.targets || [];
        state.formula = res.data.formula || [];
        state.warnings = res.data.warnings || [];
        emit("profile");
        toast("Targets updated from today.");
        drawTargetsAndSliders();
      } catch (err) {
        fail(err);
      }
    }, 250);

    const protValEl = h("strong.tnum", `${num(p.protein_per_kg)} g / kg`);
    const protSlider = h("input.range-input", {
      type: "range", min: "0.6", max: "3", step: "0.1", value: String(p.protein_per_kg ?? 1.2),
      "aria-label": "Protein per kg", disabled: !may("log"),
      oninput: () => { protValEl.textContent = `${num(protSlider.value)} g / kg`; },
      onchange: async () => {
        try {
          await patch("/profile", { protein_per_kg: Number(protSlider.value) });
          await refreshProfile();
          toast("Targets updated from today.");
          drawTargetsAndSliders();
        } catch (err) { fail(err); }
      },
    });

    const carbsValEl = h("strong.tnum", `${p.carbs_share ?? 60}% carbs / ${100 - (p.carbs_share ?? 60)}% fat`);
    const carbsSlider = h("input.range-input", {
      type: "range", min: "0", max: "100", step: "5", value: String(p.carbs_share ?? 60),
      "aria-label": "Carbs and fat split", disabled: !may("log"),
      oninput: () => {
        const c = Number(carbsSlider.value);
        carbsValEl.textContent = `${c}% carbs / ${100 - c}% fat`;
      },
      onchange: async () => {
        try {
          await patch("/profile", { carbs_share: Number(carbsSlider.value) });
          await refreshProfile();
          toast("Targets updated from today.");
          drawTargetsAndSliders();
        } catch (err) { fail(err); }
      },
    });

    const targetsMount = h("div.stack");

    function drawTargetsAndSliders() {
      const tMap = Object.fromEntries((state.targets || []).map((t) => [t.nutrient, t]));
      const formulaBox = h("div.hidden",
        h("ul.stack-sm", { style: { margin: "8px 0 0", paddingLeft: "18px" } },
          (state.formula || []).map((line) => h("li.hint.tnum", line))
        )
      );

      const warningEl = state.warnings?.length
        ? h("div.panel", { style: { borderColor: "var(--warn)" } },
            state.warnings.map((w) => h("p.warn-text", { style: { margin: 0 } }, w))
          )
        : null;

      const kcalTarget = tMap.kcal;
      const restingNote = kcalTarget && /resting energy/i.test(kcalTarget.how || "")
        ? h("p.hint", `Kept at your resting energy, ${Math.round(kcalTarget.value)} kcal.`)
        : null;

      const rows = NUTRIENTS.map((meta) => {
        const t = tMap[meta.key];
        const isOwn = t?.from === "mine";
        const how = t ? (isOwn ? "your own number" : t.how) : "No target set";
        return h("button.list-row-btn", {
          type: "button",
          disabled: !may("log"),
          onclick: () => openOwnEditor(meta.key, t),
        },
          h("div.grow",
            h("strong", meta.label),
            h("div.hint", how),
          ),
          h("div.row", { style: { gap: "10px" } },
            h("strong.tnum", t ? amountWithUnit(meta.key, t.value) : "—"),
            may("log") ? h("span.hint", isOwn ? "Edit" : "Use my own number") : null,
          ),
        );
      });

      setChildren(targetsMount,
        warningEl,
        h("section.stack-sm",
          h("div.between", { style: { flexWrap: "wrap" } },
            h("h2.sec-title", "Your targets"),
            state.formula?.length
              ? btn("How this is worked out", () => formulaBox.classList.toggle("hidden"), "subtle sm")
              : null,
          ),
          restingNote,
          formulaBox,
          h("div.list-panel", rows),
        ),
      );
    }

    drawTargetsAndSliders();

    clear(main).append(
      h("div.onboard-wrap.stack",
        h("h1.page-title", "Profile"),
        h("section.panel.stack",
          h("h2.sec-title", "About you"),
          may("log") ? buildAboutFields(draft, saveDraft) : h("fieldset", { disabled: true, style: { border: "0", padding: "0", margin: "0", minWidth: "0" } }, buildAboutFields(draft, () => {})),
        ),
        h("section.panel.stack",
          h("h2.sec-title", "Macro split"),
          h("div.stack-sm",
            h("div.between", h("span.field-label", "Protein per kg"), protValEl),
            protSlider,
          ),
          h("div.stack-sm",
            h("div.between", h("span.field-label", "Carbs / fat split"), carbsValEl),
            carbsSlider,
          ),
        ),
        targetsMount,
      )
    );
  }

  draw();
  return () => { alive = false; };
}
