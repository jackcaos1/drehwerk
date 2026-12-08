// Adjust only this file. One line per encoder: {CLK, DT, SW}. SW = -1 if unused.
#pragma once

// Set to 1 once the LED rings are installed (needs the "Adafruit NeoPixel" library).
#define USE_RINGS 1
struct Encoder { int clk, dt, sw; };

#if defined(ARDUINO_ARCH_RP2040)  // Raspberry Pi Pico, up to 8 encoders
const Encoder ENC[] = {
  {0, 1, 2}, {3, 4, 5}, {6, 7, 8}, {9, 10, 11},
  // for 5-8 encoders, remove the leading //
  // {12, 13, 14}, {15, 16, 17}, {18, 19, 20}, {21, 22, 26},
};
const int LED_PIN = 28;

#elif defined(ESP32)  // classic ESP32 DevKit, up to 5 encoders
const Encoder ENC[] = {
  {13, 14, 16}, {17, 18, 19}, {21, 22, 23}, {25, 26, 27},
  // {32, 33, 4},
};
const int LED_PIN = 5;

#elif defined(ARDUINO_SEEED_XIAO_M0) || defined(SEEED_XIAO_M0)  // XIAO: only 11 pins
const Encoder ENC[] = {
  {0, 1, 2}, {3, 4, 5}, {6, 7, 8},
};
const int LED_PIN = 10;

#else  // other Seeeduino boards: check your pinout, every CLK/DT pin needs interrupt support
const Encoder ENC[] = {
  {2, 3, 4}, {5, 6, 7}, {8, 9, 10}, {A0, A1, A2},
};
const int LED_PIN = 11;
#endif

// LEDs per ring (1-64). Also the maximum number of entries of Action list and Switch dials;
// the plugin learns it from the board, so this is the only place to change.
#define RING_LEDS 8
// LED that sits at the bottom of the mounted ring, counted from 0 at DIN (0 .. RING_LEDS-1).
// The bar and the first list item start there; without the plugin, the blue idle dot marks it.
const int RING_BOTTOM = 6;
const bool RING_REVERSED = false;      // true if the bar fills the wrong way
const bool REVERSE_DIRECTION = false;  // true if turning is inverted
const bool HALF_STEP = false;          // true if you need two clicks per step
const uint32_t MAX_LED_MA = 300;       // LED current budget (USB)
