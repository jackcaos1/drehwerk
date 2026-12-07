// Adjust only this file. One line per encoder: {CLK, DT, SW}. SW = -1 if unused.
#pragma once

// Set to 1 once the LED rings are installed (needs the "Adafruit NeoPixel" library).
#define USE_RINGS 0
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

#define RING_LEDS 8
const int RING_OFFSET = 0;             // rotate the start of the bar
const bool RING_REVERSED = false;      // true if the bar fills the wrong way
const bool REVERSE_DIRECTION = false;  // true if turning is inverted
const bool HALF_STEP = false;          // true if you need two clicks per step
const uint32_t MAX_LED_MA = 300;       // LED current budget (USB)
