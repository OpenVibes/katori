// A few rows of Katori's own tables (data/*.csv), worked out per 100 g the way the server does it.
// The order of the numbers is the order of NUTRIENTS; `partly` names the nutrients some ingredient has no value for.
export const NUTRIENTS = [
  ["kcal", "Calories", "kcal", 0], ["protein_g", "Protein", "g", 1], ["carbs_g", "Carbs", "g", 1], ["fat_g", "Fat", "g", 1], ["fibre_g", "Fibre", "g", 1], ["sugar_g", "Sugar", "g", 1],
  ["sodium_mg", "Sodium", "mg", 0], ["iron_mg", "Iron", "mg", 1], ["calcium_mg", "Calcium", "mg", 0], ["b12_ug", "B12", "µg", 2], ["vitd_ug", "Vitamin D", "µg", 2], ["water_g", "Water", "g", 0],
];
export const FOODS = {
  roti: { id: "dish:roti", grams: 35, per100: [261.5385, 10.1615, 55.3615, 1.9231, 8.2308, 0.3154, 301.6769, 2.7718, 27.8385, 0.0, 0.0, 30.5208], partly: [] },
  dal: { id: "dish:dal-tadka", grams: 150, per100: [109.8612, 4.9683, 15.7718, 3.3754, 3.7023, 0.9596, 362.3194, 1.6546, 39.3755, null, null, 74.0496], partly: ["sugar_g", "b12_ug", "vitd_ug"] },
  rice: { id: "usda:169757", grams: 150, per100: [130.0, 2.69, 28.17, 0.28, 0.4, 0.05, 1.0, 0.2, 10.0, 0.0, 0.0, 68.44], partly: [] },
  curd: { id: "usda:171284", grams: 150, per100: [61.0, 3.47, 4.66, 3.25, 0.0, 4.66, 46.0, 0.05, 121.0, 0.37, 0.1, 87.9], partly: [] },
  palak: { id: "dish:palak-paneer", grams: 150, per100: [169.7982, 8.6303, 6.0542, 12.902, 1.7852, 2.5166, 354.125, 1.7771, 239.5554, 0.0051, 0.0514, 51.2642], partly: ["sodium_mg", "iron_mg", "b12_ug", "vitd_ug", "water_g"] },
};
/** The demo's made-up person: 61 kg, 1.2 g of protein for each. */
export const TARGET = { protein_g: 73.2, kcal: 1540 };
