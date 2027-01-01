<p align="center"><img src="brand/icon-256.png" width="96" alt="Katori's icon: a steel ring seen from above, with a beet-coloured arc inside"></p>
<h1 align="center">Katori</h1>
<p align="center"><b>Snap the plate, see what's left.</b><br>
A food diary on your own server, made for Indian kitchens.<br>
No cloud account, no subscription, and no nutrient number that a model made up.</p>

<p align="center">
<a href="https://katori.servewell.site/"><b>Website</b></a> ·
<a href="https://github.com/OpenVibes/katori/releases/latest">Download</a> ·
<a href="#quick-start">Quick start</a> ·
<a href="#connect-an-agent">Agents</a> ·
<a href="#how-a-meal-is-analysed">How it works</a> ·
<a href="#privacy-and-security">Privacy</a>
</p>

![Today in Katori: 41 g protein left, rings for calories, protein, carbs and fat, and photo cards of the day's meals](docs/shots/web-today.png)

You want to know if there was enough protein today, but not to look up every dal and weigh every roti. So take a photo of the plate and eat. An agent such as Claude, or a model on the same computer, says which foods are on it and how much of each. **The server works out every nutrient from food tables.** No number on the screen ever comes from a model, and what nobody knows is shown as unknown, not as 0.

## What it does

**Logging**
- **Two taps.** The Android app opens on the camera. Shutter, "Send", and the numbers turn up while you eat.
- **Words work too.** "2 roti, 1 katori dal" is worked out by plain rules, without any agent or model.
- **Barcodes.** The phone reads them, the browser takes the digits. Packets come from Open Food Facts; one that isn't there can be typed from its label.
- **No signal needed.** Photos wait on the phone and go out once, never twice.

**Counting**
- **What is left, first.** Protein and calories left today, then 12 nutrients, each with a target you can set yourself.
- **Unknown is not zero.** If the paneer's iron isn't in the tables, the day says "at least 7.5 mg".
- **It learns your kitchen.** Say once that your roti is 40 g and Katori uses it from then on. "Make my version" turns the table's dal into yours.
- **Fill the gap.** Up to three foods that would reach today's protein within the calories left.
- **1,386 foods and 201 North Indian dishes**, with weights for piece, katori, glass, plate and more.

**Keeping it yours**
- **Only my server.** One switch, and no photo leaves your server, old ones included.
- **Everything can be undone.** Each change is listed with who made it, you or an agent. Deleted meals stay in the trash for 30 days.

| | |
|---|---|
| ![A lunch with its foods; the roti is open to change its count and weight](docs/shots/web-meal.png) | ![The week: averages and a bar of protein for each day](docs/shots/web-week.png) |
| A meal. Change how many, or what one weighs. | The week. Today isn't counted until it is over. |
| ![To reach your protein: paneer, rajma or an omelette, each with its numbers](docs/shots/web-gap.png) | ![Make my version of Dal tadka, with a slider from thinner to richer](docs/shots/web-my-version.png) |
| Three foods that fit what is left. | Your own dal, thinner or richer than the table's. |

<sub>Screenshots show the demo: a made-up person and four made-up weeks.</sub>

## Quick start

**Look at it first.** You need Python 3.11 or newer. The demo keeps nothing.
```bash
git clone https://github.com/OpenVibes/katori && cd katori
python3 -m venv .venv && .venv/bin/pip install -e '.[test]'
.venv/bin/katori demo
```
Open `http://127.0.0.1:8671/app/` and sign in with the name and password it prints. The demo never calls a model: every photo gets the same answer. Words with a photo show the other states: `[fail]`, `[slow]`, `[offline]`, `[wait]`.

**Run it for real.** You need Docker with Compose v2 on a machine that stays on, and a private network such as Tailscale.

1. Copy the settings and set your time zone in `.env`. Do this before the first meal: the day and slot of a meal are saved with it, and without a setting the server runs in UTC.
   ```bash
   cd server
   cp .env.example .env
   ```
2. Start it.
   ```bash
   docker compose up -d --build
   ```
3. Open `http://<server>:8670/app/` and make your account. **The first account is the admin's.** Anyone else can make an account too; new accounts start with nothing switched on until an admin lets them in under Settings → People.

The database and the photos live in the volume `katori_data`. `katori admin`, `katori create-key --scope analyse` and `katori reset-password` work inside the container.

**From another computer:** `server/deploy.sh my-server` copies the project over SSH, builds, runs the tests in the image and only then restarts. It sends your `server/.env` along.

**Without Docker:** `KATORI_DATA=~/katori-data .venv/bin/katori serve`. `KATORI_DATA` is needed there, because the default is `/data`.

## Accounts

- The first account is the admin (owner). Sign in and Create account both stay on the front page, and a new account never gets admin rights by itself.
- Katori holds one shared diary. Because it is health data, new people start with **nothing** switched on. Under **Settings → People** an admin chooses what each person may use (**See the diary**, **Write in the diary**, **Agent keys**), makes somebody an admin, gives out a new password, or switches an account off. The server refuses what is switched off, in the web app and for that person's agent keys.
- **Single sign-on** works with any OpenID Connect server such as Latchwell. People are recognised by that server's own id for them, never by their email alone: if an account with the same email already exists here, its password is asked once to connect the two. Passwords keep working beside it. The callback address is `http://<server>:8670/api/v1/auth/sso/callback`.

From the server:

```bash
docker compose -f server/docker-compose.yml exec api katori admin list
docker compose -f server/docker-compose.yml exec api katori admin give mira@example.com
docker compose -f server/docker-compose.yml exec api katori admin password mira@example.com
```

## Connect an agent

Settings → AI access makes a key. It is shown once. For Claude Code:
```bash
claude mcp add --transport http katori http://<server>:8670/mcp --header "Authorization: Bearer ktk_…"
```

| Key | Can | MCP tools |
|---|---|---|
| `read` | read | `day` `range_summary` `list_meals` `get_meal` `pending_meals` `lookup_food` `profile` `changes` |
| `analyse` | also answer meals | `take_meal` `set_meal_items` `suggest` `undo` |
| `full` | also log and correct | `log_meal` `log_weight` `set_profile` |

An answer is food and amounts. One with calories in it is refused: "Nutrient numbers aren't accepted. Send food and grams."

Time ranges (`from`, `to`, `by`) and the `changes` feed follow [`docs/CHANGES.md`](docs/CHANGES.md), supporting dates, date-times, and words such as `yesterday`, `last 7 days`, `last 24 hours`, `last week` and `last month` over both REST and MCP (with `limit` up to 200).

To have an agent start by itself for every photo, set `KATORI_AGENT_HOOK_URL`. Section 9 of [`CONTRACT.md`](CONTRACT.md) has the task for PingBuddy.

No agent? Point `KATORI_OLLAMA_URL` at [Ollama](https://ollama.com) with a model that can read images. With neither, typing and barcodes still work.

## Settings

All optional, in `server/.env`. The full list is in section 2 of [`CONTRACT.md`](CONTRACT.md).

| Variable | Default | What it does |
|---|---|---|
| `KATORI_TZ` | `UTC` | decides which day a meal belongs to; `.env.example` has `Asia/Kolkata` |
| `KATORI_BIND`, `KATORI_PORT` | `0.0.0.0`, `8670` | where it listens |
| `KATORI_DATA` | `/data` | database, secret and photos |
| `KATORI_PUBLIC_URL` | empty | address in photo links for agents; empty means the one they called |
| `KATORI_OLLAMA_URL` | `http://127.0.0.1:11434` | the local model's server; empty means no local model |
| `KATORI_LOCAL_MODEL` | `qwen3.5:9b` | must read images |
| `KATORI_AGENT_HOOK_URL`, `KATORI_AGENT_HOOK_TOKEN` | empty | called for each new photo |
| `KATORI_AGENT_WAIT_S` | `90` | how long an agent has before the local model takes over |
| `KATORI_BARCODES` | `on` | look packets up at Open Food Facts |
| `KATORI_REGISTRATION` | `open` | `closed` stops new accounts, including by single sign-on |
| `SSO_URL` | empty | OpenID Connect server address; shows "Continue with single sign-on" |
| `SSO_CLIENT_ID`, `SSO_CLIENT_SECRET`, `SSO_NAME` | `katori`, empty, `single sign-on` | client settings and button label for single sign-on |
| `NOTIFY_URL`, `NOTIFY_KEY` | empty | alerts to Pingdesk; both are needed |

## How a meal is analysed

```
photo ──► turned upright, metadata removed ──► saved
                                                 │
                     hook or alert ──► agent ────┤  one at a time
                     nobody in 90 s ──► local model
                                                 │
                           "2 roti, 1 katori dal"  (food and amount, never numbers)
                                                 │
        your portions, then the tables ──► grams ──► 12 nutrients ──► what is left
```

1. A photo is saved, turned upright, stripped of its metadata, and the hook or an alert calls an agent.
2. One agent can take the meal at a time. If nobody has within 90 seconds, the local model does it.
3. Foods and amounts become grams (your own portions first), and grams become nutrients.
4. Correct a weight once ("my roti is 40 g") and Katori uses it from then on.

## Privacy and security

- **Plain HTTP.** Keep it on a private network such as Tailscale or WireGuard, and firewall port 8670 from the internet.
- **What leaves the server:** the photo, to your agent and so to its provider, unless you choose "Only my server". A barcode's digits, to Open Food Facts. A call to the hook or to Pingdesk, if you set one. No telemetry.
- **Secrets.** Passwords are stored with scrypt, keys and sessions as hashes. Keys can be revoked one by one.
- These are estimates, not medical advice.

## Android app

`Katori-android.apk` is on the [releases page](https://github.com/OpenVibes/katori/releases/latest). Android 10 or newer, no Google Play services. It talks to your server and to nothing else. Reminders are off until you turn them on. Building it is described in [`android/README.md`](android/README.md).

<p>
<img src="docs/shots/phone/shot-1.png" width="24%" alt="Today on the phone">
<img src="docs/shots/phone/shot-2.png" width="24%" alt="A meal on the phone">
<img src="docs/shots/phone/shot-3.png" width="24%" alt="The week on the phone">
<img src="docs/shots/phone/shot-5.png" width="24%" alt="Foods on the phone">
</p>

There is no iPhone app; the web app works in a phone's browser. There is no exercise log, no second person and no sharing.

## Development

The server is FastAPI and SQLite. The web app is plain JavaScript, there is no build step.
```bash
.venv/bin/pytest -n 4
```
Every worked example (T1 to T33) of `CONTRACT.md` is a test. They use the small table in `tests/foods/`, never the real one.

| In `katori/` | |
|---|---|
| `flow.py`, `claims.py`, `worker.py` | the path of a meal, who may answer, what runs in the background |
| `entry.py`, `plate.py`, `meals.py` | logging, one food on a plate, corrections and the trash |
| `nutrients.py`, `targets.py`, `days.py` | all sums and rounding, targets, days and what is left |
| `foods.py`, `my_foods.py`, `tables.py`, `packets.py`, `words.py` | lookup, own foods, the CSV import, barcodes, typed words |
| `log.py`, `objects.py` | changes, undo, alerts, the live stream |
| `routes*.py`, `mcp_tools.py`, `shapes.py` | REST, MCP, what requests may contain |

More: [`CONTRACT.md`](CONTRACT.md) (API and rules) · [`docs/PRODUCT.md`](docs/PRODUCT.md) (every screen) · [`docs/BRAND.md`](docs/BRAND.md) · [`data/README.md`](data/README.md) (the food tables)

## Licence and thanks

[MIT](LICENSE). Foods come from USDA FoodData Central (public domain) and Katori's own recipes. Packets come from [Open Food Facts](https://world.openfoodfacts.org), under the Open Database License.

Photos in the screenshots, all made smaller: [Indian Thali meal](https://commons.wikimedia.org/wiki/File:Darjeeling,_India,_Indian_Thali_meal.jpg) by Vyacheslav Argenberg ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0)), [Durvillaea poha](https://commons.wikimedia.org/wiki/File:Durvillaea_poha-2.jpg) by John Barkla ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0)), [Chai and Poha](<https://commons.wikimedia.org/wiki/File:Chai_and_Poha_(49790581431).jpg>) by Ajay Suresh ([CC BY 2.0](https://creativecommons.org/licenses/by/2.0)). The demo's other photos: [`demo/photos/CREDITS.md`](demo/photos/CREDITS.md).

Katori is not affiliated with Anthropic, Tailscale, Ollama, USDA or Open Food Facts.
