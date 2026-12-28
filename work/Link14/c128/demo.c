#include <c128.h>
#include <conio.h>
#include <cbm.h>
#include <time.h>
#include <stdio.h>
#include <string.h>
#include "link.h"
static unsigned char e,ip[4],choice,other,score,foe,roundno;
static unsigned i;
static const char *names[]={"","stein","papier","schere"};
static void bar(void){textcolor(COLOR_CYAN);chline(76);cputs("\r\n");textcolor(COLOR_WHITE);}
static void title(void){
    clrscr();textcolor(COLOR_CYAN);
    cputs("LINK 128     /     J3 + ESP32                       01   NETZWERKTEST\r\n");bar();
}
static unsigned char check(void){
    if(link_size!=256)return 0;
    for(i=0;i<256;++i)if(link_data[i]!=(unsigned char)(i^0xa5))return 0;
    return 1;
}
static unsigned char host(void){
    unsigned v=0,d=0,k=0;unsigned char c;
    cputs("IPv4 des Servers (Port 6400, STOP = Ende): ");
    for(;;){
        c=cgetc();if(c==3)return 0;
        if(c==20){cputs("\r\nNeu: ");v=d=k=0;continue;}
        if(c>=48&&c<=57&&d<3&&v*10+c-48<256){v=v*10+c-48;++d;cputc(c);}
        if(d && ((c==46&&k<3)||(c==13&&k==3))){
            ip[k++]=(unsigned char)v;d=v=0;
            if(k==4){cputs("\r\n");return 1;}cputc('.');
        }
    }
}
static void game(void){
    clock_t t;
    title();cputs("STEIN   /   PAPIER   /   SCHERE                 Drei Runden\r\n\r\n");
    for(roundno=1;roundno<=3;++roundno){
        cprintf("Runde %u    1 Stein   2 Papier   3 Schere   STOP Ende\r\n",(unsigned)roundno);
        do{choice=cgetc();if(choice==3)return;}while(choice<49||choice>51);
        choice-=48;link_data[0]=choice;e=link_write(1);if(e)return;
        cprintf("Du: %-7s  Warte auf Gegenzug ...\r\n",names[choice]);
        t=clock();
        do{
            if(kbhit()&&cgetc()==3)return;
            if(clock()-t>90*CLOCKS_PER_SEC){e=7;return;}
            waitvsync();waitvsync();waitvsync();
            e=link_read();if(e)return;
        }while(!link_size);
        other=link_data[0];if(other<1||other>3){e=6;return;}
        if(other!=choice){if((choice+3-other)%3==1)++score;else ++foe;}
        cprintf("Gast: %-7s  Spielstand  %u : %u\r\n\r\n",names[other],(unsigned)score,(unsigned)foe);
    }
    bar();cputs(score==foe?"Remis":score>foe?"Gewonnen!":"Verloren");
}
static void run(void){
    e=link_init();if(e)return;
    cprintf("J3 aktiv     PSRAM %u KiB     WLAN %s\r\n\r\n",link_pages/4,link_wifi?"verbunden":"offline");
    if(!link_pages){e=2;return;}
    for(i=0;i<256;++i)link_data[i]=(unsigned char)(i^0xa5);
    e=link_ping();if(e)return;if(!check()){e=6;return;}
    cputs("OK    Alle 256 Bytewerte uebertragen\r\n");
    e=link_put(link_pages-1);if(e)return;
    memset(link_data,0,256);
    e=link_get(link_pages-1);if(e)return;if(!check()){e=6;return;}
    cputs("OK    Letzte PSRAM-Seite geschrieben und gelesen\r\n\r\n");
    if(!link_wifi){cputs("Fuer das Spiel zuerst in T80 WLAN verbinden.\r\n");return;}
    if(!host())return;
    e=link_open(ip,6400);if(e)return;
    game();link_close();
}
int main(void){
    unsigned char mode,fastmode=isfast();
    slow();mode=videomode(VIDEOMODE_80COL);cbm_k_bsout(14);title();
    run();if(e!=8)link_end();
    if(e==8)cputs("Keine T80-Hardware. KFF2: REU aus, F6, SLOW.\r\n");
    else if(e)cprintf("\r\nFehler %u (siehe Anleitung)\r\n",(unsigned)e);
    cputs("\r\nTaste fuer BASIC");cgetc();videomode(mode);if(fastmode)fast();return 0;
}
