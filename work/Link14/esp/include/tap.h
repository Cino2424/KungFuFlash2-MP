#pragma once
#include <atomic>
#include <stdint.h>
#include <string.h>
// Sits on the one TCP socket of the C128. When REMOTE128 is talking to its service (remote.py on the
// Raspberry Pi), the file manager in files.h puts commands of its own between those of the service and
// keeps their answers. Neither end notices. Every other connection passes through untouched.
//
// REMOTE128 takes one command per READ and answers with the next WRITE, so there is a gap after each
// command. Its messages are operation, length, data, always one per WRITE. Operation 9 with data starts
// the fast transfer (turbo.s), which sends raw pages: nothing is put in until that is over. Part of its
// code waits in the send buffer at $0CAE from before the first page until after the last, where the
// answer to a long PEEK would destroy it. So nothing is put in from a POKE there to the POKE into
// REMOTE128 itself ($13xx to $1Bxx) that ends the transfer.
//
// The service and this file manager must not mix their requests to the KFF2. Whoever uses the window
// $DF00 first keeps it: claim() fails for three seconds after the service was there, and while held()
// the service waits up to 2.5 seconds for the window, then it gets "refused" (127).
//
// Without a service, for as long as somebody uses the web page, open() answers in its place.
//
// Called by the loop: open, stop, pollRead, sendAll. By the web server: everything else.
template<class S,class Os> struct Tap128:S {
  enum Link:uint8_t{NONE,FRESH,REMOTE,OTHER};
  std::atomic<uint8_t> link{NONE};
  std::atomic<bool> local{false},news{false};     // news: token or target changed, save them
  std::atomic<uint32_t> seen{0},touched{0},holdEnd{0},wantEnd{0};
  char token[9]={};uint8_t target[6]={};          // written by the loop until known, see remember()
  std::atomic<bool> known{false};
  std::atomic<bool> closing{false};               // the web server is being stopped, by the loop

  // ------------------------------------------------------------ for the web server
  static bool ahead(uint32_t end){return (int32_t)(end-Os::now())>0;}
  void want(uint32_t ms){wantEnd=Os::now()+ms;}
  void hold(uint32_t ms){holdEnd=Os::now()+ms;}
  bool held(){return ahead(holdEnd);}
  bool ready(){return link==REMOTE&&Os::now()-seen<4000;}
  bool claim(uint32_t ms){                        // hold first, then look: the loop does it the other way round
    bool mine=held();hold(ms);
    if(mine||Os::now()-touched>=3000)return true;
    hold(0);return false;
  }
  // One command to REMOTE128. Length of the answer, or -1.
  int ask(uint8_t op,const uint8_t *data,unsigned n,uint8_t *answer,uint32_t patience){
    uint32_t start=Os::now();
    while(phase!=IDLE){if(closing||Os::now()-start>patience)return -1;Os::pause();}
    cmd[0]=op;cmd[1]=n;memcpy(cmd+2,data,n);phase=READY;
    for(;;){
      uint8_t p=phase;
      if(p==DONE){
        int k=back[0]==op?back[1]:-1;
        if(k>0)memcpy(answer,back+2,k);
        phase=IDLE;return k;
      }
      if(p==FAILED){phase=IDLE;return -1;}
      if(closing||Os::now()-start>patience){
        // After this the loop may no longer send it, or throws the answer away.
        uint8_t was=READY;if(phase.compare_exchange_strong(was,IDLE))return -1;
        was=SENT;if(phase.compare_exchange_strong(was,GONE))return -1;
        continue;
      }
      Os::pause();
    }
  }
  void remember(const char *t,const uint8_t *where){  // from flash or typed in. where may be missing
    known=false;memcpy(token,t,8);token[8]=0;
    if(where)memcpy(target,where,6);
    known=true;
  }

  // ------------------------------------------------------------ for the loop
  void stop(){S::stop();lost();}
  bool open(const uint8_t *ip,uint16_t port){
    uint8_t to[6]={ip[0],ip[1],ip[2],ip[3],(uint8_t)port,(uint8_t)(port>>8)};
    lost();seen=Os::now();memcpy(there,to,6);
    if(S::open(ip,port)){link=FRESH;return true;}
    bool same=target[4]|target[5]?!memcmp(target,to,6):port==6431;
    if(!known||!same||!ahead(wantEnd))return false;
    S::stop();local=true;link=FRESH;return true;
  }
  template<class T=S> auto secure(const uint8_t *ip,uint16_t port,const char *code)->decltype(((T*)0)->secure(ip,port,code)){
    lost();uint8_t r=T::secure(ip,port,code);if(!r)link=OTHER;return r;
  }
  int pollRead(uint8_t *p,int n){
    seen=Os::now();
    if(local)return serve(p);
    if(link==REMOTE)return between(p,n);
    int r=S::pollRead(p,n);
    if(r<0)lost();
    else if(link==FRESH){
      for(int i=0;i<r&&got+i<8;i++)first[got+i]=p[i];
      got+=r;if(got>8)link=OTHER;
    }
    return r;
  }
  bool sendAll(const uint8_t *p,unsigned n){
    seen=Os::now();
    if(link==FRESH){
      // REMOTE128 answers the eight characters with record 1: version 1 and five more bytes
      if(got==8&&n==8&&p[0]==1&&p[1]==6&&p[2]==1){
        link=REMOTE;
        if(!local&&(!known||memcmp(token,first,8)||memcmp(target,there,6))){remember((char*)first,there);news=true;}
      }else link=OTHER;
    }else if(link==REMOTE&&n>=2&&n<=250&&p[1]==n-2){
      if(raw){if(p[0]==16||(p[0]==9&&++acks==2))raw=false;}
      else if(p[0]!=16&&answered(p,n))return true;
    }
    return local||S::sendAll(p,n);
  }
private:
  enum Phase:uint8_t{IDLE,READY,SENT,DONE,FAILED,GONE};
  std::atomic<uint8_t> phase{IDLE};
  uint8_t cmd[257],back[257],in[257],first[8],there[6]={};
  unsigned have=0,got=0,acks=0;
  bool raw=false,turbo=false,parked=false,last=false;                      // last: the previous command was ours
  uint32_t rawTime=0,parkTime=0,turboTime=0;
  void lost(){
    link=NONE;local=false;have=got=0;raw=turbo=parked=last=false;
    uint8_t was=SENT;if(phase.compare_exchange_strong(was,FAILED))return;
    was=GONE;phase.compare_exchange_strong(was,IDLE);
  }
  bool answered(const uint8_t *p,unsigned n){
    uint8_t was=GONE;if(phase.compare_exchange_strong(was,IDLE))return true;
    if(phase!=SENT)return false;
    memcpy(back,p,n);was=SENT;
    if(!phase.compare_exchange_strong(was,DONE))phase=IDLE;    // given up just now
    return true;
  }
  int ours(uint8_t *p){
    if(turbo&&Os::now()-turboTime>5000)turbo=false;
    if(turbo||phase!=READY)return 0;
    int n=2+cmd[1];memcpy(p,cmd,n);
    uint8_t was=READY;if(!phase.compare_exchange_strong(was,SENT))return 0;
    last=true;return n;
  }
  int serve(uint8_t *p){
    if(link==FRESH){
      if(got)return 0;
      memcpy(p,token,8);return got=8;
    }
    if(phase==IDLE&&!ahead(wantEnd)){lost();return -1;}        // the C128 tries the service again
    return ours(p);
  }
  // Does the command concern the KFF2 window, or the helper program of SDWeb that uses it too?
  static bool window(const uint8_t *m){return (m[0]==2||m[0]==3)&&m[1]>=3&&m[3]==0xdf;}
  static bool helper(const uint8_t *m){return (m[0]==9&&m[1])||((m[0]==2||m[0]==3)&&m[1]>=3&&(m[3]==0xb7||m[3]==0x0c));}
  int between(uint8_t *p,int n){
    if(raw){
      int r=S::pollRead(p,n);
      if(r<0)lost();
      else if(r)rawTime=Os::now();
      else if(Os::now()-rawTime>5000)raw=false;
      return r;
    }
    int k;
    if(!last&&(k=ours(p)))return k;
    last=false;
    for(;;){
      unsigned need=have<2?2:2+in[1];
      if(have>=2&&have==need)break;
      int r=S::pollRead(in+have,need-have);
      if(r<0){lost();return -1;}
      if(!r)return have?0:ours(p);
      have+=r;
    }
    if(window(in)&&held()){
      // A short request of ours, such as a listing, is over soon. The service would wait 12 seconds.
      if(!parked){parked=true;parkTime=Os::now();}
      if(Os::now()-parkTime<2500)return ours(p);
    }
    parked=false;k=have;have=0;
    if(window(in)){
      touched=Os::now();
      if(held()){
        static const uint8_t no[2]={127,0};
        if(!S::sendAll(no,2)){lost();return -1;}
        return ours(p);
      }
    }else if(helper(in))touched=Os::now();
    if(k>n){lost();return -1;}
    turboTime=Os::now();
    if(in[0]==3&&in[1]>=3){if(in[3]==0x0c)turbo=true;else if(in[3]>=0x13&&in[3]<=0x1b)turbo=false;}
    if(in[0]==9&&in[1]){raw=true;acks=0;rawTime=Os::now();}
    memcpy(p,in,k);return k;
  }
};
