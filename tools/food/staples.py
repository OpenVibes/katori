"""Pinned everyday USDA FDC IDs (plain Indian diary names) and exclusions."""

from __future__ import annotations

# Pinned FDC IDs guaranteed to appear with plain diary-friendly display names.
# Previous lab-style names are preserved as aliases in legacy_names.py.
PINNED_FOODS: dict[int, str] = {
    # Grains & flours
    168893: "Atta (whole wheat flour)",
    169761: "Maida (refined flour)",
    174288: "Besan (gram flour)",
    168933: "Suji (semolina), dry",
    170688: "Dalia (cracked wheat), dry",
    170287: "Dalia, cooked",
    168877: "Rice, raw",
    169757: "Rice, cooked",
    169758: "Parboiled rice (poha base), dry",
    169759: "Parboiled rice, cooked",
    169703: "Brown rice, raw",
    169704: "Brown rice, cooked",
    168931: "Short-grain rice, raw",
    168882: "Short-grain rice, cooked",
    169714: "Rice flour",
    168898: "Brown rice flour",
    173912: "Puffed rice (murmura)",
    169742: "Rice noodles, dry",
    168914: "Rice noodles, cooked",
    168908: "Wheat noodles, dry",
    168909: "Wheat noodles, cooked",
    170290: "Makki atta (yellow corn flour)",
    169697: "Yellow cornmeal",
    169698: "Cornstarch",
    169702: "Bajra (pearl millet), raw",
    169716: "Jowar (sorghum), raw",
    170682: "Rajgira (amaranth), raw",
    170683: "Rajgira (amaranth), cooked",
    170687: "Kuttu atta (buckwheat flour)",
    170685: "Buckwheat groats, roasted, dry",
    170283: "Barley (jau), dry",
    170284: "Pearl barley, raw",
    170285: "Pearl barley, cooked",
    173904: "Rolled oats, dry",
    173905: "Oats porridge, cooked",
    168874: "Quinoa, dry",
    168917: "Quinoa, cooked",
    169699: "Couscous, dry",
    169700: "Couscous, cooked",
    168927: "Pasta, dry",
    169728: "Boiled pasta",
    169717: "Sabudana (sago), dry",
    # Baked staples
    174075: "Packaged whole wheat roti",
    171844: "Packaged plain roti",
    174076: "Packaged whole wheat paratha",
    171845: "Packaged plain naan",
    174077: "Packaged whole wheat naan",
    2758993: "White bread",
    2758994: "Brown bread (whole wheat)",
    2758995: "Multigrain bread",
    174925: "Toast (white bread)",
    172689: "Brown toast (whole wheat)",
    174915: "White pita bread",
    174916: "Whole wheat pita bread",
    172793: "Pav bun",
    172796: "Burger bun",
    171867: "Marie biscuit",
    # Pulses & legumes
    172436: "Toor dal, dry",
    172437: "Toor dal, cooked",
    174256: "Moong dal, dry",
    174257: "Moong dal, cooked",
    169957: "Moong sprouts",
    174259: "Urad dal, dry",
    172427: "Urad dal, cooked",
    172420: "Masoor dal, dry",
    172421: "Masoor dal, cooked",
    173756: "Chana (chickpeas), dry",
    173757: "Chana (chickpeas), cooked",
    173800: "Chickpeas, canned, drained",
    173744: "Rajma (kidney beans), dry",
    175194: "Rajma (kidney beans), cooked",
    173758: "Lobia (black-eyed peas), dry",
    175209: "Lobia (black-eyed peas), cooked",
    172428: "Matar dal (split peas), dry",
    172429: "Split green peas, cooked",
    172425: "Matki (moth beans), dry",
    173734: "Black beans, dry",
    173735: "Black beans, cooked",
    174270: "Soybeans, dry",
    174271: "Soybeans, cooked",
    174275: "Soya chunks (dry)",
    172448: "Tofu",
    172449: "Soft tofu",
    321358: "Hummus",
    168106: "Papad, dry",
    # Dairy & plant milks
    746782: "Milk, full cream",
    171267: "Milk, low fat (2%)",
    171269: "Milk, skim",
    171280: "Buffalo milk",
    171278: "Goat milk",
    171275: "Condensed milk",
    171276: "Evaporated milk",
    173454: "Whole milk powder",
    171284: "Curd (dahi)",
    170886: "Curd (dahi), low-fat",
    170887: "Curd (dahi), skim",
    171304: "Greek yogurt (hung curd)",
    170903: "Greek yogurt, low-fat",
    170894: "Greek yogurt, nonfat",
    172225: "Plain buttermilk",
    172223: "Cheese, fresh, queso fresco",
    170851: "Cheese, ricotta, whole milk",
    172179: "Cheese, cottage, creamed",
    173417: "Cheese, cottage, low-fat (1%)",
    170845: "Mozzarella cheese",
    170847: "Mozzarella cheese, part-skim",
    173414: "Cheddar cheese",
    173420: "Feta cheese",
    173418: "Cream cheese",
    170859: "Fresh cream (malai)",
    170857: "Light cream",
    171314: "Ghee",
    173410: "Salted butter",
    173430: "Unsalted butter",
    1999630: "Soy milk",
    1999631: "Almond milk",
    2257046: "Oat milk",
    # Eggs
    748967: "Raw egg",
    173424: "Boiled egg",
    173423: "Fried egg",
    172185: "Plain omelette",
    172186: "Poached egg",
    172187: "Scrambled egg",
    172183: "Egg white",
    172184: "Egg yolk",
    # Poultry, meat, fish
    171077: "Chicken breast, raw",
    171477: "Chicken breast, roasted",
    331960: "Chicken breast, braised",
    173627: "Chicken thigh, raw",
    172853: "Chicken thigh, cooked",
    173614: "Chicken drumstick, raw",
    172376: "Chicken drumstick, roasted",
    171052: "Chicken, raw",
    171054: "Chicken, roasted",
    175303: "Mutton (goat), raw",
    175304: "Mutton (goat), roasted",
    174370: "Lamb, ground, raw",
    172544: "Lamb, ground, broiled",
    174030: "Beef, ground, 90% lean, raw",
    174036: "Beef, ground, 80% lean, raw",
    168249: "Pork tenderloin, lean, raw",
    171952: "Rohu / carp fish, raw",
    174185: "Rohu / carp fish, cooked",
    171951: "Pomfret / butterfish, raw",
    174231: "Pomfret / butterfish, cooked",
    175122: "King mackerel (surmai), raw",
    175176: "Tilapia fish, raw",
    175177: "Tilapia fish, cooked",
    171955: "Fish, Atlantic cod, raw",
    171956: "Fish, Atlantic cod, cooked",
    2684440: "Salmon, raw",
    334194: "Tuna, canned in water",
    175139: "Sardines, canned in oil",
    175179: "Prawns (shrimp), raw",
    # Oils & fats
    172337: "Mustard oil",
    171412: "Coconut oil",
    171410: "Peanut oil",
    171016: "Sesame oil",
    171025: "Sunflower oil",
    171013: "Rice bran oil",
    171413: "Olive oil",
    172336: "Canola oil",
    172370: "Soybean oil",
    173573: "Avocado oil",
    # Core vegetables
    170026: "Potato, raw",
    170438: "Boiled potato",
    170033: "Baked potato",
    168482: "Sweet potato, raw",
    170000: "Onion",
    170005: "Spring onion",
    170457: "Tomato",
    170050: "Tomato, cooked",
    170459: "Tomato paste",
    170460: "Tomato puree",
    169230: "Garlic",
    169231: "Ginger",
    170497: "Green chili",
    170106: "Fresh red chili",
    169986: "Cauliflower",
    170397: "Cauliflower, cooked",
    170379: "Broccoli",
    169975: "Cabbage",
    169976: "Cabbage, cooked",
    168462: "Spinach (palak)",
    169256: "Mustard greens (sarson)",
    168385: "Amaranth leaves (chaulai)",
    169260: "Bhindi (okra), raw",
    169261: "Okra, cooked",
    169228: "Baingan (eggplant), raw",
    169229: "Eggplant, cooked",
    168393: "Karela (bitter gourd), raw",
    168394: "Karela, cooked",
    169232: "Lauki (bottle gourd), raw",
    168414: "Turai (ridge gourd), raw",
    170069: "Ash gourd (petha), raw",
    170483: "Drumstick (sahjan)",
    170419: "Green peas (matar)",
    170420: "Green peas, cooked",
    170393: "Carrot (gajar)",
    170394: "Carrot, cooked",
    169276: "Radish (mooli)",
    170465: "Turnip (shalgam)",
    169145: "Beetroot (chukandar)",
    169225: "Cucumber (kheera)",
    170427: "Capsicum (green bell pepper)",
    169961: "Green beans",
    169141: "Green beans, cooked",
    169308: "Arbi (taro), raw",
    170071: "Yam (suran), raw",
    168448: "Pumpkin (kaddu), raw",
    169997: "Coriander leaves (dhaniya)",
    173475: "Mint leaves (pudina)",
    169251: "Button mushrooms",
    169998: "Sweet corn",
    # Core fruits
    173944: "Banana",
    169910: "Mango",
    171688: "Apple",
    169097: "Orange",
    169926: "Papaya",
    173044: "Guava",
    169134: "Pomegranate",
    167765: "Watermelon",
    169092: "Muskmelon",
    174683: "Grapes",
    169124: "Pineapple",
    167746: "Lemon",
    168155: "Lime",
    167747: "Lemon juice",
    168156: "Lime juice",
    167759: "Chikoo (sapodilla)",
    169086: "Lychee",
    174687: "Jackfruit (kathal)",
    173030: "Amla (gooseberry)",
    170169: "Fresh coconut",
    168585: "Desiccated coconut",
    170172: "Coconut milk",
    174831: "Coconut water",
    167763: "Tamarind (imli)",
    168191: "Dates (khajoor)",
    171726: "Dry dates (chhuhara)",
    168165: "Raisins (kishmish)",
    174665: "Dried figs (anjeer)",
    173021: "Fresh figs",
    # Nuts & seeds
    170567: "Almonds (badam)",
    170162: "Cashews (kaju)",
    170187: "Walnuts (akhrot)",
    170184: "Pistachios (pista)",
    172430: "Peanuts (moongfali)",
    172470: "Peanut butter",
    170150: "Sesame seeds (til)",
    169414: "Flaxseed (alsi)",
    170554: "Chia seeds",
    170149: "Makhana (lotus seeds), raw",
    169407: "Melon seeds (magaz)",
    170556: "Pumpkin seeds",
    170562: "Sunflower seeds",
    171330: "Poppy seeds (khus khus)",
    # Spices & pantry
    172231: "Turmeric (haldi)",
    170923: "Cumin seeds (jeera)",
    170922: "Coriander seeds (dhania)",
    170921: "Kasuri methi (dried leaf proxy)",
    170924: "Garam masala (curry powder)",
    170919: "Cardamom (elaichi)",
    171320: "Cinnamon (dalchini)",
    171321: "Cloves (laung)",
    170931: "Black pepper (kali mirch)",
    170932: "Red chili powder",
    171323: "Fennel seeds (saunf)",
    171324: "Fenugreek seeds (methi dana)",
    170929: "Mustard seeds (rai)",
    171326: "Nutmeg (jaiphal)",
    170934: "Saffron (kesar)",
    170917: "Bay leaf (tej patta)",
    170918: "Caraway (shahi jeera)",
    170926: "Ginger powder (sonth)",
    171325: "Garlic powder",
    173468: "Table salt",
    175040: "Baking soda",
    175043: "Dry yeast",
    # Sweeteners, drinks, condiments, alcohol, snacks
    169655: "White sugar",
    168833: "Jaggery (brown sugar)",
    169640: "Honey",
    170273: "Dark chocolate (70-85%)",
    169593: "Cocoa powder",
    173227: "Black tea",
    171917: "Green tea",
    171890: "Black coffee",
    171893: "Instant coffee powder",
    173647: "Drinking water",
    169098: "Orange juice",
    173933: "Apple juice",
    174852: "Cola",
    168746: "Regular beer",
    168749: "Light beer",
    173190: "Red wine",
    174837: "White wine",
    174815: "Whiskey / spirits (40%)",
    168556: "Tomato ketchup",
    174277: "Soy sauce",
    172237: "White vinegar",
    173469: "Apple cider vinegar",
    169677: "Potato chips",
    167558: "Tortilla chips",
    167959: "Air-popped popcorn",
    167555: "Pretzels",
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
    172687,   # Duplicate toasted wheat bread (pinned 172689)
    172690,   # Duplicate whole-wheat bread (pinned 2758994)
    172688,   # Duplicate commercial whole-wheat bread (pinned 2758994)
    173143,   # Duplicate tortilla chips (pinned 167558)
    2779250,  # Duplicate puffed white rice (pinned 173912)
    2512374,  # Duplicate buckwheat flour (pinned 170687)
    2261422,  # Duplicate potato flour (already in SR Legacy 168446)
    790085,   # Duplicate whole wheat flour (pinned 168893)
})
