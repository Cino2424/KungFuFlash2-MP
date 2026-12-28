#pragma once
#include <stdint.h>
// Rate of J3: 0, 1, 2 for 115200, 230400, 460800, the same numbers as in $DE09 of the KFF2.
// The KFF2 goes back to 115200 on its own whenever the C128 is reset or gives up, so this
// side does the same after three seconds without a valid frame.
struct Speed128 {
  uint8_t rate=0;
  uint32_t last=0;
  static uint32_t baud(uint8_t r){return 115200u<<r;}
  void good(uint32_t now){last=now;}
  bool set(uint8_t r){if(r==rate||r>2)return false;rate=r;return true;}
  // True if the rate has just gone back. Bytes still waiting are looked at first.
  bool tick(uint32_t now,bool waiting){
    if(!rate||waiting||(int32_t)(now-last)<3000)return false;
    rate=0;return true;
  }
};
