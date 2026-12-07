#pragma once
// Host-test stub for the RP2040 core's USB object.
struct USBClass {
  void setManufacturer(const char *) {}
  void setProduct(const char *) {}
};
inline USBClass USB;
