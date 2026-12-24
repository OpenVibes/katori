"""Per-food diet classification (veg, egg, non-veg) for USDA foods."""

from __future__ import annotations

import re

# Explicit per-food ID overrides for mixed, baked, sweet, snack, oil, and condiment foods
# where group membership alone would misclassify diet.
EXPLICIT_NON_VEG_IDS: frozenset[int] = frozenset({
    171882,  # Clam and tomato juice, canned
    167536,  # Beef jerky, chopped and formed
    167961,  # Pork skins, plain
    173160,  # Shrimp cracker
    171606,  # Fish broth
    171610,  # Sauce, worcestershire (contains anchovies)
    172345,  # Animal fat, bacon grease
    171400,  # Fat, beef tallow
    173564,  # Fat, chicken
    173571,  # Fat, turkey
    173578,  # Fish oil, sardine
    171401,  # Lard
    169599,  # Gelatins, dry powder (animal collagen)
    167995,  # Candies, marshmallows (contains gelatin)
    175019,  # Pie, mince, prepared from recipe (traditional suet/mincemeat)
    175207,  # Chili with beans, canned (contains beef)
    173731,  # Beans, baked, home prepared (USDA SR recipe includes bacon/pork fat)
})

EXPLICIT_EGG_IDS: frozenset[int] = frozenset({
    171258,  # Eggnog
    170492,  # Corn pudding, home prepared
    170092,  # Potato pancakes
    170494,  # Spinach souffle
    169755,  # Noodles, egg, dry
    169732,  # Noodles, egg, enriched, cooked
    174901,  # Bagels, egg
    172673,  # Bread, egg
    172674,  # Bread, egg, toasted
    167935,  # Bread, pan dulce, sweet yeast bread
    175027,  # Rolls, dinner, egg
    174107,  # Rolls, dinner, sweet
    172711,  # Cake, cheesecake, commercially prepared
    174939,  # Cake, fruitcake, commercially prepared
    174943,  # Cake, snack cakes, creme-filled, sponge
    172706,  # Cake, sponge, commercially prepared
    172713,  # Cookies, brownies, commercially prepared
    171847,  # Cookies, coconut macaroon
    172722,  # Cookies, fortune
    174956,  # Cookies, gingersnaps
    172724,  # Cookies, molasses
    333008,  # Cookies, oatmeal, soft, with raisins
    174966,  # Cookies, raisin, soft-type
    174973,  # Cookies, vanilla wafers
    174986,  # Cream puff shell, prepared from recipe
    174987,  # Croissants, butter
    174988,  # Croissants, apple
    174989,  # Croissants, cheese
    172753,  # Danish pastry, cinnamon
    172754,  # Danish pastry, cheese
    172756,  # Doughnuts, french crullers, glazed
    174999,  # Hush puppies, prepared from recipe
    172767,  # Muffins, blueberry
    175002,  # Muffins, corn
    172777,  # Pie, banana cream
    172783,  # Pie, egg custard
    175021,  # Pie, pecan
    172787,  # Pie, pumpkin
    172789,  # Pie, vanilla cream
    175032,  # Strudel, apple
    167981,  # Ice creams, french vanilla (egg yolk custard base)
    169060,  # Candies, nougat, with almonds (egg white)
    2758988,  # Dressing, Ranch (egg yolk mayonnaise)
})

# Explicit vegetarian overrides for meatless soy analogues whose USDA name contains meat words.
EXPLICIT_VEG_IDS: frozenset[int] = frozenset({
    169893,  # Bacon bits, meatless
    172439,  # Bacon, meatless
    169886,  # Chicken, meatless
    167719,  # Chicken, meatless, breaded, fried
    169887,  # Frankfurter, meatless
    169066,  # Luncheon slices, meatless
    169067,  # Meatballs, meatless
    174269,  # Sausage, meatless
    169068,  # Vegetarian fillets
    169888,  # Vegetarian meatloaf or patties
    174268,  # Meat extender (soy)
    167695,  # Mayonnaise, made with tofu
    172796,  # Rolls, hamburger or hotdog, plain (plain veg bun)
    172197,  # Cheese, goat, hard type (dairy)
    173433,  # Cheese, goat, semisoft type (dairy)
    173435,  # Cheese, goat, soft type (dairy)
    171278,  # Milk, goat, fluid (dairy)
    169578,  # Syrups, table blends, pancake (sugar syrup)
})

_NON_VEG_NAME_RE = re.compile(
    r"\b(beef|pork|ham|bacon|chicken|turkey|duck|goose|lamb|mutton|goat|veal|venison|"
    r"sausage|salami|bologna|pepperoni|prosciutto|chorizo|frankfurter|hot\s*dog|jerky|"
    r"fish|salmon|tuna|cod|trout|sardine|anchovy|mackerel|herring|halibut|tilapia|carp|"
    r"shrimp|prawn|crab|lobster|clam|oyster|mussel|scallop|squid|octopus|abalone|crayfish|"
    r"gelatin|lard|tallow|suet|worcestershire|pate|liver|meatball|mincemeat|broth,\s*(chicken|beef|fish))\b",
    re.I,
)

_EGG_NAME_RE = re.compile(
    r"\b(egg|eggs|eggnog|omelet|omelette|mayonnaise|custard|meringue|souffle|brioche|"
    r"quiche|french\s+toast|pancakes?|waffles?|brownies?|cheesecake|sponge\s+cake|"
    r"fruitcake|angel\s+food|pound\s+cake|chiffon|doughnuts?|donuts?|croissants?|"
    r"danish\s+pastry|cream\s+puff|eclair|macaroon|nougat|french\s+vanilla)\b",
    re.I,
)


def classify_diet(fdc_id: int, raw_desc: str, group: str) -> str:
    """Return 'non-veg', 'egg', or 'veg' for a USDA food."""
    if fdc_id in EXPLICIT_VEG_IDS:
        return "veg"
    if fdc_id in EXPLICIT_NON_VEG_IDS or group in ("meat", "poultry", "fish"):
        return "non-veg"
    if fdc_id in EXPLICIT_EGG_IDS or group == "eggs":
        return "egg"

    dl = raw_desc.lower()
    if "meatless" in dl or "vegetarian" in dl:
        return "veg"
    if _NON_VEG_NAME_RE.search(dl):
        return "non-veg"
    # Exclude "eggplant" before matching "egg"
    dl_no_eggplant = dl.replace("eggplant", "")
    if _EGG_NAME_RE.search(dl_no_eggplant):
        return "egg"
    # Baked muffins (except English muffins which are plain yeast bread) contain egg.
    if group == "baked" and "muffin" in dl and "english" not in dl:
        return "egg"
    return "veg"
