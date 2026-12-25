# Katori

Snap the plate, see what's left. Take a photo of your food; the day shows what you ate and what is left to eat.

Katori is a food diary on your own server. An agent such as Claude, or a model on the same computer, says which foods are on the plate and how much of each. **The server works out every nutrient from food tables.** No number on the screen ever comes from a model, and what nobody knows is shown as unknown, not as 0.

- Works without any agent or model too: "2 roti, 1 katori dal" is worked out by plain rules.
- "Only my server" keeps every photo on your computer.
- One person per server. Plain HTTP: keep it on a private network such as Tailscale.
- Estimates, not medical advice.

## Try it
Python 3.11 or newer:
```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[test]'
.venv/bin/katori demo            # http://127.0.0.1:8671/app/ with four made-up weeks; nothing is kept
```
Words in the demo make the other states: `[fail]`, `[slow]`, `[offline]`, `[wait]`.

## Run it
```bash
cp server/.env.example server/.env      # time zone, agent hook, alerts: everything is optional
server/deploy.sh my-server              # copies, builds, runs the tests in the image, then restarts
```
`deploy.sh` sends your `server/.env` along. Set `KATORI_TZ` before the first meal: without it the server runs in UTC, and the day and slot of a meal are saved with it. Without Docker, `KATORI_DATA=~/katori-data .venv/bin/katori serve` does the same; `KATORI_DATA` is needed there, because the default is `/data`.

Open `http://my-server:8670/app/` and make your account; that closes sign-up. The database and the photos live in the volume `katori_data`. `katori create-key --scope analyse` and `katori reset-password` work inside the container.

## Connect an agent
Settings → AI access makes a key. For Claude Code:
```bash
claude mcp add --transport http katori http://my-server:8670/mcp --header "Authorization: Bearer ktk_…"
```
An `analyse` key takes waiting meals (`pending_meals`, `take_meal`, `set_meal_items`). To have an agent start by itself for every photo, set `KATORI_AGENT_HOOK_URL`; `CONTRACT.md` section 9 has the task for PingBuddy.

## How a meal is analysed
1. A photo is saved, turned upright, stripped of its metadata, and the hook or an alert calls an agent.
2. One agent can take the meal at a time. If nobody has within 90 seconds, the local model does it.
3. Foods and amounts become grams (your own portions first), and grams become nutrients.
4. Correct a weight once ("my roti is 40 g") and Katori uses it from then on.

## The code
| | |
|---|---|
| `flow.py`, `claims.py`, `worker.py` | the path of a meal, who may answer, what runs in the background |
| `entry.py`, `plate.py`, `meals.py` | logging, one food on a plate, corrections and the trash |
| `nutrients.py`, `targets.py`, `days.py` | all sums and rounding, targets, days and what is left |
| `foods.py`, `my_foods.py`, `tables.py`, `packets.py`, `words.py` | lookup, own foods, the CSV import, barcodes, typed words |
| `log.py`, `objects.py` | changes, undo, alerts, the live stream |
| `routes*.py`, `mcp_tools.py`, `shapes.py` | REST, MCP, what requests may contain |

`pytest -n 4` runs the tests. Every worked example (T1 to T33) of `CONTRACT.md` is one. They use the small table in `tests/foods/`, never the real one.

## Data and thanks
Foods: USDA FoodData Central (public domain) and Katori's own recipes, see `data/README.md`. Packets: [Open Food Facts](https://world.openfoodfacts.org), Open Database License. Demo photos: `demo/photos/CREDITS.md`. MIT License.
