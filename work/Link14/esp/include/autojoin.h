#pragma once
#include <stdint.h>
// Decides when the saved network is joined. No I/O, so tests/join.cpp can run it.
struct AutoJoin{
  enum Action{NONE,START,RETRY};
  bool wanted=false;
  uint32_t since=0,pause=0;
  // A brownout gets a long pause, so a weak supply cannot reset the board in a fast loop.
  void boot(uint32_t now,bool saved,bool brownout){wanted=saved;since=now;pause=brownout?60000:3000;}
  void joined(uint32_t now){wanted=true;since=now;pause=30000;}
  void off(){wanted=false;}
  Action tick(uint32_t now,bool radio,bool connected,bool busy){
    if(!wanted)return NONE;
    if(busy||(radio&&connected)){since=now;if(radio)pause=30000;return NONE;}
    if((uint32_t)(now-since)<pause)return NONE;
    since=now;pause=30000;
    return radio?RETRY:START;
  }
};
