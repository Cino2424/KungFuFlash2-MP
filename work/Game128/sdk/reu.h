/* Optional: memory of the REU in the KFF2 (1 MB), firmware 2.T7 and later. Works next to the
   network. Not everybody has one, so the game must also run when reu_there() is 0.
   Registers $DF00-$DF1F belong to the game, everything else in $DE00-$DFFF does not.
   Call it from the main program, not from an interrupt. Only for RAM of bank 0 below $C000. */
#ifndef GAME128_REU_H
#define GAME128_REU_H
#include <peekpoke.h>
#define REU_STASH 0x90              /* C128 to REU */
#define REU_FETCH 0x91              /* REU to C128 */
static unsigned char reu_there(void){
    unsigned char i;
    for(i=0x55;;i=0xaa){            /* the address register keeps what is written */
        POKE(0xdf04,i);POKE(0xdf05,~i&255);
        if(PEEK(0xdf04)!=i||PEEK(0xdf05)!=(~i&255))return 0;
        if(i==0xaa)return 1;
    }
}
/* n bytes, 0 would be 64 KB. bank 0 to 15. The C128 stands still meanwhile, 1 KB takes about 1 ms,
   so better several calls of 2 KB than a large one while music plays. */
static void reu(unsigned char what,void *ram,unsigned int address,unsigned char bank,unsigned int n){
    unsigned char speed;
    __asm__("php");__asm__("sei");  /* an interrupt before the start would switch the memory */
    speed=PEEK(0xd030);POKE(0xd030,speed&0xfe);     /* 1 MHz */
    POKEW(0xdf02,(unsigned int)ram);POKEW(0xdf04,address);POKE(0xdf06,bank);POKEW(0xdf07,n);
    POKE(0xdf09,0);POKE(0xdf0a,0);
    POKE(0xdf01,what);
    POKE(0xd030,speed);
    __asm__("plp");
}
#endif
