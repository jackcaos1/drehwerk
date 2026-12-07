#pragma once
#include <cstdint>
#include <cstdio>
#include <string>
#include <deque>
#include <algorithm>
using std::min;
#define constrain(x,a,b) ((x)<(a)?(a):(x)>(b)?(b):(x))
#define INPUT_PULLUP 2
#define LOW 0
#define CHANGE 1
const int A0=14,A1=15,A2=16;
inline int PIN[64]; inline uint32_t T; inline void(*H[64])(); inline std::string OUT_; inline std::deque<char> IN_;
inline void pinMode(int p,int){PIN[p]=1;}
inline int digitalRead(int p){return PIN[p];}
inline uint32_t millis(){return T;}
inline void delay(int){}
inline void noInterrupts(){} inline void interrupts(){}
inline int digitalPinToInterrupt(int p){return p;}
inline void attachInterrupt(int p,void(*f)(),int){H[p]=f;}
struct S{void begin(int){}int available(){return IN_.size();}char read(){char c=IN_.front();IN_.pop_front();return c;}
void print(const char*s){OUT_+=s;}void print(char c){OUT_+=c;}void print(int v){OUT_+=std::to_string(v);}
template<class T>void println(T v){print(v);OUT_+="\n";}}; inline S Serial;
