// Drehwerk: 1-8 rotary encoders (KY-040) with one WS2812 ring each, over USB serial.
// Rings are optional, see USE_RINGS in config.h.
#include <Arduino.h>
#include "config.h"
#if defined(ARDUINO_ARCH_RP2040)
#include <USB.h>
#endif
#if USE_RINGS
#include <Adafruit_NeoPixel.h>
#endif

const int N = sizeof(ENC) / sizeof(ENC[0]);
static_assert(N >= 1 && N <= 8, "1 to 8 encoders supported");
static_assert(RING_LEDS >= 1 && RING_LEDS <= 64, "RING_LEDS must be 1 to 64");
static_assert(RING_BOTTOM >= 0 && RING_BOTTOM < RING_LEDS, "RING_BOTTOM must be 0 to RING_LEDS-1");

#if defined(ESP32)
#define ISR_ATTR IRAM_ATTR
#else
#define ISR_ATTR
#endif

#if USE_RINGS
Adafruit_NeoPixel strip(N * RING_LEDS, LED_PIN, NEO_GRB + NEO_KHZ800);
#endif

volatile uint8_t lastState[N];
volatile int8_t acc[N];
volatile int16_t detents[N];

// index = (previous state << 2) | new state, state = (CLK << 1) | DT
const int8_t QUAD[16] = {0, -1, 1, 0, 1, 0, 0, -1, -1, 0, 0, 1, 0, 1, -1, 0};

void ISR_ATTR handleEncoder(int i) {
  uint8_t s = (digitalRead(ENC[i].clk) << 1) | digitalRead(ENC[i].dt);
  if (s == lastState[i]) return;
  acc[i] += QUAD[(lastState[i] << 2) | s];
  lastState[i] = s;
  if (s == 3 || (HALF_STEP && s == 0)) {  // resting position of a detent
    if (acc[i] >= 2) detents[i]++;
    else if (acc[i] <= -2) detents[i]--;
    acc[i] = 0;
  }
}

// plain functions instead of templates: IRAM_ATTR and the Arduino preprocessor handle them reliably
#define MAKE_ISR(I) void ISR_ATTR isr##I() { if (I < N) handleEncoder(I); }
MAKE_ISR(0) MAKE_ISR(1) MAKE_ISR(2) MAKE_ISR(3) MAKE_ISR(4) MAKE_ISR(5) MAKE_ISR(6) MAKE_ISR(7)
void (*const ISRS[8])() = {isr0, isr1, isr2, isr3, isr4, isr5, isr6, isr7};

bool swStable[N], swRaw[N];
uint32_t swSince[N];

int level[N];  // 0..100, -1 = ring shows idle dot
bool muted[N];
int under[N];  // 0..100 shown dimmed below the bar (set volume under a live level), -1 = none
uint8_t selCount[N];  // > 0: ring shows a selection of selCount items instead of a bar
uint8_t selIndex[N];
uint8_t brightness = 100;  // percent, sent by the host

// per ring, set by the host: its own brightness and the colours
enum { C_LOW, C_MID, C_HIGH, C_MUTED, C_SELECTED, C_OTHER, COLORS };
const uint32_t DEFAULT_COLOR[COLORS] = {0x00ff00, 0xffbf00, 0xff0000, 0xff0000, 0x5aa0ff, 0x000019};
uint32_t color[8][COLORS];
uint8_t ringBrightness[8];
uint32_t lastHost = 0;
bool dirty = true;

char line[64];
uint8_t len = 0;

void hello() {
  Serial.print("HELLO DREHWERK 1 ");
  Serial.print(N);
  Serial.print(' ');
  Serial.println(RING_LEDS);
}

void defaultStyle(int r) {
  ringBrightness[r] = 100;
  for (int i = 0; i < COLORS; i++) color[r][i] = DEFAULT_COLOR[i];
}

void handleLine() {
  int a, b, c, d = -1;
  unsigned int rgb[COLORS];
  if (line[0] == '?') {
    lastHost = millis();
    hello();
  } else if (sscanf(line, "L %d %d %d %d", &a, &b, &c, &d) >= 3 && a >= 0 && a < N) {
    lastHost = millis();
    b = constrain(b, -1, 100);
    d = constrain(d, -1, 100);
    if (level[a] != b || muted[a] != (c != 0) || under[a] != d || selCount[a]) {
      under[a] = d;
      level[a] = b;
      muted[a] = c != 0;
      selCount[a] = 0;
      dirty = true;
    }
  } else if (sscanf(line, "S %d %d %d", &a, &b, &c) == 3 && a >= 0 && a < N && c >= 1 && c <= RING_LEDS) {
    lastHost = millis();
    b = constrain(b, 0, c - 1);
    if (selCount[a] != c || selIndex[a] != b) {
      selCount[a] = c;
      selIndex[a] = b;
      dirty = true;
    }
  } else if (sscanf(line, "C %d %d %x %x %x %x %x %x", &a, &b, &rgb[0], &rgb[1], &rgb[2], &rgb[3], &rgb[4], &rgb[5]) == 2 + COLORS
             && a >= 0 && a < N) {
    lastHost = millis();
    b = constrain(b, 0, 100);
    if (ringBrightness[a] != b) { ringBrightness[a] = b; dirty = true; }
    for (int i = 0; i < COLORS; i++)
      if (color[a][i] != rgb[i]) { color[a][i] = rgb[i]; dirty = true; }
  } else if (sscanf(line, "H %d", &a) == 1) {
    lastHost = millis();
    brightness = constrain(a, 0, 100);
    dirty = true;
  }
}

#if USE_RINGS
void render() {
  static uint8_t px[8 * RING_LEDS][3];
  uint32_t sum = 0;
  for (int r = 0; r < N; r++) {
    // number of lit LEDs in 1/256 steps, so the last LED fades in
    uint32_t fill = level[r] < 0 ? 0 : (uint32_t)level[r] * RING_LEDS * 256 / 100;
    uint32_t base = under[r] < 0 ? 0 : (uint32_t)under[r] * RING_LEDS * 256 / 100;
    for (int k = 0; k < RING_LEDS; k++) {
      // k counts from the bottom LED, in the direction the bar fills
      int pos = (RING_BOTTOM + (RING_REVERSED ? RING_LEDS - k : k)) % RING_LEDS;
      int idx = r * RING_LEDS + pos;
      uint32_t f = fill > (uint32_t)k * 256 ? min((uint32_t)255, fill - k * 256) : 0;
      uint32_t rgbNow = 0, amount = 0;  // colour and how much of it, 0..255
      if (selCount[r]) {
        // item j sits on LED j * RING_LEDS / count; the selected one has its own colour
        for (int j = 0; j < selCount[r]; j++) {
          if (j * RING_LEDS / selCount[r] != k) continue;
          rgbNow = color[r][j == selIndex[r] ? C_SELECTED : C_OTHER];
          amount = 255;
        }
      } else if (level[r] < 0) {
        rgbNow = 0x0000ff;  // idle dot
        amount = k == 0 ? 40 : 0;
      } else if (muted[r]) {
        rgbNow = color[r][C_MUTED];
        amount = f ? f : (k == 0 ? 60 : 0);
      } else {
        rgbNow = color[r][k < RING_LEDS * 10 / 16 ? C_LOW : k < RING_LEDS * 14 / 16 ? C_MID : C_HIGH];
        uint32_t g = base > (uint32_t)k * 256 ? min((uint32_t)255, base - k * 256) : 0;
        amount = f > g / 2 ? f : g / 2;
      }
      for (int ch = 0; ch < 3; ch++) {
        uint32_t v = ((rgbNow >> (16 - 8 * ch)) & 255) * amount / 255;
        px[idx][ch] = v * brightness / 100 * ringBrightness[r] / 100;
      }
      sum += px[idx][0] + px[idx][1] + px[idx][2];
    }
  }
  // current limiter: one colour channel at 255 draws about 20 mA
  uint32_t ma = sum * 20 / 255;
  uint32_t scale = ma > MAX_LED_MA ? (uint32_t)MAX_LED_MA * 256 / ma : 256;
  for (int i = 0; i < N * RING_LEDS; i++)
    strip.setPixelColor(i, px[i][0] * scale >> 8, px[i][1] * scale >> 8, px[i][2] * scale >> 8);
  strip.show();
}
#else
void render() {}
#endif

void setup() {
#if defined(ARDUINO_ARCH_RP2040)
  // Name shown by the OS (lsusb, /dev/serial/by-id, system settings). Must come before Serial.begin().
  USB.setManufacturer("JackOfMostTraits");
  USB.setProduct("Drehwerk");
#endif
  Serial.begin(115200);
  for (int i = 0; i < N; i++) {
    pinMode(ENC[i].clk, INPUT_PULLUP);
    pinMode(ENC[i].dt, INPUT_PULLUP);
    if (ENC[i].sw >= 0) pinMode(ENC[i].sw, INPUT_PULLUP);
    level[i] = -1;
    under[i] = -1;
    defaultStyle(i);
  }
  delay(5);
  for (int i = 0; i < N; i++) {
    lastState[i] = (digitalRead(ENC[i].clk) << 1) | digitalRead(ENC[i].dt);
    attachInterrupt(digitalPinToInterrupt(ENC[i].clk), ISRS[i], CHANGE);
    attachInterrupt(digitalPinToInterrupt(ENC[i].dt), ISRS[i], CHANGE);
  }
#if USE_RINGS
  strip.begin();
#endif
  hello();
}

void loop() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n') {
      line[len] = 0;
      if (len) handleLine();
      len = 0;
    } else if (ch != '\r' && len < sizeof(line) - 1) {
      line[len++] = ch;
    }
  }

  uint32_t now = millis();
  for (int i = 0; i < N; i++) {
    noInterrupts();
    int d = detents[i];
    detents[i] = 0;
    interrupts();
    if (d) {
      Serial.print("R "); Serial.print(i); Serial.print(' ');
      Serial.println(REVERSE_DIRECTION ? -d : d);
    }

    if (ENC[i].sw < 0) continue;
    bool pressed = digitalRead(ENC[i].sw) == LOW;
    if (pressed != swRaw[i]) { swRaw[i] = pressed; swSince[i] = now; }
    if (swRaw[i] != swStable[i] && now - swSince[i] >= 8) {
      swStable[i] = swRaw[i];
      Serial.print("B "); Serial.print(i); Serial.print(' ');
      Serial.println(swStable[i] ? 1 : 0);
    }
  }

  // host gone: fall back to the idle dots
  if (lastHost && now - lastHost > 5000) {
    for (int i = 0; i < N; i++) { level[i] = -1; under[i] = -1; selCount[i] = 0; defaultStyle(i); }
    lastHost = 0;
    dirty = true;
  }

  static uint32_t lastFrame = 0;
  if (dirty && now - lastFrame >= 30) {
    lastFrame = now;
    dirty = false;
    render();
  }
}
