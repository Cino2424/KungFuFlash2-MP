#ifndef LINK128_WIRE_H
#define LINK128_WIRE_H
#include <stdint.h>
/* FujiBus packet, no parameter descriptors. Private device and payload. */
#define DEV128 0xe7
#define LIMIT128 272
enum { PING128=1, INFO128, PUT128, GET128, OPEN128, WRITE128, READ128, CLOSE128, BAUD128, SECURE128 };
enum { OK128=0, BAD128, RANGE128, NO_WIFI128, SOCKET128, CLOSED128, FRAME128, TIME128, DENIED128 };
typedef struct {
    uint8_t b[LIMIT128];
    uint16_t n;
    uint8_t active,esc,bad;
} Frame128;
static uint8_t sum128(const uint8_t *b,uint16_t n){
    uint16_t i,v=0;
    for(i=0;i<n;++i)if(i!=4){v+=b[i]; v=(v&255)+(v>>8);}
    return (uint8_t)v;
}
static uint8_t push128(Frame128 *f,uint8_t v){
    if(v==192){
        if(!f->active || !f->n){
            f->n=0;f->bad=f->esc=0;f->active=1;return 0;
        }
        f->active=0;
        /* 0x70 to 0x78 are the devices of FujiNet, see fuji.h. They have no sequence number. */
        return !f->bad && !f->esc && (f->b[0]==DEV128 ? f->n>=7 && f->b[5]==0 :
          f->n>=6 && f->b[0]>=0x70 && f->b[0]<=0x78) && f->b[2]==(uint8_t)f->n && f->b[3]==(f->n>>8) &&
          f->b[4]==sum128(f->b,f->n);
    }
    if(!f->active || f->bad)return 0;
    if(f->esc){
        f->esc=0;
        if(v==220)v=192;else if(v==221)v=219;else {f->bad=1;return 0;}
    }else if(v==219){f->esc=1;return 0;}
    if(f->n>=LIMIT128){f->bad=1;return 0;}
    f->b[f->n++]=v;return 0;
}
/* Fills in length and checksum. b[0] is the device, b[1] the command, b[5] the descriptor. */
static uint16_t packet128(uint8_t *b,uint16_t n,uint8_t *dst){
    uint16_t i,k=0;uint8_t v;
    if(n<6 || n>LIMIT128)return 0;
    b[2]=(uint8_t)n;b[3]=(uint8_t)(n>>8);b[4]=sum128(b,n);
    dst[k++]=192;
    for(i=0;i<n;i++){
        v=b[i];
        if(v==192 || v==219){dst[k++]=219;v=(v==192)?220:221;}
        dst[k++]=v;
    }
    dst[k++]=192;return k;
}
static uint16_t encode128(uint8_t *b,uint16_t n,uint8_t *dst){
    if(n<7)return 0;
    b[0]=DEV128;b[5]=0;return packet128(b,n,dst);
}
#endif
