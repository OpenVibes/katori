# Katori for Android

Photo of the plate, phone back in the pocket. Later the numbers are there. Kotlin and Jetpack Compose, Android 10 and newer, no Google Play services, no push service. It talks only to your own Katori server.

## Build

    ./build.sh test      unit tests, screens drawn to build/shots/
    ./build.sh debug     dist/Katori-<version>-debug.apk (test hooks on)
    ./build.sh release   tests + signed APK; needs ./make-key.sh once

Needs JDK 21, the Android SDK (platform 35, build-tools 35.0.0) and Gradle 8.11. `JAVA_HOME`, `ANDROID_HOME`, `GRADLE` and `GRADLE_USER_HOME` are read from the environment.

`DemoServerTest` starts the demo server of this repository on port 8674 and stops it again. It is skipped when `../.venv` is missing, and fails when the port is taken.
`tools/record-demo.sh` records the demo's answers again for the drawn screens, after the server's objects changed.

## How it is put together

- `data/`: `Api` (the server), `Book` (everything kept on the phone, one folder per server and person), `Sync` (sends the outbox oldest first, then fetches `/bundle`), `Pictures`, `Store` (session, encrypted with the Android Keystore).
- `logic/`: no Android in it. Words, days, what is left, notifications, barcodes, and the outbox laid over the server's copy.
- `service/`: the look every 15 minutes, "Stay connected", the two reminders, notifications, the Quick Settings tile.
- `ui/`: one file per page. `Eye` is what the camera page looks through: CameraX, or a file in tests.
- `widget/`: what is left today, and the camera.

Rules worth keeping:
- A photo is a file and an entry in the outbox before the screen changes. An entry is `held` while its sheet is open; leaving the app, or Android ending it, lets it go.
- `client_id` is made on the phone, so sending twice is one meal. An entry never changes after its first try.
- Meals that wait are shown but not counted: only the server works out nutrients.
- An unknown amount is `null` and is said as "unknown", never 0.

## Test hooks (debug builds only)

    adb shell am start -n com.openvibes.katori/.MainActivity \
      --es server http://10.0.2.2:8674 --es email demo@example.com --es password demo-password-1 --es screen today
    adb shell am start -n com.openvibes.katori/.MainActivity --es screen meal:96
    adb shell am start -n com.openvibes.katori/.MainActivity --es photo /sdcard/Android/data/com.openvibes.katori/files/plate.jpg

`screen`: camera, type, scan, today, week, foods, you, waiting, settings, profile, `meal:ID`, `food:ID`. `photo` replaces the camera with a file the app can read.

## What the phone needs to allow

- Camera: asked for on the camera page. Without it, typing, the gallery and sharing still work.
- Notifications: offered after the first photo that was sent.
- Battery: on phones that stop background apps (Xiaomi, Oppo, Vivo, OnePlus, Samsung), set Katori to "Unrestricted" and allow autostart, or numbers and reminders come late.
- "Stay connected" (Settings, off at first) keeps a connection open, so numbers arrive at once. Without it the phone waits up to 9 minutes for a plate it just sent, then looks every 15 minutes.
- Tailscale has to be on to reach a server on a tailnet. Until then plates wait on the phone.

## Ten minutes on an emulator or phone

Start the demo: `python -m katori.cli demo --port 8674` in the repository. Install the debug APK. An emulator reaches it at `http://10.0.2.2:8674`; on a phone run `adb reverse tcp:8674 tcp:8674` and use `http://127.0.0.1:8674`.

1. Sign in by hand once (`demo@example.com`, `demo-password-1`). The keyboard must not cover the button.
2. Allow the camera. Close the app from the recents list and open it again: is the picture there in under a second?
3. Take a photo in portrait and one in landscape. Both must be upright on the sheet and on Today.
4. Take a photo and press the power button without tapping Send. Unlock: it must be on Today.
5. Airplane mode on. Take two photos, force-stop the app (Settings, Apps), open it: both wait. Airplane mode off: both go out, each once.
6. After the first sent photo: allow notifications. When a plate has numbers, one silent line appears. Tap "Looks right" on it, then check that the meal is confirmed.
7. Open a lunch, tap a food, tap +. The toast has "Undo"; use it. Type a weight, press Done.
8. Scan a real packet in normal kitchen light, then turn the packet sideways.
9. Share two pictures from the gallery to Katori. Long-press the icon: three shortcuts. Add the tile to Quick Settings and tap it from the lock screen. Add the widget, small and wide.
10. Settings: "Stay connected" on (small notification appears), off (gone). Lunch reminder on, time two minutes ahead, lunch deleted, screen off: it may come some minutes late.
11. Status bar, notch and gesture bar: nothing under them, readable in dark and light. Swipe back from a meal, a sheet and the send sheet.
12. TalkBack on: camera page, one meal, + and −.
