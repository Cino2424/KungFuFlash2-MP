/* GAME128 client. The protocol is described in README.md. */
#include <string.h>
#include <peekpoke.h>
#include "net.h"
#include "dns.h"                            /* Net128/src */
#ifndef DNS1                                /* tests bring their own */
#define DNS1 1,1,1,1
#define DNS2 8,8,8,8
#define DNSPORT 53
#endif
enum{INFO=2,OPEN=5,WRITE,READ,CLOSE,SECURE=10};       /* our own commands, Link14 wire.h */
byte __fastcall__ iec_call(byte op);        /* FujiNet on the serial bus, iec.s */
#ifdef __C64__                              /* only that, no KFF2 and no link.s */
byte link_data[256],link_patience,fuji_dev=0x71,fuji_form;
word link_n,link_size;
#define link_take() ((void)0)
#define link_give() ((void)0)
#define link_restart() ((void)0)
#define link_hang() ((void)0)
#define link_call(op) 7
#define fuji_call(op) 7
byte __fastcall__ net_config(byte *six){return six[0];}     /* keeps the address of the game */
#else
extern byte link_data[256],link_patience;
extern word link_n,link_size;
void link_take(void);void link_give(void);void link_restart(void);void link_hang(void);
byte __fastcall__ link_call(byte op);
extern byte fuji_dev,fuji_form;             /* network commands of FujiNet: 79 open, 67 close, 82 read, 87 write, 83 status */
byte __fastcall__ fuji_call(byte op);
#endif
static byte way;                            /* who answers: 0 not known yet, 1 ESP firmware before 1.9, 2 FujiNet or our ESP from 1.9 on the KFF2, 3 FujiNet on the serial bus */
#define VERSION 1
#define FRAME (NET_MAX+4)

byte net_data[NET_MAX+1],net_size,net_from,net_seat,net_first,net_seed;
word net_delay;
static byte out[250],outn;                  /* sent but not confirmed: length, type, number, data */
static byte in[256];static word inp,inn;    /* bytes from the server */
static byte f[FRAME],fn,need;               /* the frame being put together */
char net_code[17];byte net_secure;
static byte hello[44],host[4];              /* hello: length, 'H', version, id, seen, game, name */
static word port_;
static byte tx,up,fell,over,asked,held,event;
static word since,spoke,retry;
#define ID (hello+3)
#define SEEN hello[7]

static word now(void){                      /* jiffies */
    byte h,l;
    do{h=PEEK(0xa1);l=PEEK(0xa2);}while(h!=PEEK(0xa1));
    return h*256u+l;
}
static byte ascii(byte c){
    if(c>=65&&c<=90)return c+32;
    if(c>=193&&c<=218)return c-128;
    return c<32||c>93?45:c;
}
static byte petscii(byte c){
    if(c>=97&&c<=122)return c-32;
    if(c>=65&&c<=90)return c+128;
    return c<32||c>93?45:c;
}
static byte copy(byte *d,const char *s,byte max){
    byte n=0;
    while(n<max&&s[n]){d[n]=ascii(s[n]);++n;}
    return n;
}
/* The TCP connection, the same for both ways. 0 is good. */
static byte fuji(byte op){return way==3?iec_call(op):fuji_call(op);}
static byte status(void){
    fuji_form=0;link_n=0;
    return fuji(83)||link_size!=4;     /* bytes waiting (2), connected, error */
}
static byte info(void){
    link_n=0;return link_call(INFO)||link_size!=4||link_data[0]!=1;
}
static byte tcp_open(const byte *ip,word port){
    static const byte head[10]={12,0,78,58,84,67,80,58,47,47};      /* read and write, no translation, N:TCP:// */
    byte *d=link_data+10;byte i,v,e;word k,m;
    if(way<2){
        memcpy(link_data,ip,4);link_data[4]=port&255;link_data[5]=port>>8;link_n=6;
        return link_call(OPEN);
    }
    memcpy(link_data,head,10);
    if(way==3)for(i=2;i<7;++i)if(i!=3)link_data[i]|=128;    /* capitals in PETSCII */
    for(i=0;i<4;++i){
        v=ip[i];
        if(v>99){*d++=48+v/100;}
        if(v>9){*d++=48+v/10%10;}
        *d++=48+v%10;*d++=i<3?46:58;
    }
    for(k=10000;k>port;k/=10);
    for(m=port;k;k/=10){*d++=48+(byte)(m/k);m%=k;}
    *d++=47;link_n=d-link_data;
    fuji_form=2;link_patience=6;e=fuji(79);link_patience=4;
    return e;
}
static byte tcp_write(const byte *p,byte n){       /* up to 250 */
    if(way<2){memmove(link_data,p,n);link_n=n;return link_call(WRITE);}
    if(way==3){memmove(link_data,p,n);link_n=n;return iec_call(87);}
    memmove(link_data+2,p,n);link_data[0]=n;link_data[1]=0;link_n=n+2;
    fuji_form=5;return fuji_call(87);
}
static byte tcp_read(void){                 /* link_size bytes in link_data, 0 if there is nothing yet */
    if(way<2){link_n=0;return link_call(READ);}
    if(status())return 1;
    if(!(link_data[0]|link_data[1])){link_size=0;return !link_data[2];}
    if(link_data[1]){link_data[0]=0;link_data[1]=1;}
    link_n=2;fuji_form=5;return fuji(82);
}
static void tcp_close(void){
    link_n=0;fuji_form=0;
    if(way<2)(void)link_call(CLOSE);else fuji(67);
}
static void lost(void){up=0;fell=1;}
static void push(const byte *p,byte n){
    if(tcp_write(p,n))lost();
    spoke=now();
}
static void confirmed(byte seq){
    byte n;
    while(outn&&!((byte)(seq-out[2])&128)){
        n=out[0]+1;outn-=n;memmove(out,out+n,outn);
    }
}
static byte queue(byte type,const byte *p,byte n){
    byte *d=out+outn;
    if(over||n>NET_MAX||(word)outn+n+3>sizeof out)return 0;
    d[0]=n+2;d[1]=type;d[2]=++tx;memcpy(d+3,p,n);outn+=n+3;
    if(up){if(!asked){asked=1;since=now();}push(d,n+3);}                      /* else it goes out with the next connection */
    return 1;
}
/* 1 = a whole frame in f, need bytes long */
static byte frame(void){
    byte c;
    while(inp<inn){
        c=in[inp++];
        if(!need){
            need=c;fn=0;
            if(!c||c>FRAME){lost();return 0;}
        }else{
            f[fn++]=c;
            if(fn==need){need=0;return 1;}
        }
    }
    return 0;
}
static byte fetch(void){
    if(tcp_read()){lost();return 0;}
    inp=0;inn=link_size;memcpy(in,link_data,inn);
    if(inn)asked=0;
    return 1;
}
static byte wifi(void){
    byte e;
    fuji_dev=0x70;fuji_form=0;link_n=0;     /* WiFi status, 3 is connected */
    e=!fuji(0xfa)&&link_size==1&&link_data[0]!=3?NET_NO_WIFI:NET_OK;
    fuji_dev=0x71;return e;
}
/* Is there a FujiNet on the serial bus or a KFF2? Asking the bus takes only milliseconds. */
static byte begin(void){
    byte w=way;
    way=3;if(!status())return NET_OK;
    way=w==3?0:w;
#if defined __C64__ || defined IECSIM
    return NET_NO_KFF;
#else
#ifndef VICE
    if(PEEK(0xde08)!=84)return NET_NO_KFF;
#endif
    link_take();
    return NET_OK;
#endif
}
/* Finds the FujiNet or the ESP, whatever state REMOTE128 or line noise have left behind (as in TERM128). */
static byte reach(byte tries){
    byte e;word t;
    if(way==3)return status()?NET_NO_ESP:wifi();
    for(;;){
        link_patience=1;e=NET_NO_ESP;
        if(way!=1&&!status())way=2;
        else if(way!=2&&!info()){
            e=link_data[3]?NET_OK:NET_NO_WIFI;
            if(!way)way=status()?1:2;       /* the first question may have been lost in half a frame of REMOTE128 */
        }else way=0;
        if(way==2)e=wifi();
        link_patience=4;
        if(way)return e;
        if(!--tries)break;
        for(t=now();now()-t<110;);          /* the ESP forgets half a frame and a high baud rate */
        link_hang();link_restart();
    }
    link_hang();link_restart();
    return NET_NO_ESP;
}
static byte dial(byte tries){
    byte e=reach(tries),i,c;word t;
    if(e)return e;
    if(hello[0]==43){                       /* with an invitation our own ESP encrypts, the code is the key */
        if(way>1){
            link_patience=1;if(way==2&&!info())way=1;
            link_patience=4;
            if(way>1){                     /* a real FujiNet does not have this */
                if(net_secure==1)return NET_NO_SERVER;
                net_secure=2;goto plain;
            }
        }
        memcpy(link_data,host,4);link_data[4]=port_&255;link_data[5]=port_>>8;
        for(i=0;i<16;++i){
            c=hello[28+i];
            if(!c)break;
            if(c>=97)c-=32;                 /* not with ?: here, cc65 -O made 0 of the digits */
            link_data[6+i]=c;
        }
        link_n=6+i;link_patience=10;e=link_call(SECURE);link_patience=4;
        if(e==8)return NET_NO_CODE;
        if(!e){net_secure=1;goto open;}
        if(e!=1||net_secure==1)return NET_NO_SERVER;       /* 1: our own ESP is older than 1.8 */
        net_secure=2;
    }
plain:
    if(tcp_open(host,port_))return NET_NO_SERVER;
open:
    inp=inn=0;need=0;asked=0;up=1;
    push(hello,hello[0]+1);
    for(t=now();up&&now()-t<240;){
        if(frame()){
            if(f[0]==88){up=0;return f[1]==2?NET_NO_CODE:NET_WRONG;}      /* X */
            if(f[0]!=87||fn!=7)break;               /* W, id, known, last number */
            if(!f[5]&&(ID[0]|ID[1]|ID[2]|ID[3])){over=1;up=0;return NET_OK;}
            memcpy(ID,f+1,4);
            confirmed(f[6]);
            if(outn)push(out,outn);
            if(!up)break;
            fell=0;
            return NET_OK;
        }
        fetch();
    }
    up=0;
    return NET_NO_SERVER;
}
static byte lookup(const char *s,byte *ip){
    static const byte servers[2][4]={{DNS1},{DNS2}};
    byte i,n,r;word t;
    for(i=0;i<2;++i){
        if(tcp_open(servers[i],DNSPORT))continue;
        n=dnsask((const byte*)s,link_data);
        if(!n)return NET_NO_NAME;
        if(tcp_write(link_data,n))continue;
        inn=0;
        for(t=now();now()-t<300;){
            if(tcp_read())break;
            if(inn+link_size>sizeof in)break;
            memcpy(in+inn,link_data,link_size);inn+=link_size;
            if(inn>2&&inn-2>=in[0]*256u+in[1]){
                r=dnsread(in+2,inn-2,ip);
                if(!r)return NET_OK;
                if(r==1)return NET_NO_NAME;
                break;
            }
        }
    }
    return NET_NO_SERVER;
}
byte net_find(const char *s,byte *six){
    static char name[65];static byte ip[4];
    byte n,e;word port=six[4]+256u*six[5],v;
    while(*s==32)++s;
    for(n=0;*s&&*s!=58&&*s!=32;++s){if(n>63)return NET_NO_NAME;name[n++]=*s;}
    name[n]=0;
    while(*s==32)++s;
    if(*s==58){
        for(port=0,++s;*s>=48&&*s<=57;++s){
            v=*s-48;if(port>6553||(port==6553&&v>5))return NET_NO_NAME;
            port=port*10+v;
        }
        if(!port)return NET_NO_NAME;
        while(*s==32)++s;
    }
    if(*s||!n)return NET_NO_NAME;
    if(!dotted((const byte*)name,ip)){
        if(name[n-1]==46)name[--n]=0;       /* a full stop at the end is allowed */
        for(e=0;e<n&&((name[e]>=48&&name[e]<=57)||name[e]==46);++e);
        if(e==n)return NET_NO_NAME;         /* only digits: a mistyped address */
        if((e=begin())!=0)return e;
        e=reach(4);if(!e)e=lookup(name,ip);
        tcp_close();
        link_give();
        if(e)return e;
    }
    if(!ip[0])return NET_NO_NAME;
    memcpy(six,ip,4);six[4]=port&255;six[5]=port>>8;
    return NET_OK;
}
byte net_open(const byte *ip,word port,const char *game,const char *name){
    byte e;
    memcpy(host,ip,4);port_=port;
    memset(hello,0,sizeof hello);
    hello[0]=27;hello[1]=72;hello[2]=VERSION;
    if(net_code[0]){
        hello[0]=43;hello[2]=VERSION+1;
        if(copy(hello+28,net_code,16)<12)return NET_NO_CODE;
        for(e=28;e<44;++e){                 /* only letters and digits, else the ESP would not take it as a key */
            byte c=hello[e];
            if(c&&(c<48||(c>57&&c<97)||c>122))return NET_NO_CODE;
        }
    }
    copy(hello+8,game,8);copy(hello+16,name,NET_NAME);
    if(net_secure)way=0;                    /* the last one had to use our own commands */
    outn=tx=over=fell=held=net_secure=0;net_delay=0;
    if((e=begin())!=0)return e;
    e=dial(4);
    if(e)link_give();
    return e;
}
void net_hold(void){held=1;}
static byte poll(void){
    static byte ping[3]={2,80,0};           /* P, last number seen */
    byte n,i,e;
    if(over)return NET_NONE;
    if(fell){fell=0;retry=now()-120;return NET_OFFLINE;}
    if(!up){
        if(now()-retry<120)return NET_NONE;
        e=dial(1);retry=now();fell=0;
        if(over)return NET_ENDED;
        return e?NET_NONE:NET_ONLINE;
    }
    if(!frame()){
        if(!up||!fetch())return NET_NONE;
        if(asked){if(now()-since>600)lost();}
        else if(now()-spoke>120){
            ping[2]=SEEN;asked=1;since=now();
            push(ping,3);
        }
        if(!frame())return NET_NONE;
    }
    if(f[0]==65&&fn==2){confirmed(f[1]);net_delay=now()-since;return NET_NONE;}       /* A */
    if(f[0]==80){net_delay=now()-since;return NET_NONE;}        /* P */
    if(fn<3||f[1]!=(byte)(SEEN+1))return NET_NONE;              /* had it already */
    ++SEEN;
    net_from=f[2];
    n=net_size=fn-3;
    memcpy(net_data,f+3,n);net_data[n]=0;
    i=0;
    switch(f[0]){
    case 86:e=NET_ROOM;i=1;break;           /* V */
    case 69:return NET_ROOMS;               /* E */
    case 78:e=NET_PLAYER;i=1;break;         /* N */
    case 83:net_seat=f[2];net_first=net_data[0];net_seed=net_data[1];return NET_START;     /* S */
    case 68:return NET_DATA;                /* D */
    case 67:e=NET_CHAT;i=1;break;           /* C */
    case 79:return NET_AWAY;                /* O */
    case 66:return NET_BACK;                /* B */
    case 76:return NET_LEFT;                /* L */
    case 88:return NET_REFUSED;             /* X */
    default:return NET_NONE;
    }
    if(i)for(i=0;i<n;++i)net_data[i]=petscii(net_data[i]);
    return e;
}
byte net_poll(void){
    if(held)held=0;else event=poll();
    return event;
}
byte net_rooms(void){static const byte all=1;return queue(86,&all,1);}      /* those with a password too */
byte net_join(const char *room,byte players){
    byte b[NET_NAME+1];
    b[0]=players;return queue(74,b,1+copy(b+1,room,NET_NAME));
}
static byte locked(byte type,const char *room,const char *password,byte players){
    byte b[NET_NAME+13];
    memset(b,0,sizeof b);b[0]=players;copy(b+1,room,NET_NAME);
    return queue(type,b,13+copy(b+13,password,12));
}
byte net_host(const char *room,const char *password,byte players){return locked(72,room,password,players);}
byte net_enter(const char *room,const char *password,byte players){return locked(75,room,password,players);}
byte net_send(const void *p,byte n){return queue(68,p,n);}
byte net_chat(const char *s){
    byte b[NET_MAX];
    return queue(67,b,copy(b,s,NET_MAX));
}
byte net_again(void){return queue(82,0,0);}
byte net_leave(void){return queue(76,0,0);}
void net_close(void){
    static const byte bye[2]={1,90};        /* Z */
    if(up)push(bye,2);
    tcp_close();
    up=0;over=1;
    link_give();
}
