# Drehwerk

DIY deck with 1–8 rotary encoders and optional 8-LED WS2812 rings, used as a device in
OpenDeck (github.com/nekename/OpenDeck) on Linux.

## Working rules
- Talk to the user in German. Everything visible on GitHub (code comments, commits, PRs,
  issues, README, descriptions) is written in English.
- The author pseudonym for publishing is JackOfMostTraits.

## Layout
- `firmware/drehwerk/` – Arduino sketch; all user settings live in `config.h`
- `platformio.ini` – PlatformIO project for VS Code (`src_dir` points at the sketch folder); envs `pico` (default), `esp32`, `xiao_m0`
- `.vscode/extensions.json` – recommends the PlatformIO IDE extension
- `io.github.jackofmosttraits.drehwerk.sdPlugin/` – OpenDeck plugin (Python standard library
  only, Linux only) with five dial actions: Volume, Scroll wheel (virtual mouse via /dev/uinput)
  and the meta actions Action list, Switch dials and Custom dial (rotate / press / long press).
  Meta actions can only combine the plugin's own building blocks ("specs": volume, scroll, mute,
  click, set default device, command), not other plugins' actions. Inspectors use `sdpi.css`
  (mimics the built-in OpenDeck look) and `spec.js` (shared spec editors)
- `case/drehwerk_case.scad` – parametric OpenSCAD case (tilted top panel, Pico compartment, lid, `fit_test` tile);
  `use_window` adds diffuser windows (part `window`, for translucent resin, panel gets 6.3 mm thick);
  KY-040 hole positions and body height are estimates from the product picture and still need measuring
- `tests/run.sh` – host tests with Arduino stubs, fake OpenDeck, fake board and fake wpctl

## Serial protocol (115200, newline terminated)
- board -> host: `HELLO DREHWERK 1 <count>`, `R <i> <ticks>`, `B <i> <0|1>`
- host -> board: `?`, `L <i> <percent|-1> <muted>` (bar), `S <i> <index> <count>` (selection of up to
  RING_LEDS items, one LED each), `H <brightness>`

## OpenDeck notes (checked against upstream commit 010bee1)
- Device namespace `jk`; device ids must start with it.
- Device plugin sends `registerDevice`, `encoderChange`, `encoderDown`, `encoderUp`,
  `deregisterDevice`. See `src-tauri/src/events/` upstream.
- A device plugin only gets rendered images for dials, not values. That is why the plugin
  ships its own Volume action, which drives wpctl/pactl and the rings. Volume can target the
  default device, any pactl sink/source (virtual ones included) or an app.

## Hardware
- Target board: Raspberry Pi Pico (earlephilhower Arduino core). First build: 4x KY-040,
  `+` on 3V3, pins CLK/DT/SW = GP0-2, 3-5, 6-8, 9-11; ring data GP28.
- Rings are not ordered yet: `USE_RINGS` is 0. The candidate ring has 8 LEDs, 12 mm inner and 27 mm outer
  diameter, so `RING_LEDS` is 8 and the Action list / Switch dials are limited to 8 entries (`MAX_ITEMS` in
  drehwerk.py, the inspectors); change all three together for another ring.
- The Pico announces itself over USB as "Drehwerk" (manufacturer JackOfMostTraits), set in `setup()`.
- `config.h` also has presets for ESP32 and Seeeduino. An ATmega328P Nano is not supported.

## Status
- Host tests, plus `pio run -e pico` builds (with `USE_RINGS` 0 and 1). Not yet tried: the `esp32` and
  `xiao_m0` envs, uploading, real hardware, a running
  OpenDeck, the property inspector, app volume control via pactl, Flatpak.
  The Scroll action emits events through uinput; creating the device works, event delivery is
  not verified (needs write access to /dev/uinput, user has an ACL).
  The inspectors were only exercised in headless Chromium with a fake socket, not in OpenDeck.
  The `S` selection display has only run in the host sim.
- `config.h` ships with 4 encoders; list only the ones actually wired.

## Next steps
1. Flash the Pico from VS Code (PlatformIO: Upload, BOOTSEL on the first time), check `R`/`B` lines in a serial monitor (PlatformIO: Monitor).
2. Install the plugin into `~/.config/opendeck/plugins/` (Flatpak:
   `~/.var/app/me.amankhanna.opendeck/config/opendeck/plugins/`), check its log.
3. Open ideas: git repository and license, 3D printed case, rings, live VU meter.
