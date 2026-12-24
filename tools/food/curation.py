"""Filter, deduplicate, classify, and name everyday foods from USDA archives."""

from __future__ import annotations

import re

from sources import FOUNDATION_SOURCE, RawFood

from staples import EXCLUDED_IDS, PINNED_FOODS

EXCLUDED_CATEGORIES: frozenset[str] = frozenset({
    "Baby Foods",
    "Fast Foods",
    "Restaurant Foods",
    "American Indian/Alaska Native Foods",
    "Meals, Entrees, and Side Dishes",
})

BRAND_OR_JUNK_RE = re.compile(
    r"""(?ix)
    \b(
        mcdonald|burger\s+king|wendy|kentucky|kfc|taco\s+bell|pizza\s+hut|domino|
        subway|starbucks|dunkin|cracker\s+barrel|olive\s+garden|applebee|denny|
        popeyes|chick-fil|little\s+caesars|papa\s+john|arby|hardee|carl's|sonic|
        dairy\s+queen|red\s+lobster|outback|carrabba|panda\s+express|t\.g\.i|
        archway|entenmann|hostess|little\s+debbie|interstate|george\s+weston|
        clif|powerbar|slimfast|ensure|pediasure|gerber|similac|enfamil|campbell|
        heinz|kraft|nabisco|kellogg|general\s+mills|quaker|nestle|hershey|mars|
        frito|lay's|doritos|cheetos|pringles|pepsi|coca-cola|gatorade|red\s+bull|
        monster|rockstar|mountain\s+dew|sprite|fanta|dr\s+pepper|ocean\s+spray|
        tropicana|minute\s+maid|welch|mott's|smucker|skippy|peter\s+pan|hellmann|
        miracle\s+whip|hidden\s+valley|wish-bone|newman|prego|ragu|hunt's|del\s+monte|
        green\s+giant|birds\s+eye|stouffer|lean\s+cuisine|healthy\s+choice|banquet|
        swanson|hormel|oscar\s+mayer|jimmy\s+dean|hillshire|ball\s+park|tyson|perdue|
        butterball|jennie-o|morningstar|boca|gardenburger|chobani|dannon|yoplait|
        fage|stonyfield|breyers|ben\s+&\s+jerry|haagen|dreyer|klondike|jell-o|
        cool\s+whip|velveeta|sargento|kerrygold|smart\s+balance|country\s+crock|
        parkay|crisco|mazola|wesson|bertolli|pillsbury|betty\s+crocker|duncan\s+hines|
        bisquick|aunt\s+jemima|eggo|kashi|nature\s+valley|fiber\s+one|cheez-it|
        goldfish|ritz|triscuit|wheat\s+thins|oreo|chips\s+ahoy|pepperidge|sara\s+lee|
        wonder\s+bread|oroweat|old\s+el\s+paso|ortega|tostitos|snyder|rold\s+gold|
        planters|blue\s+diamond|sun-maid|craisins|snickers|twix|kit\s+kat|reese|
        butterfinger|milky\s+way|skittles|starburst|twizzlers|haribo|toblerone|
        lindt|ghirardelli|godiva|cadbury|ferrero|nutella|uncle\s+ben|knorr|lipton|
        celestial|tazo|folgers|maxwell|nescafe|ovaltine|nesquik|swiss\s+miss|tang|
        kool-aid|crystal\s+light|snapple|arizona|powerade|pedialyte|met-rx|
        muscle\s+milk|atkins|zoneperfect|larabar|nature's\s+path|cascadian|annie's|
        amy's|keebler|sunshine|carr's|wasa|ryvita|kikkoman|la\s+choy|tabasco|
        bull's-eye|open\s+pit|lea\s+&\s+perrins|french's|grey\s+poupon|vlasic|
        progresso|maggi|goya|sazon|lawry|mccormick|budweiser|bud\s+light|coors|
        miller|michelob|corona|heineken|guinness|smirnoff|bacardi|jack\s+daniel|
        poland\s+spring|perrier|evian|aquafina|calistoga|crystal\s+geyser|pam|enova|
        natreon|texas\s+pete|smart\s+soup|house\s+foods|nutri-grain|post\s+cereal|
        usda\s+commodity|school\s+lunch|military|alaska\s+native|navajo|hopi|apache|
        shoshone|northern\s+plains|southwest\s+indian|babyfood|infant\s+formula|
        formulated\s+bar|meal\s+replacement|weight\s+loss|nutrition\s+shake|
        restaurant|fast\s+food|0%\s+moisture|industrial,|hydrogenated|
        shortening|imitation|substitute|artificial\s+sweetener|sugar\s+substitute|
        with\s+added\s+solution|mechanically\s+separated|rendered\s+fat|
        ready-to-bake|refrigerated\s+dough|dry\s+mix|from\s+mix|cake\s+mix|
        mix,\s+dry|mix,\s+powder|mix,\s+bottled|-flavor\s+drink|
        frostings?|icings?|pie\s+crusts?|pie\s+fillings?|toppings?|gravy|bouillon|
        condensed,\s+canned|ready-to-serve|frozen\s+novelties|candies,|
        chewing\s+gum|gelatin\s+desserts|puddings,\s+dry|tv\s+dinner|
        fruit\s+leather|sandwich\s+spread|cheese\s+spread|spread$|
        mayonnaise-like|mayonnaise-type|
        seaweed|spirulina|cardoon|celtuce|epazote|nopales|burdock|chicory\s+roots|
        lambsquarters|purslane|salsify|pokeberry|dandelion|fiddlehead|
        broccoli\s+raab|broccoli,\s+leaves|taro\s+leaves|new\s+zealand\s+spinach|
        lemon\s+peel|orange\s+peel|horseradish|yeast\s+extract|
        with\s+franks|with\s+added\s+salt|all\s+flavors|
        instant\s+breakfast|boston\s+brown|milk\s+substitutes?|
        ostrich|emu|bison|caribou|moose|beaver|muskrat|squirrel|opossum|raccoon|alligator|frog
    )\b
    """
)

ALLCAPS_BRAND_RE = re.compile(r"\b(?!BBQ\b|MSG\b|USDA\b|UHT\b|IPA\b|NLEA\b|TVP\b)[A-Z]{3,}\b")

MEAT_VARIANT_RE = re.compile(
    r"""(?ix)
    trimmed\s+to\s+1/[48]|trimmed\s+to\s+0"|all\s+grades|
    \b(prime|select|choice)\b|
    separable\s+lean\s+and\s+fat|
    Australian|New\s+Zealand|imported|grass-fed|enhanced|
    variety\s+meats|by-products|neck|feet|ears|tail|brain|tongue|tripe|
    heart|kidney|lungs|spleen|pancreas|thymus|chitterlings|jowl|snout|
    giblets|gizzard|back,|wing,\s+meat\s+and\s+skin|meat\s+and\s+skin|
    capons|cornish|roasting|stewing|mechanically
    """
)

DUPLICATE_QUALIFIER_RE = re.compile(
    r"""(?ix)
    with\s+salt|salted\s+butter|sodium\s+added|reduced\s+sodium|low\s+sodium|
    no\s+salt\s+added|salt\s+not\s+added|
    without\s+added\s+vitamin|with\s+added\s+vitamin\s+A\s+and|
    calcium\s+fortified|protein\s+fortified|iron\s+fortified|lactose\s+reduced|
    decaffeinated|diet,|sugar\s+free|no\s+sugar\s+added|reduced\s+sugar|
    reduced\s+fat|fat\s+free|fat-free|low\s+fat|low-fat|low\s+calorie|reduced-calorie|nonfat|
    \blight\b|\blite\b|\brich\b|
    heavy\s+syrup|extra\s+heavy\s+syrup|light\s+syrup|extra\s+light\s+syrup|
    solids\s+and\s+liquids|with\s+liquid|liquid\s+from|
    frozen,\s+unprepared|frozen,\s+cooked|canned,\s+regular\s+pack|
    canned,\s+no\s+salt|canned,\s+drained|
    prepared\s+with\s+distilled|prepared\s+with\s+milk|prepared\s+with\s+water|
    commercial(ly)?\s+prepared,\s+toasted|microwaved|reheated|
    partially\s+defatted|blanched|oil-roasted|honey\s+roasted|
    with\s+vegetables|with\s+fruit|with\s+cheese|with\s+onions|with\s+mushrooms|
    with\s+herbs|with\s+garlic|spanish\s+style|italian\s+style|mexican\s+style|
    barbecue-flavor|nacho\s+cheese|ranch-flavor|sour\s+cream\s+and\s+onion|
    enriched,\s+bleached|enriched,\s+unbleached|unenriched,\s+bleached|
    self-rising|cake\s+flour|pastry\s+flour|bread\s+flour|
    dehydrated|freeze-dried|powdered|granules|flakes|crude\b|\bbran\b
    """
)

GROUP_MAP: dict[str, str] = {
    "Cereal Grains and Pasta": "grains",
    "Breakfast Cereals": "grains",
    "Legumes and Legume Products": "pulses",
    "Dairy and Egg Products": "dairy",
    "Poultry Products": "poultry",
    "Beef Products": "meat",
    "Pork Products": "meat",
    "Lamb, Veal, and Game Products": "meat",
    "Sausages and Luncheon Meats": "meat",
    "Finfish and Shellfish Products": "fish",
    "Vegetables and Vegetable Products": "vegetables",
    "Fruits and Fruit Juices": "fruit",
    "Nut and Seed Products": "nuts",
    "Fats and Oils": "oils",
    "Spices and Herbs": "spices",
    "Baked Products": "baked",
    "Beverages": "drinks",
    "Sweets": "sweets",
    "Snacks": "snacks",
    "Soups, Sauces, and Gravies": "condiments",
}


def classify_group(food: RawFood) -> str:
    dl = food.description.lower()
    if dl.startswith(("egg,", "eggs,")):
        return "eggs"
    if dl.startswith(("butter,", "butter oil", "ghee", "lard", "margarine", "mayonnaise")):
        return "oils"
    if dl.startswith(("peanuts,", "peanut butter")):
        return "nuts"
    if "juice" in dl and "juice pack" not in dl and food.category == "Fruits and Fruit Juices":
        return "drinks"
    if dl.startswith(("chocolate syrup",)):
        return "sweets"
    if dl.startswith(("protein powder", "whey protein")):
        return "pulses" if "soy" in dl else "dairy"
    if dl.startswith(("soy milk", "soymilk", "almond milk", "oat milk", "beverages, almond milk")):
        return "dairy"
    if dl.startswith(("catsup", "ketchup", "vinegar,", "soy sauce", "pickles,", "mustard, prepared", "capers", "salad dressing", "dressing,")):
        return "condiments"
    if dl.startswith(("leavening agents", "salt, table")):
        return "spices"
    if dl.startswith(("seeds, poppy", "spices, poppy")):
        return "nuts"
    return GROUP_MAP.get(food.category, "other")


_COOKED_RE = re.compile(
    r"\b(cooked|boiled|roasted|baked|fried|braised|broiled|steamed|stewed|poached|scrambled|omelet|sauteed|grilled|toasted|popped|brewed)\b",
    re.I,
)
_DRIED_RE = re.compile(r"\b(dried|desiccated)\b|^raisins\b|^prunes\b", re.I)
_RAW_RE = re.compile(r"\b(raw|fresh)\b", re.I)
_DRY_RE = re.compile(r"\b(dry|flour|meal|powder|seed|seeds|starch|granulated|uncooked)\b", re.I)


def classify_state(desc: str, group: str) -> str:
    if group == "baked":
        return "cooked" if re.search(r"\b(toasted|baked|fried)\b", desc, re.I) else "prepared"
    if re.search(r"\b(butter|paste|tahini|hummus|milk|cream|sauce|oil)\b", desc, re.I) and group in ("nuts", "pulses", "oils", "condiments"):
        return "prepared"
    if _COOKED_RE.search(desc):
        return "cooked"
    if re.search(r"\bcanned\b", desc, re.I):
        return "canned"
    if re.search(r"\bfrozen\b", desc, re.I):
        return "frozen"
    if _DRIED_RE.search(desc):
        return "dried"
    if _RAW_RE.search(desc):
        return "raw"
    if group in ("grains", "pulses", "spices", "nuts") or _DRY_RE.search(desc):
        return "dry"
    return "prepared"


def clean_name(desc: str) -> str:
    name = re.sub(r"\s*\(Includes foods for USDA[^)]*\)", "", desc)
    name = re.sub(r",?\s*year round average", "", name, flags=re.I)
    name = re.sub(r",?\s*without salt( added)?", "", name, flags=re.I)
    name = re.sub(r",?\s*\bunenriched\b", "", name, flags=re.I)
    name = re.sub(r",?\s*\bmature seeds\b", "", name, flags=re.I)
    name = re.sub(r",?\s*broilers or fryers", "", name, flags=re.I)
    name = re.sub(r",?\s*prepared with tap water", "", name, flags=re.I)
    name = re.sub(r"^Beverages,\s*", "", name)
    name = re.sub(r"^Snacks,\s*", "", name)
    name = re.sub(r"^Alcoholic [Bb]everage,\s*", "", name)
    name = re.sub(r"^Spices,\s*", "", name)
    name = re.sub(r"^Nuts,\s*", "", name)
    name = re.sub(r"^Seeds,\s*", "", name)
    name = re.sub(r"^Game meat,\s*", "", name)
    name = re.sub(r"^Crustaceans,\s*", "", name)
    name = re.sub(r"^Mollusks,\s*", "", name)
    name = re.sub(r"\s*,\s*,+", ", ", name)
    name = re.sub(r"\s{2,}", " ", name).strip(" ,")
    if name:
        name = name[0].upper() + name[1:]
    return name


def _has_core_macros(food: RawFood) -> bool:
    if not all(food.nutrients.get(k) is not None for k in ("kcal", "protein_g", "carbs_g", "fat_g")):
        return False
    return all(v is None or v >= 0.0 for v in food.nutrients.values())


def _atwater_within_15(food: RawFood) -> bool:
    kcal = food.nutrients["kcal"]
    p = food.nutrients["protein_g"]
    c = food.nutrients["carbs_g"]
    f = food.nutrients["fat_g"]
    assert kcal is not None and p is not None and c is not None and f is not None
    calc = 4.0 * p + 4.0 * c + 9.0 * f
    if kcal == 0 and calc == 0:
        return True
    return abs(calc - kcal) / max(kcal, 1.0) <= 0.15


def _dedup_key(name: str, state: str, group: str) -> tuple[str, str, str]:
    base = re.sub(r"\([^)]*\)", "", name.lower())
    base = re.sub(
        r"\b(raw|cooked|dry|dried|fresh|boiled|drained|plain|regular|unenriched|enriched|whole-grain|commercial|solid|fluid|year|all\s+types|baby|mature|green|red|yellow|white)\b",
        "",
        base,
    )
    base = re.sub(r"[^a-z0-9]+", " ", base).strip()
    tokens = base.split()[:3]
    return (group, state, " ".join(tokens))


def _is_eligible_auto(food: RawFood, group: str) -> bool:
    if food.fdc_id in EXCLUDED_IDS or not _has_core_macros(food):
        return False
    if food.category in EXCLUDED_CATEGORIES or group == "other":
        return False
    # Keep spices strictly to pinned everyday spices so obscure dried herbs don't bloat Atwater outliers.
    if group == "spices":
        return False
    desc = food.description
    if len(desc) > 95:
        return False
    if BRAND_OR_JUNK_RE.search(desc) or ALLCAPS_BRAND_RE.search(desc):
        return False
    if group in ("meat", "poultry") and MEAT_VARIANT_RE.search(desc):
        return False
    if DUPLICATE_QUALIFIER_RE.search(desc):
        return False
    if desc.lower().startswith("alcoholic beverage"):
        return False
    if group == "condiments" and desc.lower().startswith(("soup,", "salad dressing,")):
        return False
    # For auto-selected vegetables (beyond the 50 pinned everyday veggies),
    # keep only vegetables whose Atwater general check is within 15% (roots, squash, peas, beans, etc.).
    if group == "vegetables" and not _atwater_within_15(food):
        return False
    return True


GROUP_CAPS: dict[str, int] = {
    "vegetables": 120,
    "fruit": 170,
    "grains": 135,
    "pulses": 100,
    "dairy": 105,
    "fish": 135,
    "meat": 100,
    "poultry": 55,
    "baked": 115,
    "nuts": 70,
    "spices": 30,
    "drinks": 65,
    "sweets": 55,
    "snacks": 55,
    "condiments": 30,
    "oils": 35,
    "eggs": 20,
}


def curate_foods(foundation: list[RawFood], sr_legacy: list[RawFood]) -> list[tuple[RawFood, str, str, str]]:
    """Return curated list of (RawFood, plain_name, group, state)."""
    by_id: dict[int, RawFood] = {}
    for food in sr_legacy:
        by_id[food.fdc_id] = food
    for food in foundation:
        by_id[food.fdc_id] = food

    selected: dict[int, tuple[RawFood, str, str, str]] = {}
    used_keys: dict[tuple[str, str, str], int] = {}
    group_counts: dict[str, int] = {}

    # 1. Always add pinned staples first.
    for fid, display_name in PINNED_FOODS.items():
        food = by_id.get(fid)
        if food is None or not _has_core_macros(food):
            continue
        group = classify_group(food)
        state = classify_state(food.description, group)
        selected[fid] = (food, display_name, group, state)
        used_keys[_dedup_key(display_name, state, group)] = fid
        used_keys[_dedup_key(clean_name(food.description), state, group)] = fid
        group_counts[group] = group_counts.get(group, 0) + 1

    # 2. Score and filter remaining foods.
    candidates: list[tuple[int, RawFood, str, str, str]] = []
    for food in foundation + sr_legacy:
        if food.fdc_id in selected:
            continue
        group = classify_group(food)
        if not _is_eligible_auto(food, group):
            continue
        name = clean_name(food.description)
        state = classify_state(food.description, group)
        filled = sum(1 for v in food.nutrients.values() if v is not None)
        is_fnd = 1 if food.source == FOUNDATION_SOURCE else 0
        animal_b12_bonus = 4 if (group in ("dairy", "eggs", "meat", "poultry", "fish") and food.nutrients.get("b12_ug") is not None) else 0
        fnd_bonus = 3 if (is_fnd and (group not in ("dairy", "meat") or food.nutrients.get("b12_ug") is not None)) else 0
        score = filled + animal_b12_bonus + fnd_bonus - (len(name) // 18)
        candidates.append((score, food, name, group, state))

    candidates.sort(key=lambda item: (-item[0], len(item[2]), item[1].fdc_id))

    for _, food, name, group, state in candidates:
        if group_counts.get(group, 0) >= GROUP_CAPS.get(group, 50):
            continue
        key = _dedup_key(name, state, group)
        if key in used_keys:
            continue
        if any(existing_name.lower() == name.lower() for _, existing_name, _, _ in selected.values()):
            continue
        selected[food.fdc_id] = (food, name, group, state)
        used_keys[key] = food.fdc_id
        group_counts[group] = group_counts.get(group, 0) + 1

    result = list(selected.values())
    result.sort(key=lambda item: (item[2], item[1].lower(), item[0].fdc_id))
    return result
