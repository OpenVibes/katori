"""Pinned everyday USDA FDC IDs and known anomaly/duplicate exclusions."""

from __future__ import annotations

# Pinned FDC IDs guaranteed to appear with plain display names.
PINNED_FOODS: dict[int, str] = {
    # Grains & flours
    168893: "Whole wheat flour (atta)",
    169761: "All-purpose wheat flour (maida)",
    174288: "Chickpea flour (besan)",
    168933: "Semolina (suji), dry",
    170688: "Bulgur (cracked wheat), dry",
    170287: "Bulgur (cracked wheat), cooked",
    168877: "Rice, white, long-grain, raw",
    169757: "Rice, white, cooked",
    169758: "Rice, white, parboiled, dry",
    169759: "Rice, white, parboiled, cooked",
    169703: "Rice, brown, long-grain, raw",
    169704: "Rice, brown, long-grain, cooked",
    168931: "Rice, white, short-grain, raw",
    168882: "Rice, white, short-grain, cooked",
    169714: "Rice flour, white",
    168898: "Rice flour, brown",
    173912: "Rice, puffed, dry",
    169742: "Rice noodles, dry",
    168914: "Rice noodles, cooked",
    168908: "Wheat noodles, dry",
    168909: "Wheat noodles, cooked",
    170290: "Corn flour, whole-grain, yellow",
    169697: "Cornmeal, whole-grain, yellow",
    169698: "Cornstarch",
    169702: "Millet, raw",
    169716: "Sorghum grain, raw",
    170682: "Amaranth grain, raw",
    170683: "Amaranth grain, cooked",
    170687: "Buckwheat flour, whole-groat",
    170685: "Buckwheat groats, roasted, dry",
    170283: "Barley, hulled, dry",
    170284: "Barley, pearled, raw",
    170285: "Barley, pearled, cooked",
    173904: "Oats, rolled, dry",
    173905: "Oats, cooked with water",
    168874: "Quinoa, dry",
    168917: "Quinoa, cooked",
    169699: "Couscous, dry",
    169700: "Couscous, cooked",
    168927: "Pasta, dry",
    169728: "Pasta, cooked",
    169717: "Tapioca, pearl, dry",
    # Baked staples
    174075: "Roti (chapati), whole wheat, commercial",
    171844: "Roti (chapati), plain, commercial",
    174076: "Paratha, whole wheat, commercial",
    171845: "Naan, plain, commercial",
    174077: "Naan, whole wheat, commercial",
    2758993: "Bread, white",
    2758994: "Bread, whole wheat",
    2758995: "Bread, multigrain",
    174915: "Bread, pita, white",
    174916: "Bread, pita, whole wheat",
    172793: "Dinner roll (pav bun), plain",
    172796: "Burger bun, plain",
    171867: "Marie biscuit",
    # Pulses & legumes
    172436: "Pigeon peas (toor dal), dry",
    172437: "Pigeon peas (toor dal), cooked",
    174256: "Mung beans (moong), dry",
    174257: "Mung beans (moong), cooked",
    169957: "Mung beans, sprouted, raw",
    174259: "Black gram (urad dal), dry",
    172427: "Black gram (urad dal), cooked",
    172420: "Lentils (masoor), dry",
    172421: "Lentils (masoor), cooked",
    173756: "Chickpeas (chana), dry",
    173757: "Chickpeas (chana), cooked",
    173800: "Chickpeas, canned, drained",
    173744: "Kidney beans, red (rajma), dry",
    175194: "Kidney beans, red (rajma), cooked",
    173758: "Black-eyed peas (lobia), dry",
    175209: "Black-eyed peas (lobia), cooked",
    172428: "Split green peas, dry",
    172429: "Split green peas, cooked",
    172425: "Moth beans (matki), dry",
    173734: "Black beans, dry",
    173735: "Black beans, cooked",
    174270: "Soybeans, mature, dry",
    174271: "Soybeans, mature, cooked",
    174275: "Soy flour, defatted (soya chunks base)",
    172448: "Tofu, firm",
    172449: "Tofu, soft",
    321358: "Hummus, plain",
    168106: "Papad, dry",
    # Dairy & plant milks
    746782: "Milk, whole (3.25% fat)",
    171267: "Milk, reduced fat (2%)",
    171269: "Milk, skim (nonfat)",
    171280: "Milk, Indian buffalo, fluid",
    171278: "Milk, goat, fluid",
    171275: "Milk, sweetened condensed",
    171276: "Milk, evaporated",
    173454: "Milk powder, whole, dry",
    171284: "Yogurt, plain, whole milk",
    170886: "Yogurt, plain, low-fat",
    170887: "Yogurt, plain, skim milk",
    171304: "Yogurt, Greek, plain, whole milk",
    170903: "Yogurt, Greek, plain, low-fat",
    170894: "Yogurt, Greek, plain, nonfat",
    172225: "Buttermilk, fluid, whole",
    172223: "Cheese, fresh, queso fresco",
    170851: "Cheese, ricotta, whole milk",
    172179: "Cheese, cottage, creamed",
    173417: "Cheese, cottage, low-fat (1%)",
    170845: "Cheese, mozzarella, whole milk",
    170847: "Cheese, mozzarella, part-skim",
    173414: "Cheese, cheddar",
    173420: "Cheese, feta",
    173418: "Cheese, cream",
    170859: "Cream, heavy whipping",
    170857: "Cream, light (table cream)",
    171314: "Ghee (clarified butter)",
    173410: "Butter, salted",
    173430: "Butter, unsalted",
    1999630: "Soy milk, unsweetened",
    1999631: "Almond milk, unsweetened",
    2257046: "Oat milk, unsweetened",
    # Eggs
    748967: "Egg, whole, raw",
    173424: "Egg, whole, hard-boiled",
    173423: "Egg, whole, fried",
    172185: "Egg, whole, plain omelet",
    172186: "Egg, whole, poached",
    172187: "Egg, whole, scrambled",
    172183: "Egg white, raw",
    172184: "Egg yolk, raw",
    # Poultry, meat, fish
    171077: "Chicken breast, skinless, raw",
    171477: "Chicken breast, skinless, roasted",
    331960: "Chicken breast, skinless, braised",
    173627: "Chicken thigh, skinless, raw",
    172853: "Chicken thigh, skinless, braised",
    173614: "Chicken drumstick, skinless, raw",
    172376: "Chicken drumstick, skinless, roasted",
    171052: "Chicken, meat only, raw",
    171054: "Chicken, meat only, roasted",
    175303: "Goat meat (mutton), raw",
    175304: "Goat meat (mutton), roasted",
    174370: "Lamb, ground, raw",
    172544: "Lamb, ground, broiled",
    174030: "Beef, ground, 90% lean, raw",
    174036: "Beef, ground, 80% lean, raw",
    168249: "Pork tenderloin, lean, raw",
    171952: "Fish, carp, raw",
    174185: "Fish, carp, cooked",
    171951: "Fish, butterfish, raw",
    174231: "Fish, butterfish, cooked",
    175122: "Fish, king mackerel, raw",
    175176: "Fish, tilapia, raw",
    175177: "Fish, tilapia, cooked",
    171955: "Fish, Atlantic cod, raw",
    171956: "Fish, Atlantic cod, cooked",
    2684440: "Fish, sockeye salmon, raw",
    334194: "Fish, light tuna, canned in water",
    175139: "Fish, sardines, canned in oil",
    175179: "Shrimp (prawns), raw",
    # Oils & fats
    172337: "Oil, mustard",
    171412: "Oil, coconut",
    171410: "Oil, peanut (groundnut)",
    171016: "Oil, sesame",
    171025: "Oil, sunflower",
    171013: "Oil, rice bran",
    171413: "Oil, olive",
    172336: "Oil, canola",
    172370: "Oil, soybean (vegetable)",
    173573: "Oil, avocado",
    # Core vegetables
    170026: "Potato, raw",
    170438: "Potato, boiled",
    170033: "Potato, baked",
    168482: "Sweet potato, raw",
    170000: "Onion, raw",
    170005: "Spring onion (scallion), raw",
    170457: "Tomato, red, raw",
    170050: "Tomato, red, cooked",
    170459: "Tomato paste, unsalted",
    170460: "Tomato puree, unsalted",
    169230: "Garlic, raw",
    169231: "Ginger root, raw",
    170497: "Chili pepper, green, raw",
    170106: "Chili pepper, red, raw",
    169986: "Cauliflower, raw",
    170397: "Cauliflower, cooked",
    170379: "Broccoli, raw",
    169975: "Cabbage, green, raw",
    169976: "Cabbage, green, cooked",
    168462: "Spinach, raw",
    169256: "Mustard greens, raw",
    168385: "Amaranth leaves, raw",
    169260: "Okra, raw",
    169261: "Okra, cooked",
    169228: "Eggplant, raw",
    169229: "Eggplant, cooked",
    168393: "Bitter gourd, raw",
    168394: "Bitter gourd, cooked",
    169232: "Bottle gourd, raw",
    168414: "Ridge gourd, raw",
    170069: "Ash gourd (waxgourd), raw",
    170483: "Drumstick pods, raw",
    170419: "Green peas, raw",
    170420: "Green peas, cooked",
    170393: "Carrot, raw",
    170394: "Carrot, cooked",
    169276: "Radish, raw",
    170465: "Turnip, raw",
    169145: "Beetroot, raw",
    169225: "Cucumber, peeled, raw",
    170427: "Bell pepper, green, raw",
    169961: "Green beans, raw",
    169141: "Green beans, cooked",
    169308: "Taro (arbi), raw",
    170071: "Yam, raw",
    168448: "Pumpkin, raw",
    169997: "Coriander leaves (cilantro), raw",
    173475: "Mint leaves (spearmint), raw",
    169251: "Mushrooms, white, raw",
    169998: "Sweet corn, yellow, raw",
    # Core fruits
    173944: "Banana, raw",
    169910: "Mango, raw",
    171688: "Apple, with skin, raw",
    169097: "Orange, raw",
    169926: "Papaya, raw",
    173044: "Guava, raw",
    169134: "Pomegranate, raw",
    167765: "Watermelon, raw",
    169092: "Muskmelon (cantaloupe), raw",
    174683: "Grapes, raw",
    169124: "Pineapple, raw",
    167746: "Lemon, raw",
    168155: "Lime, raw",
    167747: "Lemon juice, raw",
    168156: "Lime juice, raw",
    167759: "Sapodilla (chikoo), raw",
    169086: "Lychee, raw",
    174687: "Jackfruit, raw",
    173030: "Gooseberry, raw",
    170169: "Coconut meat, fresh, raw",
    168585: "Coconut meat, dried (desiccated)",
    170172: "Coconut milk, raw",
    174831: "Coconut water, unsweetened",
    167763: "Tamarind, raw",
    168191: "Dates, Medjool",
    171726: "Dates, Deglet Noor",
    168165: "Raisins, dark, seedless",
    174665: "Figs, dried",
    173021: "Figs, raw",
    # Nuts & seeds
    170567: "Almonds, raw",
    170162: "Cashews, raw",
    170187: "Walnuts, raw",
    170184: "Pistachios, raw",
    172430: "Peanuts, raw",
    172470: "Peanut butter, smooth",
    170150: "Sesame seeds, whole, dried",
    169414: "Flaxseed, whole",
    170554: "Chia seeds, dried",
    170149: "Lotus seeds, dried",
    169407: "Watermelon seeds (magaz), dried",
    170556: "Pumpkin seeds, dried",
    170562: "Sunflower seeds, dried",
    171330: "Poppy seeds",
    # Spices & pantry
    172231: "Turmeric, ground",
    170923: "Cumin seed",
    170922: "Coriander seed",
    170921: "Coriander leaf, dried",
    170924: "Curry powder (masala blend)",
    170919: "Cardamom, ground",
    171320: "Cinnamon, ground",
    171321: "Cloves, ground",
    170931: "Black pepper, ground",
    170932: "Red chili pepper (cayenne), ground",
    171323: "Fennel seed",
    171324: "Fenugreek seed",
    170929: "Mustard seed, ground",
    171326: "Nutmeg, ground",
    170934: "Saffron",
    170917: "Bay leaf, dried",
    170918: "Caraway seed",
    170926: "Ginger, ground",
    171325: "Garlic powder",
    173468: "Salt, table",
    175040: "Baking soda",
    175043: "Yeast, active dry",
    # Sweeteners, drinks, condiments, alcohol, snacks
    169655: "Sugar, white, granulated",
    168833: "Sugar, brown",
    169640: "Honey",
    170273: "Chocolate, dark (70-85% cacao)",
    169593: "Cocoa powder, unsweetened",
    173227: "Tea, black, brewed",
    171917: "Tea, green, brewed",
    171890: "Coffee, brewed, plain",
    171893: "Coffee, instant, powder",
    173647: "Water, drinking",
    169098: "Orange juice, raw",
    173933: "Apple juice, unsweetened",
    174852: "Cola, regular",
    168746: "Beer, regular",
    168749: "Beer, light",
    173190: "Wine, table, red",
    174837: "Wine, table, white",
    174815: "Distilled spirits (80 proof)",
    168556: "Tomato ketchup",
    174277: "Soy sauce",
    172237: "Vinegar, white distilled",
    173469: "Vinegar, apple cider",
    169677: "Potato chips, plain, salted",
    167558: "Tortilla chips, plain, salted",
    167959: "Popcorn, air-popped",
    167555: "Pretzels, hard, salted",
}

EXCLUDED_IDS: frozenset[int] = frozenset({
    173858,   # Chicken spread (SR Legacy kcal anomaly)
    171907,   # Malt liquor beverage
    167682,   # Pectin, liquid
    173755,   # Carob flour
    173471,   # Vanilla extract
    172803,   # Baking powder
    172238,   # Capers, canned
    172240,   # Vinegar, red wine
    2257045,  # Duplicate almond milk
    2647442,  # Foundation queso fresco (lacks B12)
    1999632,  # Baby spinach duplicate
    1999633,  # Mature spinach duplicate
    2258586,  # Mature carrots duplicate
    168568,   # Baby carrots duplicate
    1999629,  # Duplicate white button mushroom
    1999634,  # Duplicate roma tomato
    2258588,  # Duplicate green bell pepper
    2685580,  # Duplicate tomato paste
    2685582,  # Duplicate tomato puree
    2685581,  # Duplicate crushed tomatoes
    2710822,  # Duplicate baby arugula
    2710823,  # Duplicate green asparagus
    174120,   # Oolong tea (1 kcal rounding)
    174156,   # Chamomile tea (1 kcal rounding)
    170876,   # Duplicate whole milk powder
    172014,   # Duplicate pasta cooked with added salt
    168928,   # Duplicate pasta cooked without salt
    171605,   # Canned green chili sauce
    171604,   # Canned red chili sauce
    172241,   # Balsamic vinegar
    174811,   # Bottled whiskey sour mix
    171977,   # Clam canned liquid only
    174798,   # Yogurt covered candy bits
    171426,   # Soybean lecithin
    167806,   # Baobab powder
    171279,   # Human breast milk
    167530,   # Branded Gamesa crackers
    168107,   # Branded Hain rice cake
    175093,   # Fast-food cola duplicate
    2758990,  # Duplicate sweetened condensed milk
    2346386,  # Duplicate heavy cream
    2346385,  # Duplicate cream cheese
    2346384,  # Duplicate cottage cheese
    2346387,  # Duplicate sour cream
    173177,   # Sugary whey protein isolate (replaced by own:whey-protein)
    173180,   # Generic whey protein powder (replaced by own:whey-protein)
    174866,   # Malted drink mix powder
    167958,   # Oriental mix snack
    174858,   # Lemonade powder
    173230,   # Instant tea powder
    173216,   # Lemonade frozen concentrate
    174134,   # Coffee instant chicory
    174135,   # Coffee instant mocha
    169705,   # Duplicate dry oats (pinned 173904)
    2515381,  # Duplicate raw sunflower seed kernel (pinned 170562)
    169073,   # Commercial instant breakfast powder mix
    172841,   # Exotic meat: ostrich inside strip
    174907,   # Obscure US regional canned Boston brown bread
    168013,   # Duplicate multi-grain bread (pinned 2758995)
})
