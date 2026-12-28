#include "link.h"
#include "wire.h"
#include <string.h>
#ifndef LINK_SIM
#include <peekpoke.h>
#include <time.h>
#define BUS_READ(a) PEEK(a)
#define BUS_WRITE(a,v) POKE(a,v)
#else
extern uint8_t sim_read(uint16_t);
extern void sim_write(uint16_t,uint8_t);
#define BUS_READ(a) sim_read(a)
#define BUS_WRITE(a,v) sim_write(a,v)
#endif
#define ID128 0xde08
#define DATA128 0xde0a
#define ST128 0xde09
static uint8_t tx[LIMIT128],wire[2*LIMIT128+2],seq;
static Frame128 rx;
uint8_t link_data[256],link_wifi;
uint16_t link_size,link_pages;
uint8_t link_init(void){
    uint16_t i=8192;
    if(BUS_READ(ID128)!=84 || (BUS_READ(ST128)&62)!=32)return 8;
    BUS_WRITE(ID128,0);
    while((BUS_READ(ST128)&128)&&i)--i;
    BUS_WRITE(ID128,84);
    return link_info();
}
void link_end(void){BUS_WRITE(ID128,0);}
static uint8_t call128(uint8_t op,uint16_t size){
    uint16_t i,n,guard;
#ifndef LINK_SIM
    clock_t start;
#endif
    link_size=0;tx[1]=op;tx[6]=++seq;
    n=encode128(tx,size+7,wire);
    rx.active=0;
    for(i=0;i<n;++i){
        guard=60000u;
        while(!(BUS_READ(ST128)&64))if(!--guard)return TIME128;
        BUS_WRITE(DATA128,wire[i]);
    }
#ifndef LINK_SIM
    start=clock();
#endif
    guard=60000u;
    for(;;){
        if(BUS_READ(ST128)&1)return FRAME128;
        if(BUS_READ(ST128)&128){
            if(push128(&rx,BUS_READ(DATA128))&&rx.n>=8&&rx.b[1]==op&&rx.b[6]==seq){
                if(rx.b[7])return rx.b[7];
                if(rx.n>264)return FRAME128;
                link_size=rx.n-8;
                if(link_size)memcpy(link_data,rx.b+8,link_size);
                return 0;
            }
        }
#ifdef LINK_SIM
        if(!--guard)return TIME128;
#else
        if((++guard&127)==0 && (clock_t)(clock()-start)>6*CLOCKS_PER_SEC)return TIME128;
#endif
    }
}
uint8_t link_info(void){
    uint8_t e=call128(INFO128,0);
    if(e)return e;
    if(link_size!=4||link_data[0]!=1)return FRAME128;
    link_pages=link_data[1]+256u*link_data[2];link_wifi=link_data[3];return 0;
}
uint8_t link_ping(void){
    memcpy(tx+7,link_data,256);return call128(PING128,256);
}
static void page128(uint16_t page){tx[7]=(uint8_t)page;tx[8]=(uint8_t)(page>>8);}
uint8_t link_put(uint16_t page){
    page128(page);memcpy(tx+9,link_data,256);return call128(PUT128,258);
}
uint8_t link_get(uint16_t page){page128(page);return call128(GET128,2);}
uint8_t link_open(const uint8_t *ip,uint16_t port){
    memcpy(tx+7,ip,4);tx[11]=(uint8_t)port;tx[12]=(uint8_t)(port>>8);
    return call128(OPEN128,6);
}
uint8_t link_write(uint16_t n){
    if(n==0||n>256)return BAD128;
    memcpy(tx+7,link_data,n);return call128(WRITE128,n);
}
uint8_t link_read(void){return call128(READ128,0);}
uint8_t link_close(void){return call128(CLOSE128,0);}
