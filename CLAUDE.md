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
- board -> host: `HELLO DREHWERK 1 <count> <ring_leds>`, `R <i> <ticks>`, `B <i> <0|1>`
- host -> board: `?`, `L <i> <percent|-1> <muted> [under]` (bar; `under` is a second level at half brightness), `S <i> <index> <count>` (selection of up to
  RING_LEDS items, one LED each), `H <brightness>`,
  `C <i> <brightness> <low> <mid> <high> <muted> <selected> <other>` (per ring, colours as rrggbb;
  `settings.ring` of each action)

## OpenDeck notes (checked against upstream commit 010bee1)
- Device namespace `jk`; device ids must start with it.
- Device plugin sends `registerDevice`, `encoderChange`, `encoderDown`, `encoderUp`,
  `deregisterDevice`. See `src-tauri/src/events/` upstream.
- Live level meter (`ring.meter`): the plugin reads `parec` and sends `L` lines with the set volume as `under`.
- A device plugin only gets rendered images for dials, not values. That is why the plugin
  ships its own Volume action, which drives wpctl/pactl and the rings. Volume can target the
  default device, any pactl sink/source (virtual ones included) or an app.

## Hardware
- Target board: Raspberry Pi Pico (earlephilhower Arduino core). First build: 4x KY-040,
  `+` on 3V3, pins CLK/DT/SW = GP0-2, 3-5, 6-8, 9-11; ring data GP28.
- `USE_RINGS` is 1, `RING_BOTTOM` is 6. The ring has 8 LEDs, 12 mm inner and 27 mm outer
  diameter, so `RING_LEDS` is 8. It is only set in `config.h`: the board reports it in `HELLO` and it
  limits the entries of Action list / Switch dials (plugin and inspectors assume 8 until then).
- The Pico announces itself over USB as "Drehwerk" (manufacturer JackOfMostTraits), set in `setup()`.
- `config.h` also has presets for ESP32 and Seeeduino. An ATmega328P Nano is not supported.

## Status
- Host tests and `pio run -e pico` pass. The Pico is flashed (by copying the UF2; `pio ... -t upload`
  fails for lack of USB permissions in BOOTSEL mode) and answers `HELLO`. The plugin is installed in
  the user's Flatpak OpenDeck.
- Not yet confirmed: rings, colours and live level on real hardware, the inspectors inside OpenDeck
  (only headless Chromium with a fake socket), `parec` from the Flatpak sandbox, app and microphone
  levels, app volume control via pactl, the `esp32` and `xiao_m0` envs.
  The Scroll action emits events through uinput; creating the device works, event delivery is
  not verified (needs write access to /dev/uinput, user has an ACL).
- `config.h` ships with 4 encoders; list only the ones actually wired.

## Next steps
1. Check rings, ring settings and live level in a running OpenDeck, and its plugin log.
2. udev rule for the Pico so that PlatformIO upload works.
3. Open ideas: 3D printed case.
