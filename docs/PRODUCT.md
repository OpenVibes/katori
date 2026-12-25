# Katori, screen by screen

The exact words are in "quotes"; `CONTRACT.md` says what is behind them. Web and phone have the same screens and words; differences are marked **Phone** and **Web**.

## Words used everywhere
- Amounts: "435 kcal", "18 g protein", "2 roti · 90 g", "1 katori · 150 g". kcal whole, grams as the server sends them, without ".0".
- Known in part: "at least 2.7 mg". Not known: "unknown". Never "0", "–" or an empty space for unknown.
- Left: "66 g left". When `left` is null (a food with an unknown value was eaten): "at least 18 g eaten" and the target, no number for what is left; once the known total reaches the target, it is reached. Over: "12 g over" (aim, quiet text) or "400 mg over the limit" (max, *warn*).
- Units: "piece" is left out in lists ("2 roti", not "2 pieces roti"); the others are written: "1 katori dal tadka".
- Status of a meal: "Looking at your photo…", "Estimate", "Confirmed", "Couldn't analyse", **Phone** "Waiting to send".
- Confidence, as the dot's label: "sure", "fairly sure", "not sure".
- Times: "13:05"; other days "Yesterday", "Thu 24 Dec".
- Every action with an effect shows a message for 6 s with "Undo" when it can be undone. One message at a time.

## Getting around
**Web:** top bar with the wordmark, "Today", "Week", "Foods", an "Add meal" button and the account menu ("Profile", "Settings", "Sign out"). Under 720 px the sections become a bar at the bottom. Keys: `A` add meal, `←` `→` day before and after, `Enter` in an open meal = "Looks right", `⌘K`/`Ctrl K` jump to a day, meal, food or page, `Esc` close.
**Phone:** opens on the camera. Bar at the bottom: "Today", camera (large, middle), "Week", "You". "You" holds profile, foods, settings. Back from anywhere goes to the camera, then leaves the app.

## First start
1. **Phone** "Your server": address field, hint "http://my-server:8670", "Connect". Errors: "Nothing answers at this address. Is Tailscale on?", "Something answers there, but it isn't Katori."
2. No account on the server yet: "Make your account": name, email, password ("At least 10 characters"), "Make account". Otherwise "Sign in": email, password, "Sign in"; error "Email or password is wrong."
3. "About you": sex ("Female", "Male", "Other": hint "Used only for the energy formula"), year of birth, height in cm, weight in kg, activity, goal, diet. Activity choices: "Mostly sitting", "Light: on your feet a bit", "Moderate: sport 3–5 times a week", "Active: sport most days", "Very active: hard work or sport every day". Goal: "Lose", "Keep", "Gain", then "¼ kg", "½ kg", "¾ kg a week". Diet: "Veg", "Veg and egg", "Everything".
   Below, live: "2556 kcal · 84 g protein a day" and "How this is worked out" (opens the formula lines; `PATCH /profile?dry=1`).
   Then, **the only time it is said**: "These are estimates, not medical advice. You can set your own numbers at any time." Buttons "Start" (sets `note_seen`) and "Later" (also sets it; targets stay empty).
4. **Phone** asks for the camera when the camera first opens, for notifications after the first photo is sent.

## Camera (phone, the first screen)
Full-screen viewfinder; at the top a thin line "66 g protein left · 2121 kcal" (tap: Today; with unknown values "at least 18 g protein eaten"); below, the shutter, gallery on its left, "Type" and "Scan" on its right.
- **Shutter:** takes the photo and shows the send sheet: photo, one field "Anything to add? 2 roti, dal, less oil" (keyboard stays closed until tapped), slot and time ("Lunch · 13:05", tap to change), "Send", "Retake". Back = Retake.
- **Send:** closes at once to the camera with "Sent. Looking at your photo…", or offline "Saved. It goes out when your server is reachable." Two taps from opening the app to done.
- **Gallery:** the system photo picker, then the same sheet with the photo's own time.
- **Type** and **Scan:** the Add sheet below, on that tab.
- No camera permission: "Katori needs the camera to see your plate." with "Allow camera" and "Type instead".
- Photos waiting: a line above the shutter "2 waiting to send" (tap: list with "Send now", and per photo "Delete").

## Add a meal (sheet; on the web the "Add meal" button)
Slot and time on top, preset. Tabs:
- **Photo** (**Web**): "Drop a photo of your plate, or choose one", field for words, "Send". A photo dropped anywhere on any page opens this sheet with it. A file the browser can't use: "Use a JPEG, PNG or WebP photo." Over 15 MB, when it can't be shrunk: "This photo is over 15 MB."
- **Type:** field "1 banana, 1 glass milk", "Add". Under it chips: "Yesterday's lunch · 435 kcal" (same slot, if there is one), favourites, then the foods you eat most. A chip adds at once.
- **Scan:** **Phone** scans the barcode, shows "Name · per 100 g: 389 kcal, 17 g protein", amount field preset with the packet's serving (`serving_g`), empty without one, "Add". **Web** has a field for the digits. Not found: "This packet isn't in Open Food Facts." with "Add it from the label" (new food form, code kept as an alias) and "Take a photo instead". No connection to it: "Couldn't reach Open Food Facts. Try again later."
- Words that match no food are sent for analysis: "Looking up what you ate…".

## Today
From top to bottom:
1. **Day line:** "Today", arrows, date (tap: calendar). Right: "1 estimate" when there are any (tap: scrolls to the first).
2. **Left today:** the big number is protein: "66 g protein left"; next to it "2121 kcal left". With unknown values: "At least 18 g protein eaten" and small "of 84 g · 1 food unknown". Reached: "Protein reached · 88 of 84 g".
3. **Four rings:** Calories, Protein, Carbs, Fat, under each "18 of 84 g", or "at least 18 of 84 g". Tap: the nutrient sheet, all 12 nutrients with total, target, and which meals they came from; unknown ones say "unknown in 2 foods".
4. **Fill the gap** (when `gap` isn't null): title "To reach your protein", under it the server's `gap.text`, up to 3 rows "Paneer, 150 g · 27 g protein · 450 kcal". Tap a row: "Add to today?" with the amount, "Add". An agent's suggestion below, "Claude: No vegetables yet today." with its foods and "Dismiss". Hidden when nothing is left to suggest.
5. **Meals:** photo cards, newest first: photo, "Lunch · 13:05", the foods, "435 kcal · 18 g protein", status. Without a photo: a plain panel with the foods in larger type, no stand-in picture.
6. **Water:** "750 ml drunk" and "+ Glass" (250 ml, one tap, Undo). Long press or right-click: "Small 150", "Bottle 500", "Other…".

- **Empty day:** rings at 0 and "Nothing yet today." with "Take a photo" (**Web** "Add meal"). A past day: "Nothing logged on this day."
- **No profile:** in place of 2 and 4: "Tell Katori your weight and height to see what's left." with "Set targets". Totals and meals work.
- **Loading:** the stored day at once (**Phone**), else grey shapes of rings and two cards; no spinner on the whole page.
- **Offline, Phone:** line under the day line "Offline · as of 12:40". **Web:** "Can't reach the server. Trying again…"; buttons that need it are off.
- **A meal being analysed:** the card shows the photo and one line for what is happening: "Looking at your photo…" (asked or taken), "The model on your server takes over at 13:10" (after 30 s without an agent, when `local_at` is set), "In line for the model on your server" (local queue), "The model on your server is looking…" (local). When done, foods and numbers appear in place and the rings fill.
- **Failed card**, reason and what to do:

| Reason | Words | Buttons |
|---|---|---|
| `not_food` | "No food found in this photo." | "Type it", "Try again", "Delete" |
| `unreadable` | "The photo is too dark or blurred." | "Type it", "Try again", "Delete" |
| `no_answer` | "No agent answered." | "Use the model on my server", "Ask again" (not in "Only my server"), "Type it" |
| `local_unavailable` | "The model on your server isn't running." | "Try again", "Ask an agent" (if `works_now.agent_hook` or `works_now.alerts`, and not in "Only my server"), "Type it" |
| `local_failed` | "The model couldn't read this one." | "Try again", "Ask an agent" (as above), "Type it" |
| `barcode_unknown` | "This packet isn't in Open Food Facts." | "Add it from the label" (digits from `Meal.barcode`, then "Try again" by itself), "Type it", "Delete" |
| `barcode_unreachable` | "Couldn't reach Open Food Facts." | "Try again", "Delete" |

"Use the model…" is only offered when a local model works; "Type it" opens the meal with the search field ready; the first food added settles the meal. An old analysis can't change it afterwards.

## Meal
Photo on top (tap: full size), "Lunch · Today, 13:05" (tap: change slot or time), status tag, totals of the four main nutrients, then the foods.
- **A food:** dot, "Roti", "2 piece · 90 g", "270 kcal · 9 g protein". Tap opens it in place:
  - **How many:** − 2 + (steps of 1; of ½ for katori, bowl, glass, cup, plate), the unit (tap: the food's units).
  - A food with a weight only (`unit` null): no − 2 +, but "Choose a unit"; after that they appear.
  - **Weight:** "90 g" field; under it "45 g each" (not without a unit).
  - "Swap" (the search field, preset with the food's name), "Delete", "All nutrients".
  - Numbers follow as soon as the server answers (sent 400 ms after the last tap). Failing: the old number comes back with "Couldn't save that. Try again."
- **After a new weight:** "From now on your roti is 40 g." with "Just this time" (undoes only the learning) and "Undo" (undoes both). If something newer was learned since, the server's sentence says why it can't be undone. When it replaces another: "Your roti is now 50 g, was 40 g."
- **A food that isn't in the tables:** "Jackfruit curry · 150 g · nutrients unknown" with "Find it" and "Make it a food".
- **Unknown values** in totals: "at least 2.7 mg iron (1 food unknown)".
- "Add a food": search field, results with kcal and protein per usual amount; tap adds that amount.
- The analyser's note, in quotes under the foods with its name: "Claude: Couldn't see under the rice".
- **"Looks right"**, the main button while it is an estimate → "Confirmed". Afterwards the button is gone; changes stay possible.
- Menu "⋯": "Analyse again" (asks when foods were changed: "This replaces your changes." "Analyse again" / "Keep them"), "Log this again" (today, now), "Save as favourite" (name, preset with the title), "Delete" (Undo; "It stays in the trash for 30 days.").
- While it is analysed: the photo, the waiting line, "Type it instead".
- Your words show as "You said: 2 roti, dal".
- **Phone, offline:** everything readable; controls are off with "Connect to change this meal."
- Changed elsewhere while open: numbers update in place, an open field keeps what is being typed.

## Week
Switch "Week" / "Month", arrows. Never further than today.
1. "Average a day": calories, protein, carbs, fat against target ("at least 71 g" when some food was unknown), and "from 6 days with meals". Under it "Today isn't counted yet."
2. Bars per day for protein with today's target as a line; tap a nutrient's name to change it. Days without meals: no bar and "nothing logged" when touched. Days with estimates have a dashed top.
3. "4 days in a row with enough protein" (at least 90 % of the target). None: the line is hidden.
4. **Weight:** dots for each entry, a line for the 7-day average, "70.0 kg", "Add weight" (one field, preset with the last value, "Save"). Then: "Targets updated: 2587 kcal, 86.4 g protein."
5. "Eaten most": five foods with how often. Tap: the food.
Empty: "Log a few meals and your averages show up here."

## Foods
Search field over everything. Without a search: "My portions" ("Roti, piece: 40 g", tap to change, "Forget"), "My foods", "Favourites" (tap: "Log now", "Delete").
- **A food's page:** per 100 g and per usual amount, all 12 nutrients, where the numbers come from ("Katori recipe from USDA ingredients: home style, 1 tbsp ghee for 4"), my portions, "Make my version".
- **Make my version:** name "Home dal", slider "Thinner … As in the table … Richer" (0.5–1.5) with the numbers below (`POST /foods?dry=1`). "Save".
- **New food from a label:** name, "per 100 g": calories (needed), protein, carbs, fat, and "More" for the rest; hint "Leave empty what the label doesn't say." Weight of one piece or serving (optional). "Save".
- Empty: "Correct a weight once and it shows up here." No results: "No food called 'xyz'." with "Make it a food".

## Profile
The fields of "About you", all saved when changed. "Your targets": each nutrient, value and where it comes from ("1.2 g × 70 kg", "your own number"). Tap: "Use my own number" (field) or "Back to the formula". "Protein per kg" and "Carbs / fat split" as sliders. "How this is worked out" opens the formula lines. A number that can't work is refused with the server's sentence ("300 kcal can't hold 84 g protein."), also while previewing; `warnings` show as a line in *warn* above the targets. Under 18: "The energy formula is for adults, so there is no calorie target under 18. You can set your own number." A goal under resting energy: "Kept at your resting energy, 1277 kcal."
Changing anything: "Targets updated from today."

## Settings
- **Who looks at your photos:** "An agent, then my server" (default), "An agent only", "Only my server". Under it always: "Agents such as Claude or Codex send the photo to their provider. With 'Only my server' no photo leaves it, old ones included." Then what works now: "Agent hook: set / not set", "Alerts: on / off", "Model qwen3.5:9b: ready / not reachable (reason)".
  Choosing "Only my server" applies at once: "Agents can't see your photos any more." Leaving it asks first: "Agents will be able to see your photos, also the ones from before." "Allow" / "Keep them here".
  Choosing something that can't work now: "No agent is set up yet, so your server's model does it." / "The model isn't running, so photos will wait."
- **AI access:** keys with name, scope ("Can read", "Can analyse meals", "Can do everything"), last use, "Revoke". "New key" shows it once: "Copy it now, it isn't shown again.", with ready commands for connecting an agent over MCP.
- **Reminders** (off at first): "No lunch by 15:00", "The day at 21:30", each with a time. **Web** adds "Sent by the phone app."
- **What changed:** list of changes by day with who ("You, phone", "Claude"), filter, "Undo". **Trash:** meals with "Restore", "Delete forever" ("The photo is removed for good."; its words go from this list too, where it then says "Deleted for good").
- **Account:** name, change password ("At least 10 characters"), "Sign out everywhere" ("This also turns off all keys."). **Phone:** server address, version.

## Phone only
- **Notifications:** result "Lunch: 435 kcal, 18 g protein" with "66 g protein left today" (tap: the meal; button "Looks right"). Failed: "Lunch: couldn't analyse the photo". Sending failed for good: "One meal wasn't accepted" (tap: the waiting list). No notification for a meal whose screen is open.
- **Reminders:** "No lunch logged yet" (tap: camera). "Today: 1980 kcal, 71 of 84 g protein" and, if the server had one for today, the agent's sentence.
- **Widget** (4×2, small 2×2): the four rings (small: protein only), "66 g left", camera button. Older than today: "Open to update". Signed out: "Sign in".
- **Sharing a photo** to Katori from another app opens the send sheet.
- **Another account or server:** waiting meals belong to where they were made: "2 meals are waiting for your other server." with "Delete" (they go out when you sign in there again).
- **Signed out by the server:** "Sign in again to send 2 waiting meals."; nothing waiting is lost.

## Decided (the plan's open questions, and gaps)
1. **Water: yes**, one tap for a glass. **Exercise: no**; the activity level covers it.
2. **Evening note:** the app sends numbers only. An agent may leave one sentence through `suggest`, and it is shown with them. No extra agent run each evening.
3. **Sharing a day: no.** One person per server.
4. Estimates count at once. Confirming is one tap and never required.
5. A corrected weight is remembered without asking, with a way back; a corrected count isn't.
6. My portion beats the analyser's grams when it names the same food and unit.
7. The app works without any profile, agent or model: typed foods from the tables always work.
8. Iron, calcium, B12, vitamin D and sugar are shown without a target until you set one.
9. Agents can also log a meal you tell them about ("I had 2 eggs"); this is the one tool the plan didn't list.
10. In "Only my server" agents still read names, amounts and days, never photos.
