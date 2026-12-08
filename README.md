# Drehwerk – DIY rotary encoder deck with LED rings for OpenDeck

1–8 KY-040 encoders, one WS2812 ring each (8 LEDs by default, `RING_LEDS` in `config.h`). Linux host.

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
Optional. `USE_RINGS` in `config.h` is 1 for a build with rings and 0 without; upload again after changing it. PlatformIO
installs "Adafruit NeoPixel" itself; in the Arduino IDE install it via the Library Manager.

Set `RING_BOTTOM` to the LED that ends up at the bottom (0 is the first one after DIN) and
`RING_REVERSED` if the bar fills the wrong way. Without the plugin running, the blue dot shows
the current bottom LED.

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
Requires `python3`, `wpctl`, for app rings `pactl` and for the live level `parec`.

## Usage
Drag **Drehwerk > Volume** onto a dial and pick Output, Input or Application. For output and input
you can choose the default device or any single device, virtual ones included. Turn to change the volume, press to mute. The ring follows automatically.

**Drehwerk > Scroll wheel** turns the dial into a mouse wheel (vertical or horizontal, lines per
click, invert) and the press into a click. It creates a virtual mouse through `/dev/uinput`, so
your user needs write access to it (in a Flatpak the sandbox needs device access).

### Meta actions
Built from the plugin's own building blocks: volume, scroll wheel, mute, mouse click, set default
device and run command. Other plugins' actions cannot be nested.
- **Action list**: up to one item per ring LED (8 by default). Turn to choose (the ring lights the chosen item, one LED each),
  press to run it.
- **Switch dials**: several turn actions, a press switches to the next one.
- **Custom dial**: turn, press and long press are set separately. With a long press configured,
  the short press fires on release; the long press fires after the set time while still held.

### Ring brightness and colours
Every action has an **LED ring** section: brightness and the colours of the bar (low, middle,
high, muted) or of the list (selected, other items). They are set per dial. The brightness
setting of OpenDeck applies on top.

**Live level** (off by default) turns the ring of a volume dial into a level meter for its output,
input or application, with the set volume at half brightness underneath. After a volume change, and while muted, the ring shows the setting instead.
It records through `parec`; for an input this means the microphone stays open.

Dials with other actions show an idle dot.

## Tests
    tests/run.sh

## License
GPL-3.0, see [LICENSE](LICENSE).
