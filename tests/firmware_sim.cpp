// Host simulation of the firmware against minimal Arduino stubs.
#include "drehwerk.ino"
#include <cassert>

void set(int p, int v) { PIN[p] = v; if (H[p]) H[p](); }
void run() { T += 40; loop(); }

int main() {
  setup();
  int c = ENC[0].clk, d = ENC[0].dt;

  OUT_ = ""; set(c, 0); set(d, 0); set(c, 1); set(d, 1); run();
  assert(OUT_ == "R 0 1\n");
  OUT_ = ""; set(d, 0); set(c, 0); set(d, 1); set(c, 1); run();
  assert(OUT_ == "R 0 -1\n");
  OUT_ = ""; set(c, 0); set(c, 1); set(c, 0); set(c, 1); run();  // bounce only
  assert(OUT_ == "");
  set(ENC[1].sw, 0); run(); run();
  assert(OUT_ == "B 1 1\n");

#if USE_RINGS
  run();  // without a host only the idle dot is lit, on the bottom LED
  for (int k = 0; k < RING_LEDS; k++) assert((PX[k] > 0) == (k == RING_BOTTOM));
  for (char ch : std::string("L 0 100 0\nL 1 100 0\nL 2 100 0\nL 3 100 0\n")) IN_.push_back(ch);
  run(); run();
  assert(SUM > 0 && SUM * 20 / 255 <= MAX_LED_MA);

  // selection display: 4 items, item 2 selected = one bright LED (90+160+255) and three dim ones (25 each)
  for (char ch : std::string("S 0 2 4\nL 1 0 0\nL 2 0 0\nL 3 0 0\n")) IN_.push_back(ch);
  run(); run();
  assert(SUM == 90 + 160 + 255 + 3 * 25);
  for (char ch : std::string("S 0 2 " + std::to_string(RING_LEDS + 1) + "\n")) IN_.push_back(ch);  // too many items: ignored
  run(); run();
  assert(SUM == 90 + 160 + 255 + 3 * 25);
  for (char ch : std::string("L 0 0 0\n")) IN_.push_back(ch);  // back to a bar
  run(); run();
  assert(SUM != 90 + 160 + 255 + 3 * 25);

  // colours and brightness per ring: ring 0 shows a full blue bar at half brightness
  for (char ch : std::string("C 0 50 0000ff 0000ff 0000ff ff0000 5aa0ff 000019\nL 0 100 0\n")) IN_.push_back(ch);
  run(); run();
  for (int k = 0; k < RING_LEDS; k++) assert(PX[k] == 127);

  // live level 0 over a set volume of 100: the whole bar at half of that
  for (char ch : std::string("L 0 0 0 100\n")) IN_.push_back(ch);
  run(); run();
  for (int k = 0; k < RING_LEDS; k++) assert(PX[k] == 63);
#endif
  puts("firmware ok");
}
