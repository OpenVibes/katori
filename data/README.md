# Katori Food Data

Food composition, North Indian recipes, household portions, and name-resolution test tables for **Katori** (aligned with `CONTRACT.md` §15).
Built and verified on **2026-12-25**.

## Files

| File | Rows | Schema & Purpose |
|---|---|---|
| `foods.csv` | 1,386 | `id,name,aliases,group,state,diet,kcal,protein_g,carbs_g,fat_g,fibre_g,sugar_g,sodium_mg,iron_mg,calcium_mg,b12_ug,vitd_ug,water_g,source` — per-100 g nutrients for everyday foods (`usda:<fdc_id>` and 3 label-backed `own:<slug>` rows), per-food `diet` (`veg`/`egg`/`non-veg`), plain diary-friendly names for 264 everyday Indian foods (keeping old lab names as aliases), and `\|`-delimited Hindi / Indian English aliases in Latin script. |
| `dishes.csv` | 201 | `id,name,aliases,group,diet,cooked_weight_g,basis` — North Indian home and restaurant dishes (`dish:<kebab-slug>`), diet (`vegan`/`veg`/`egg`/`non-veg`; `vegan` counts as `veg`), finished cooked batch weight, and recipe basis. |
| `dish_items.csv` | 1,773 | `dish_id,food_id,grams` — batch ingredient weights referencing `foods.csv`. |
| `portions.csv` | 1,101 | `id,unit,grams,basis` — household unit weights for 792 distinct foods/dishes plus 8 general `*` fallback units (`tsp`, `tbsp`, `slice`, `katori`, `cup`, `glass`, `bowl`, `plate`). Units strictly follow `CONTRACT.md` §5; the first row for each `id` is its most usual portion. |
| `names_test.csv` | 219 | `typed,expected_id` — everyday North Indian English, Hindi-in-Latin, and legacy lab-name queries, each resolving uniquely through `name` or `aliases` with zero alias collisions across `foods.csv` and `dishes.csv`. |

### Server computation notes

- **Unknowns are empty cells (`""`), never `0`.** Parse blank numeric cells as `NULL`/`None`; do not coalesce missing nutrients to zero.
- **Dish nutrients per 100 g:** compute `100 * sum(grams_i * nutrient_i / 100) / cooked_weight_g` for energy, macros, minerals, and vitamins. If any ingredient has a blank cell for a nutrient (e.g., `sodium_mg` on `own:paneer`), treat that nutrient as unknown/partial per `CONTRACT.md` §8–§10 rather than imputing zero. Do not sum `water_g` linearly from raw ingredients because simmering, soaking, and frying change water independently of solids.
- **Portions lookup:** match `(id, unit)` first, then fall back to `("*", unit)`. Dry foods, nuts, spices and snacks have no fallback for cup, bowl, katori, glass and plate, because a cup of popcorn is 8 g, not 240 g. Rows for them say "(USDA)" when the weight is a USDA measure and "Estimate" when it is ours. When no unit is supplied, use the food's first row in `portions.csv`.
- **Diet classification:** `foods.csv` carries an explicit per-food `diet` column (`veg`, `egg`, `non-veg`; `1,016 veg`, `63 egg`, `307 non-veg`) decided food-by-food rather than by group alone (e.g., egg noodles, egg bagels, cakes, croissants, custard pies, and ranch dressing in `baked`/`grains`/`condiments` are `egg`; lard, gelatin, marshmallows, worcestershire sauce, clam juice, pork skins, shrimp crackers, and canned beans with pork are `non-veg`).

## Rebuilding and validating

```bash
# Re-generate data/foods.csv from cached USDA zips in tools/food/.cache/
# (downloads from fdc.nal.usda.gov if missing, or pass --download to refresh)
python3 tools/food/build.py

# Validate schema, nulls, diet tags, Atwater balance, dish ranges, portions, aliases, and names_test.csv
python3 tools/food/check.py
```

Raw USDA zip files stay in `tools/food/.cache/` (gitignored via `tools/food/.gitignore`).

## Sources and licences

### 1. USDA FoodData Central (`foods.csv`, 1,383 rows)

- **Official portal:** <https://fdc.nal.usda.gov/data-downloads>
- **Archives used:**
  - *Foundation Foods* JSON, release `2026-10-29` (`FoodData_Central_foundation_food_json_2026-10-29.zip`, 153 foods selected). The JSON archive was used because USDA's `2026-10-29` Foundation CSV zip omitted `food.csv` and `food_nutrient.csv`.
  - *SR Legacy* CSV, release `2018-04` (`FoodData_Central_sr_legacy_food_csv_2018-04.zip`, 1,230 foods selected).
- **Licence:** Public domain under **Creative Commons CC0 1.0 Universal (CC0 1.0)**. USDA suggests citing:
  > U.S. Department of Agriculture, Agricultural Research Service. *FoodData Central*, 2026. fdc.nal.usda.gov.
- **Nutrient mapping:** Energy maps `1008` -> `2048` (Atwater Specific) -> `2047` (Atwater General); total fat `1004` -> `1085`; carbs `1005` -> `1050`; dietary fibre `1079` -> `2033`; total sugars `2000` -> `1063`. Unreported nutrients stay blank (761 empty cells across `foods.csv`).

### 2. Label-backed `own_estimate` rows (`foods.csv`, 3 rows)

Where USDA has no clean equivalent or a stand-in is badly wrong in a key nutrient, `tools/food/own_foods.py` supplies an `own:<slug>` row (`source=own_estimate`) with only values supported by published Indian nutrition labels; unsupported or disagreeing nutrients stay blank:

- **`own:paneer` (`Paneer`):** Replaces Mexican queso fresco (`usda:172223`, 751 mg sodium/100 g — salted cheese vs 20–50 mg in homemade Indian paneer). Supported by published Indian retail paneer labels: Amul Malai Paneer (312 kcal, 20 g P, 4 g C, 24 g F, 480 mg Ca, 24 mg Na), Mother Dairy Fresh Paneer (309 kcal, 18.5 g P, 2.5 g C, 25 g F, 10–66 mg Na), and Milky Mist Paneer (283 kcal, 16.1 g P, 5.1 g C, 22 g F, 529 mg Ca, 125 mg Na). Set to `303 kcal, 18.5 g P, 3.8 g C, 23.7 g F, 0 g fibre, 3.8 g sugar, 490 mg Ca`. **`sodium_mg`, `iron_mg`, `b12_ug`, `vitd_ug`, and `water_g` are left empty** because published Indian labels disagree 5–12× on sodium and omit the remaining micronutrients. Used in all paneer dishes.
- **`own:instant-noodles-dry` (`Instant masala noodles, dry`):** Supported by Nestlé India Maggi 2-Minute Masala Noodles back-of-pack label (`384 kcal, 8.2 g P, 59.6 g C, 12.5 g F, 1.8 g sugar, 1,000 mg Na`; other nutrients blank). Used by `dish:maggi`.
- **`own:whey-protein` (`Whey protein powder`):** Supported by Optimum Nutrition Gold Standard (370–400 kcal, 75–80 g P, 4–8 g C, 3–4 g F) and MuscleBlaze 100% Whey / Biozyme (394 kcal, 72–80 g P, 7.5–12 g C, 3.3–6.3 g F). Set to `382 kcal, 76 g P, 8 g C, 5 g F, 0 g fibre`; micronutrients and water left blank. Used by `dish:protein-shake` and `dish:protein-shake-milk`.

### 3. North Indian recipes and portions (`dishes.csv`, `dish_items.csv`, `portions.csv`)

- Written from scratch as our own typical North Indian home and restaurant recipes and everyday Indian household portion estimates (not copied from any cookbook or third-party database). Per-food USDA portion weights (`food_portion.csv` and Foundation `foodPortions`) back non-Indian baked, egg, fruit, snack, and drink piece/cup weights.

### 4. Indian Food Composition Tables — IFCT 2017 (not used)

- **Publisher:** ICMR–National Institute of Nutrition (NIN), Hyderabad, India (*Longvah, T., Ananthan, R., Bhaskarachary, K., & Venkaiah, K., 2017*).
- **Official publisher links:**
  - Homepage: <https://www.nin.res.in/>
  - Full book viewer page: <https://www.nin.res.in/ifct_book.html>
  - Concise copy page: <https://www.nin.res.in/IFCT_concisecopy.html>
  - Official PDF linked from NIN homepage: <https://www.nin.res.in/ebooks/IFCT2017_16122024.pdf>
  - *(Note: the legacy domain `ifct2017.com` is no longer controlled by NIN and currently serves gambling spam.)*
- **Publisher terms:** Copyright © 2017 National Institute of Nutrition, ICMR, Hyderabad. Personal, research, and educational use with citation is encouraged, **however:**
  > *"No part of this publication can be stored or reproduced in any electronic format for creating a product without the prior written permission of the National Institute of Nutrition, Hyderabad."*
- **Status in Katori:** **Not included.** No IFCT 2017 files were downloaded and no IFCT 2017 numbers were copied from anywhere. Shipping IFCT values in Katori would require prior written permission from ICMR-NIN.

## What was left out and known proxy limitations

### Dropped from USDA archives

- Branded Foods, FNDDS/Survey, Baby Foods, Fast Foods, Restaurant Foods, and regional Alaska Native / Native American specialty entries.
- US commercial brands, prepared mixes, instant breakfast powders, milk substitutes, frostings, pie fillings, industrial/hydrogenated oils, obscure regional canned breads, exotic game/ostrich meats, and duplicate salted/fortified/reduced-calorie/grade/trim permutations.
- 50 Foundation Foods rows lacking `kcal` or core macros, 2 Foundation frozen-fish rows (`2747656`, `2747673`) with negative carb residuals, and 1 SR Legacy energy anomaly (`173858`, Chicken spread).

### Stand-in audit & remaining proxy caveats

- **Whole wheat atta (`usda:168893`, kept):** Checked against three Indian chakki atta labels: Aashirvaad Shudh Chakki (338–353 kcal, 10.7–12.0 g P), Pillsbury Chakki Fresh (333–366 kcal, 12.3–12.7 g P), and Fortune Chakki Fresh (340–365 kcal, 12.0–12.9 g P) — mean ~12.1 g P vs USDA `168893` (340 kcal, 13.21 g P, 2 mg Na, 3.6 mg Fe, 34 mg Ca). Retained `usda:168893` because the ~8–9% protein gap is small (within 0.3–0.5 g of Fortune/Pillsbury) and keeping USDA preserves lab-measured iron, calcium, sodium, and water.
- **Other audited stand-ins (kept):** Dry poha (`usda:169758`, 374 kcal / 7.5 g P vs Tata Sampann 361 / 6.0 g and Fortune 344–361 / 7.4 g); soya chunks (`usda:174275`, 327 kcal / 51.5 g P / 20 mg Na vs Nutrela 345–354 / 52–53 g P / 8–20 mg Na); jaggery/gur (`usda:168833`, 380 kcal / 0.1 g P vs 24 Mantra & Organic Tattva 360–385 / 0–0.4 g P).
- **Milk:** Indian toned milk has about 3 % fat and double toned about 1.5 %. USDA has neither, so the names go to the nearest row: "toned milk" to `usda:746782` (3.2 % fat), "double toned milk" to `usda:171267` (2 % fat).
- **Minor remaining proxies:** freshwater `rohu`/`katla` -> `carp` (`171952`); `pomfret` -> `butterfish` (`171951`); unripe `kathal` -> ripe jackfruit (`174687`, slightly lower protein); `khoya`/`mawa` modeled via whole milk powder + milk + ghee (gives slightly higher protein in `milk-barfi` than sugar-heavy halwai fudge); `kasuri methi` -> dried coriander leaf (`170921`); `amla` -> raw gooseberry (`173030`).

### Atwater 4/4/9 exceptions in `foods.csv`

`1,320 / 1,386` foods (**95.24%**) satisfy `4*protein + 4*carbs + 9*fat` within 15% of reported `kcal`. All 66 exceptions are expected: 36 low-kcal vegetables (fibre + plant Atwater factors), 15 high-fibre dried spices/cocoa/yeast (10–53 g fibre in USDA carbs), 7 organic-acid foods (vinegar, lemon, lime), 5 alcoholic beverages (ethanol at ~7 kcal/g), and 3 very low-kcal brewed drinks (1 kcal rounding).
