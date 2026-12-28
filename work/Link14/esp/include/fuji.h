#pragma once
#include "wire.h"
#include <string.h>
#include <strings.h>
// The network commands of FujiNet for one TCP connection, so programs written for a FujiNet work with this ESP.
// Behaviour as in fujinet-firmware, commit f09ebecd (lib/device/NDevice, lib/bus/rs232, FujiBusPacket):
// device 0x71, OPEN with "N:TCP://host:port/", CLOSE, READ, WRITE, STATUS, and the WiFi status of device 0x70.
// Request: device, command, length (2), checksum, descriptors, parameters, data. Answer: device, 6 or 21, ..., 0, data.
// Everything else gets 21. Not here: other protocols, listening, translation, more than one connection.
enum { ACK_FUJI=6, NAK_FUJI=21 };
enum { FINE_FUJI=1, EOF_FUJI=136, GENERAL_FUJI=144, SPEC_FUJI=165, REFUSED_FUJI=200, DOWN_FUJI=203, NOT_OPEN_FUJI=207 };
// Sockets without resolve() only take addresses in numbers.
template<class S> auto resolve128(S &s,const char *name,uint8_t *ip,int)->decltype(s.resolve(name,ip)){return s.resolve(name,ip);}
template<class S> bool resolve128(S&,const char*,uint8_t*,long){return false;}
template<class Socket> struct Fuji128 {
  uint8_t rx[256];
  unsigned rn=0;
  bool open=false;
  uint8_t error=NOT_OPEN_FUJI;
  void forget(uint8_t why=NOT_OPEN_FUJI){rn=0;open=false;error=why;}
  static bool dotted(const char *s,uint8_t *ip){
    for(int i=0;i<4;i++){
      unsigned v=0,k=0;
      for(;*s>='0'&&*s<='9'&&k<3;++s,++k)v=v*10+*s-'0';
      if(!k||v>255||*s!=(i<3?'.':0))return false;
      ip[i]=v;++s;
    }
    return true;
  }
  // 0 or the error for STATUS
  static uint8_t parse(const uint8_t *p,unsigned n,char (&host)[128],uint16_t &port){
    char s[264];unsigned i;
    if(n>=sizeof s)return SPEC_FUJI;
    for(i=0;i<n&&p[i]&&p[i]!=13&&p[i]!=10&&p[i]!=155;i++)s[i]=p[i];
    s[i]=0;
    char *q=s;
    if(*q!='N'&&*q!='n')return SPEC_FUJI;
    if(*++q=='1')++q;
    if(*q++!=':')return SPEC_FUJI;
    char *sep=strstr(q,"://");
    if(!sep)return SPEC_FUJI;
    *sep=0;if(strcasecmp(q,"TCP"))return GENERAL_FUJI;
    q=sep+3;q[strcspn(q,"/?#")]=0;
    char *colon=strchr(q,':');uint32_t v=23;
    if(colon){
      *colon++=0;
      if(!*colon)return SPEC_FUJI;
      for(v=0;*colon;++colon){if(*colon<'0'||*colon>'9'||(v=v*10+*colon-'0')>65535)return SPEC_FUJI;}
    }
    if(!*q||strlen(q)>=sizeof host||!v)return SPEC_FUJI;
    strcpy(host,q);port=v;return 0;
  }
  void fill(Socket &socket){
    if(!open||rn)return;
    int got=socket.pollRead(rx,sizeof rx);
    if(got<0){socket.stop();forget(EOF_FUJI);}else rn=got;
  }
  // Data of the answer goes to o, at most 256 bytes. -1: 21 instead of 6
  int dispatch(Socket &socket,bool wifi,uint8_t dev,uint8_t cmd,const uint32_t *arg,unsigned args,const uint8_t *p,unsigned n,uint8_t *o){
    if(dev==0x70){
      if(cmd!=0xfa)return -1;
      o[0]=wifi?3:6;return 1;
    }
    if(dev!=0x71)return -1;
    switch(cmd){
      case 'O':{
        char host[128];uint16_t port;uint8_t ip[4];
        socket.stop();forget();
        if(args<2)return -1;
        if((error=parse(p,n,host,port)))return -1;
        error=wifi?REFUSED_FUJI:DOWN_FUJI;
        if(!wifi||!(dotted(host,ip)||resolve128(socket,host,ip,0))||!socket.open(ip,port))return -1;
        open=true;error=FINE_FUJI;return 0;
      }
      case 'C':socket.stop();forget();return 0;
      case 'S':
        fill(socket);
        o[0]=rn&255;o[1]=rn>>8;o[2]=open;o[3]=error;return 4;
      case 'R':{
        if(!args||!arg[0])return -1;
        fill(socket);
        if(!rn)return -1;
        unsigned k=arg[0]<rn?arg[0]:rn;
        memcpy(o,rx,k);rn-=k;memmove(rx,rx+k,rn);return k;
      }
      case 'W':
        if(!args||!open)return -1;
        if(!arg[0])return 0;
        if(n<arg[0])return -1;
        if(socket.sendAll(p,arg[0]))return 0;
        socket.stop();forget(EOF_FUJI);return -1;
    }
    return -1;
  }
  unsigned reply(Socket &socket,bool wifi,const Frame128 &f,uint8_t *out){
    static const uint8_t count[]={0,1,2,3,4,1,2,1},size[]={0,1,1,1,1,2,2,4};
    uint8_t b[LIMIT128],d[4];uint32_t arg[4]={0,0,0,0};
    unsigned i=6,k=1,args=0;bool ok=true;
    d[0]=f.b[5];
    while(ok&&(d[k-1]&128)){ok=k<sizeof d&&i<f.n;if(ok)d[k++]=f.b[i++];}
    for(unsigned j=0;ok&&j<k;j++)for(unsigned c=count[d[j]&7],z=size[d[j]&7];ok&&c;c--){
      ok=args<4&&i+z<=f.n;
      if(ok){for(unsigned x=0;x<z;x++)arg[args]|=(uint32_t)f.b[i++]<<8*x;args++;}
    }
    int n=ok?dispatch(socket,wifi,f.b[0],f.b[1],arg,args,f.b+i,f.n-i,b+6):-1;
    b[0]=f.b[0];b[1]=n<0?NAK_FUJI:ACK_FUJI;b[5]=0;
    return packet128(b,6+(n<0?0:n),out);
  }
};
