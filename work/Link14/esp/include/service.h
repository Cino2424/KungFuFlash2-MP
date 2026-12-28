#pragma once
#include "wire.h"
#include "fuji.h"
#include <string.h>
// SECURE128 is OPEN128 with TLS: address, port, then 12 to 16 characters of a code both ends know.
// Sockets without secure() answer BAD128, as firmware before 1.8 does.
template<class S> auto secure128(S &s,const uint8_t *p,uint16_t port,const char *code,int)->decltype(s.secure(p,port,code)){return s.secure(p,port,code);}
template<class S> uint8_t secure128(S&,const uint8_t*,uint16_t,const char*,long){return BAD128;}
// One outbound IPv4 TCP socket. RAM pages are volatile and cleared at boot.
template<class Socket> struct Service128 {
  Socket socket;        // shared by our own commands and those of FujiNet, the last OPEN wins
  Fuji128<Socket> fuji;
  uint8_t *memory=nullptr;
  uint16_t pages=0;
  bool wifi=false;
  uint8_t baud=0;       // asked for by BAUD128, the caller switches after sending the answer
  unsigned dispatch(uint8_t cmd,const uint8_t *p,unsigned n,uint8_t *o){
    *o=BAD128;
    switch(cmd){
      case PING128:
        if(n>256)break;
        *o=OK128;memcpy(o+1,p,n);return 1+n;
      case INFO128:
        if(n)break;
        *o=OK128;o[1]=1;o[2]=pages&255;o[3]=pages>>8;o[4]=wifi;return 5;
      case PUT128: case GET128:{
        if(n!=(cmd==PUT128?258u:2u))break;
        unsigned page=p[0]+256u*p[1];
        if(!memory||page>=pages){*o=RANGE128;break;}
        auto ptr=memory+page*256;
        *o=OK128;
        if(cmd==PUT128){memcpy(ptr,p+2,256);return 1;}
        memcpy(o+1,ptr,256);return 257;
      }
      case OPEN128:
        if(n!=6||!(p[4]|p[5]))break;
        if(!wifi){*o=NO_WIFI128;break;}
        socket.stop();fuji.forget();
        *o=socket.open(p,p[4]+256u*p[5])?OK128:SOCKET128;break;
      case SECURE128:{
        char code[17];unsigned i;
        if(n<18||n>22||!(p[4]|p[5]))break;
        for(i=0;i<n-6;i++)if(p[6+i]<33||p[6+i]>126)return 1;
        memcpy(code,p+6,n-6);code[n-6]=0;
        if(!wifi){*o=NO_WIFI128;break;}
        socket.stop();fuji.forget();
        *o=secure128(socket,p,p[4]+256u*p[5],code,0);break;
      }
      case WRITE128:
        if(!n||n>256)break;
        if(!socket.sendAll(p,n)){socket.stop();*o=SOCKET128;}else *o=OK128;
        break;
      case READ128:{
        if(n)break;
        int got=socket.pollRead(o+1,256);
        if(got<0){*o=CLOSED128;break;}
        *o=OK128;return 1+got;
      }
      case CLOSE128:socket.stop();fuji.forget();*o=OK128;break;
      case BAUD128:
        if(n!=1)break;
        if(p[0]>2){*o=RANGE128;break;}
        baud=p[0];*o=OK128;break;
    }
    return 1;
  }
  unsigned reply(const Frame128 &f,uint8_t *out){
    if(f.b[0]!=DEV128)return fuji.reply(socket,wifi,f,out);
    uint8_t b[LIMIT128];b[1]=f.b[1];b[6]=f.b[6];
    unsigned n=dispatch(b[1],f.b+7,f.n-7,b+7);
    return encode128(b,n+7,out);
  }
};
