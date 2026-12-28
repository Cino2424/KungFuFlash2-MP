/* Smallest game with GAME128: everybody rolls a die, the higher number wins. */
#include <conio.h>
#include <cbm.h>
#include <peekpoke.h>
#include "net.h"
#include "config.h"
static byte ip[6]={HOST,PORT&255,PORT>>8};  /* address and port as built */
int main(void){
    byte e,mine;
    net_config(ip);                             /* C128.TXT on the KFF2 card */
    if((e=net_open(ip,ip[4]+256u*ip[5],"MINI","C128"))!=0){cprintf("Fehler %u\r\n",e);return 0;}
    net_join("",2);                             /* any open room for two */
    cputs("Warte auf Mitspieler, STOP = Ende\r\n");
    while(cbm_k_getin()!=3){
        e=net_poll();
        if(e==NET_START){
            mine=(net_seed+PEEK(0xa2))%6+1;
            net_send(&mine,1);
        }
        if(e==NET_DATA){
            cprintf("Ich %u, Gegner %u\r\n",mine,net_data[0]);
            net_again();                        /* next round */
        }
        if(e==NET_LEFT||e==NET_ENDED)break;
    }
    net_close();
    return 0;
}
