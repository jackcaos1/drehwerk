#!/bin/sh
# Host tests. Needs g++ and python3, no hardware.
set -e
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
for rings in 0 1; do
  mkdir -p "$tmp/$rings"
  cp firmware/drehwerk/drehwerk.ino "$tmp/$rings/"
  # the sim needs the 4 default encoders, whatever the user wired in config.h
  sed -e "s/^#define USE_RINGS .*/#define USE_RINGS $rings/" \
      -e '0,/^const Encoder ENC\[\] = {/{/^const Encoder ENC\[\] = {/{n;c\
  {0, 1, 2}, {3, 4, 5}, {6, 7, 8}, {9, 10, 11},
}}' firmware/drehwerk/config.h > "$tmp/$rings/config.h"
  g++ -std=c++17 -DARDUINO_ARCH_RP2040 -Itests/stubs -I"$tmp/$rings" -include tests/stubs/Arduino.h \
    -include tests/stubs/sim.h tests/firmware_sim.cpp -o "$tmp/$rings/sim"
  "$tmp/$rings/sim"
done
python3 tests/test_plugin.py
