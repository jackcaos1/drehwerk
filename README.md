# Drehwerk – DIY rotary encoder deck with LED rings for OpenDeck

1–8 KY-040 encoders, one 8-LED WS2812 ring each (RING_LEDS in config.h). Linux host.

## Wiring
| Part | Board |
|---|---|
| KY-040 CLK / DT / SW | pins as listed in `firmware/drehwerk/config.h` |
| KY-040 + | 3V3 (not 5V) |
| KY-040 GND | GND |
| Ring 1 DIN | LED_PIN |
| Ring n DOUT | Ring n+1 DIN |
| Ring 5V / GND | USB 5V (Pico: VBUS) / GND |

Pico pin numbers are GP numbers. Defaults: encoder 1 = GP0/1/2, 2 = GP3/4/5, 3 = GP6/7/8,
4 = GP9/10/11, ring data = GP28.

Maximum with switches: Pico 8, classic ESP32 DevKit 5, Seeeduino XIAO 3.

## Firmware
### VS Code (PlatformIO)
1. Install the **PlatformIO IDE** extension (VS Code recommends it when you open the folder).
2. Edit `firmware/drehwerk/config.h` (encoder count and pins).
3. Pico: hold BOOTSEL while plugging in USB the first time, then click **Upload** in the
   PlatformIO status bar (or `pio run -t upload`). Later uploads reset the board automatically.
   If upload fails, copy `.pio/build/pico/firmware.uf2` to the `RPI-RP2` drive.
4. **Monitor** (or `pio device monitor`) opens the serial port at 115200 to check `R`/`B` lines.

Environments in `platformio.ini`: `pico` (default), `esp32`, `xiao_m0`. Pick another one with
`-e esp32` or the environment switcher in the status bar. Your user needs access to the serial
port (group `dialout` or `uucp`).

### Arduino IDE
1. Install your board package (Pico: "Raspberry Pi Pico/RP2040" by Earle Philhower).
2. Edit `config.h`, open `drehwerk.ino`, upload.

### LED rings
Optional and off by default. Set `USE_RINGS` to 1 in `config.h` and upload again. PlatformIO
installs "Adafruit NeoPixel" itself; in the Arduino IDE install it via the Library Manager.

## Case
`case/drehwerk_case.scad` is a parametric OpenSCAD case: tilted top panel with the encoders (and optional
LED ring pockets), the Pico on the lid, a micro-USB opening. Open it in OpenSCAD, change the parameters
in the Customizer and pick a `part` (`assembly`, `case`, `lid`, `fit_test`, `window`, `print_all`).
With `use_window` each ring gets a stepped recess for a diffuser window; print the `window` part in
translucent resin (flat, one per encoder) and glue or press it in. The panel gets thicker automatically. The case prints
with the top panel on the bed, without supports. Print `fit_test` first (one encoder cell) to check the
KY-040 hole positions and measure your parts with calipers; some defaults are estimates.

## Plugin
    cp -r io.github.jackofmosttraits.drehwerk.sdPlugin ~/.config/opendeck/plugins/
Flatpak: `~/.var/app/me.amankhanna.opendeck/config/opendeck/plugins/`
(needs `python3` inside the sandbox and device access).

Restart OpenDeck. Your user needs access to the serial port (group `dialout` or `uucp`).
Requires `python3`, `wpctl` and, for app rings, `pactl`.

## Usage
Drag **Drehwerk > Volume** onto a dial and pick Output, Input or Application. For output and input
you can choose the default device or any single device, virtual ones included. Turn to change the volume, press to mute. The ring follows automatically.

**Drehwerk > Scroll wheel** turns the dial into a mouse wheel (vertical or horizontal, lines per
click, invert) and the press into a click. It creates a virtual mouse through `/dev/uinput`, so
your user needs write access to it (in a Flatpak the sandbox needs device access).

### Meta actions
Built from the plugin's own building blocks: volume, scroll wheel, mute, mouse click, set default
device and run command. Other plugins' actions cannot be nested.
- **Action list**: up to 8 items. Turn to choose (the ring lights the chosen item, one LED each),
  press to run it.
- **Switch dials**: several turn actions, a press switches to the next one.
- **Custom dial**: turn, press and long press are set separately. With a long press configured,
  the short press fires on release; the long press fires after the set time while still held.

Dials with other actions show an idle dot. This is the set volume, not a live VU meter.

## Tests
    tests/run.sh

## License
GPL-3.0, see [LICENSE](LICENSE).
