# Launch notes

**Repository description:** Snap the plate, see what's left. A self-hosted food diary where models name the food and tables count.

**Website:** `https://katori.servewell.site/` (Settings → Pages → GitHub Actions, custom domain)

**Topics:** `self-hosted` `food-diary` `nutrition` `indian-food` `mcp` `fastapi` `sqlite` `android` `ollama` `privacy`

**First release:** tag `v0.1.1`, title "Katori 0.1.1"

> The first public version. Take a photo of your plate; an agent or a model on your server names the foods, and Katori works out 12 nutrients from its own tables. What nobody knows is shown as unknown, not as 0.
>
> You need Docker and a private network such as Tailscale. The Android app is attached (Android 10 or newer). There is no iPhone app; the web app works in a phone's browser. One person per server. Estimates, not medical advice.

**Files the page links to** (names must stay the same in every release):
- `Katori-android.apk`: the signed release build, not the debug one
- `Katori_demo.mp4`: the 30-second film
