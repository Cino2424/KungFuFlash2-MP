/* Pattern for a game with the title pages: everybody rolls a die, the higher number wins.
   Alone against the C128 without network, or against others in a room with a password. */
#include <conio.h>
#include <cbm.h>
#include <stdlib.h>
#include <peekpoke.h>
#include "titel.h"
static byte dice(void){return rand()%6+1;}
static void alone(void){                    /* no net_ function here */
    byte c;
    clrscr();cputs("Einzelspieler: RETURN wuerfelt, STOP beendet\r\n");
    while((c=cbm_k_getin())!=3)if(c==13)cprintf("Ich %u, Computer %u\r\n",dice(),dice());
}
static void online(void){
    byte c,mine=0,over=0;
    clrscr();cprintf("Raum %s, STOP beendet\r\n",titel_raum);
    while((c=cbm_k_getin())!=3){
        if(over&&c==13){over=0;net_again();cputs("Warte auf den anderen\r\n");}
        switch(net_poll()){
        case NET_PLAYER:cprintf("Platz %u: %s\r\n",net_from+1,net_data);break;
        case NET_START:mine=dice();net_send(&mine,1);break;
        case NET_DATA:cprintf("Ich %u, Gegner %u, RETURN: noch einmal\r\n",mine,net_data[0]);over=1;break;
        case NET_AWAY:case NET_OFFLINE:cputs("Verbindung verloren, warte\r\n");break;
        case NET_BACK:case NET_ONLINE:cputs("Es geht weiter\r\n");break;
        case NET_LEFT:titel_meldung="Der Gegner ist gegangen.";return;
        case NET_REFUSED:case NET_ENDED:titel_meldung="Die Partie gibt es nicht mehr.";return;
        }
    }
}                                           /* titel() closes the connection */
int main(void){
    byte m;
    titel_an();
    while((m=titel("WUERFELN","WURF",2))!=TITEL_ENDE){
        srand(PEEKW(0xa1));
        if(m==TITEL_ALLEIN)alone();else online();
    }
    titel_aus();
    return 0;
}
