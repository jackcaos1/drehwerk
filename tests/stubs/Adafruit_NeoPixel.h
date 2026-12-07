#pragma once
#define NEO_GRB 0
#define NEO_KHZ800 0
struct Adafruit_NeoPixel{Adafruit_NeoPixel(int,int,int){}void begin(){}void setPixelColor(int,int r,int g,int b){ACC+=r+g+b;}void show(){SUM=ACC;ACC=0;}};
