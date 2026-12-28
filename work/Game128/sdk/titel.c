/* Title pages, see titel.h. Only KERNAL output, the VDC is touched for the cursor alone. */
#include <c128.h>
#include <cbm.h>
#include <conio.h>
#include <string.h>
#include <peekpoke.h>
#include "titel.h"
#include "config.h"
#define put cbm_k_bsout
#define ALLE 6434                           /* port for everybody, 6433 is the server at home */
char titel_name[NET_NAME+1]="C128",titel_raum[NET_NAME+1],titel_passwort[13];
const char *titel_meldung;byte titel_test,titel_ab;
static byte ip[6]={HOST,PORT&255,PORT>>8};  /* address and port */
static char address[52],port[6];
static byte cursor10,mode,wasfast,verbunden,ruhig,ended;
static byte seite,host;                     /* 0 title, 1 host or client, 2 the form */
static word irq;
static const char *spiel_,*kennung_;static byte plaetze_;

/* ---------------------------------------------------------------- screen */
static byte vdc(byte r,byte v,byte write){
    asm("php");asm("sei");
    POKE(0xd600,r);while(!(PEEK(0xd600)&128));
    if(write)POKE(0xd601,v);else v=PEEK(0xd601);
    asm("plp");
    return v;
}
void titel_bild(byte an){                   /* the kernal's own interrupt instead of REMOTE128 */
    if(an==ruhig)return;
    asm("php");asm("sei");
    if(an){
        irq=PEEKW(0x314);
        if(irq>=0x1300&&irq<0x1c00)POKEW(0x314,0xfa65);
    }else POKEW(0x314,irq);
    asm("plp");
    ruhig=an;
}
static void out(const char *s){while(*s)put(*s++);}
static void field(const char *s,byte n){while(n&&*s){put(*s++);--n;}while(n--)put(32);}
static void at(byte x,byte y,const char *s){gotoxy(x,y);out(s);}
static void normal(void){                   /* the kernal's own screen again */
    titel_bild(1);
    asm("jsr $ff62");
    POKE(0xe5,0);POKE(0xe4,24);POKE(0xe6,0);POKE(0xe7,79);
    vdc(10,cursor10,1);vdc(26,vdc(26,0,0)&0xf0,1);
    titel_bild(0);
    put(27);put('n');put(14);put(146);put(5);put(147);
}
static void head(const char *s){
    put(147);put(159);gotoxy(2,1);out(spiel_);out("   /   ");out(s);put(5);
}
static void message(void){
    const char *s=titel_meldung;
    if(!s)return;
    put(158);gotoxy(3,20);
    for(;*s;++s)if(*s==13||*s==10)gotoxy(3,21);else put(*s);
    put(5);titel_meldung=0;
}
static char num[6];
static const char *digits(word n){
    byte i=5;num[5]=0;
    do{num[--i]=48+n%10;n/=10;}while(n);
    return num+i;
}
static word now(void){
    byte h,l;
    do{h=PEEK(0xa1);l=PEEK(0xa2);}while(h!=PEEK(0xa1));
    return h*256u+l;
}
static byte input(byte x,byte y,char *s,byte max){      /* 0 = stopped, s is as before */
    static char old[52];byte n=strlen(s),c;
    strcpy(old,s);
    for(;;){
        gotoxy(x,y);field(s,n);put(18);put(32);put(146);field("",max-n);
        while(!(c=cbm_k_getin()))if(verbunden&&net_poll()==NET_ENDED)ended=1;     /* keeps the connection */
        if(c==13)return 1;
        if(c==3||c==27){strcpy(s,old);return 0;}
        if(c==20){if(n)s[--n]=0;}
        else if(n<max&&((c>=32&&c<=90&&c!=34)||(c>=193&&c<=218))){s[n++]=c;s[n]=0;}
    }
}
static byte setport(const char *s){
    word v=0;byte d;
    for(;*s;++s){
        d=*s-48;
        if(d>9||v>6553||(v==6553&&d>5))return 0;
        v=v*10+d;
    }
    if(!v)return 0;
    ip[4]=v&255;ip[5]=v>>8;strcpy(port,digits(v));
    return 1;
}
static byte split(void){                    /* a port behind the address goes to its own field */
    char *p=strchr(address,58);
    if(!p)return 1;
    if(!setport(p+1))return 0;
    *p=0;return 1;
}

/* ---------------------------------------------------------------- network */
static void trennen(void){if(verbunden){net_close();verbunden=0;}}
static const char *grund(byte n){
    static const char *why[]={"","Der Raum ist schon voll oder spielt gerade.","Das geht mit diesem Namen oder an diesem Spielserver nicht.",
        "Der Spielserver hat in diesem Spiel einen Fehler.","Das Passwort stimmt nicht.","Diesen Raum gibt es nicht mehr.",
        "Zu viele falsche Passwoerter. Bitte fuenf Minuten warten."};
    return n<7?why[n]:why[2];
}
/* After joining: 0 = in the room, 1 = refused or given up, with titel_meldung */
static byte warten(void){
    word t=now();byte e;
    for(;;){
        e=net_poll();
        if(e==NET_ROOM&&host)strcpy(titel_raum,(char*)net_data);
        if(e==NET_PLAYER){net_hold();return 0;}
        if(e==NET_REFUSED){titel_meldung=grund(net_from);return 1;}
        if(e==NET_ENDED||ended){ended=1;titel_meldung="Der Spielserver wurde neu gestartet. Bitte neu verbinden.";return 1;}
        if(e==NET_OFFLINE||e==NET_ONLINE)t=now();
        if(now()-t>900){titel_meldung="Der Spielserver antwortet nicht. Kennt er schon Raeume mit Passwort?";ended=1;return 1;}
        if(cbm_k_getin()==3){titel_meldung="Abgebrochen.";ended=1;return 1;}
    }
}
#define ROOMS 12
static char rooms[ROOMS][NET_NAME+1];static byte many[ROOMS];
static void zeile(byte i,byte sel,byte total){
    gotoxy(3,6+i);
    if(i==sel&&total)put(18);
    if(i<total){
        field(rooms[i],16);field(digits(many[i]&127),2);field(many[i]&128?"Spieler   mit Passwort":"Spieler   offen",52);
    }else field(!i?"Noch kein Raum offen. Der Host muss zuerst seinen Raum eroeffnen.":"",70);
    put(146);
}
static void liste(byte sel,byte total){byte i;for(i=0;i<ROOMS;++i)zeile(i,sel,total);}
static void passwort(void){gotoxy(3,19);out("Passwort: ");field(titel_passwort[0]?(const char*)titel_passwort:(const char*)"keins",14);}
static byte raeume(void){                   /* 1 = in a room */
    byte e,c,n,total,sel;word t;
neu:
    head("Raeume");n=total=sel=0;ended=0;
    if(net_code[0])at(3,3,net_secure==1?"Die Verbindung ist verschluesselt.":"NICHT verschluesselt, der ESP32 braucht Firmware 1.8.");
    at(3,4,"Raum waehlen und beitreten. Neue Raeume erscheinen von selbst.");
    at(3,23,"Cursor waehlen   RETURN beitreten   K Passwort   Z oder STOP zurueck");
    liste(0,0);passwort();message();net_rooms();t=now();
    for(;;){
        e=net_poll();
        if(e==NET_ROOM&&n<ROOMS){
            net_data[NET_NAME]=0;
            if(n>=total||strcmp(rooms[n],(char*)net_data)||many[n]!=net_from){strcpy(rooms[n],(char*)net_data);many[n]=net_from;if(n<total)zeile(n,sel,total);}
            ++n;
        }
        if(e==NET_ROOMS){
            if(n!=total){total=n;if(sel>=total)sel=0;liste(sel,total);}
            n=0;t=now();
        }
        if(e==NET_OFFLINE)at(3,20,"Verbindung verloren, waehle neu ...");
        if(e==NET_ONLINE){at(3,20,"                                   ");net_rooms();n=0;t=now();}
        if(e==NET_ENDED||ended){ended=0;titel_meldung="Der Spielserver wurde neu gestartet. Bitte neu verbinden.";return 0;}
        if(!n&&now()-t>150){net_rooms();t=now();}
        c=cbm_k_getin();
        if(c==3||c==27||c=='z')return 0;
        if(c=='k'){input(13,19,titel_passwort,12);passwort();net_rooms();n=0;t=now();}
        if(!total)continue;
        if(c==17||c==145){
            e=sel;
            if(c==17)sel=sel+1<total?sel+1:0;else sel=sel?sel-1:total-1;
            zeile(e,sel,total);zeile(sel,sel,total);
        }
        if(c==13){
            if(many[sel]&128&&!titel_passwort[0]&&!input(13,19,titel_passwort,12)){passwort();continue;}
            strcpy(titel_raum,rooms[sel]);
            net_enter(titel_raum,many[sel]&128?(const char*)titel_passwort:(const char*)"",plaetze_);
            if(!warten()){if(!(many[sel]&128))titel_passwort[0]=0;return 1;}
            if(ended)return 0;
            goto neu;
        }
    }
}
static byte los(byte test){                 /* 1 = in a room */
    static const char *why[]={"","Der ESP32 antwortet nicht.","Der ESP32 hat kein WLAN.",
        "Der Spielserver antwortet nicht. Laeuft er, und stimmen Adresse und Port?",
        "Der Spielserver hat eine andere Version oder kennt dieses Spiel nicht.",
        "Diese Adresse gibt es nicht. Beispiele: 192.168.0.10  oder  name.de",
        "Der Spielserver verlangt eine Einladung. Mit E eingeben."};
    byte e;
    gotoxy(3,20);field("Verbinde ...",74);gotoxy(3,21);field("",74);
    ended=0;e=net_find(address,ip);
    if(!e)e=net_open(ip,ip[4]+256u*ip[5],kennung_,titel_name);
    if(e){
        if(e==NET_NO_CODE&&net_secure==2)titel_meldung="Hier geht es nur verschluesselt, dazu braucht der ESP32 Firmware 1.8.";
        else if(e==NET_NO_KFF)titel_meldung="KFF2 nicht bereit: im Menue F6 druecken, vor Version 2.T7 REU aus.";
        else titel_meldung=why[e];
        return 0;
    }
    verbunden=1;
    if(!host&&!test)e=raeume();
    else{
        strcpy(titel_raum,titel_name);
        if(test)net_join("*",plaetze_);else net_host(titel_name,titel_passwort,plaetze_);
        e=!warten();
    }
    if(!e)trennen();
    return e;
}

/* ---------------------------------------------------------------- pages */
static void formular(void){
    head(host?"Mehrspieler als Host":"Mehrspieler als Client");
    at(3,4,"A   Spielserver     ");field(address,51);
    at(3,6,"P   Port            ");field(port,5);out("    6434 fuer alle, 6433 nur im Heimnetz");
    at(3,8,"N   Dein Name       ");field(titel_name,14);
    at(3,10,"K   Passwort        ");field(titel_passwort[0]?(const char*)titel_passwort:(const char*)"keins",18);
    out(host?"gibst du vor":"bekommst du vom Host");
    at(3,12,"E   Einladung       ");field(net_code[0]?(const char*)net_code:(const char*)"keine",18);out("nur falls der Server eine will");
    at(3,15,host?"RETURN   Raum eroeffnen":"RETURN   Raeume suchen");
    at(3,17,"Z, STOP  zurueck");
    if(titel_test)at(30,17,"T   Test: zwei Runden von selbst");
    put(155);at(3,23,"Die Fernsteuerung des C128 ist waehrend des Spiels getrennt.");put(5);
}
static void anzeigen(void){
    if(seite==2)formular();
    else if(seite){
        head("Mehrspieler");
        at(3,5,"H   Host      eroeffnet einen Raum und gibt das Passwort vor");
        at(3,7,"C   Client    tritt dem Raum eines Hosts bei");
        at(3,10,"Z oder STOP   zurueck");
    }else{
        head("Commodore 128");
        at(3,5,"1   Einzelspieler    allein, ohne Netzwerk");
        at(3,7,"2   Mehrspieler      gegen andere, als Host oder Client");
        at(3,10,"Q   Ende");
    }
    message();
}
static void feld(byte c){
    static char t[18];
    if(c=='a'){
        static char last[52];strcpy(last,address);
        if(input(23,4,address,51)){
            if(!address[0])strcpy(address,last);
            else if(!split()){strcpy(address,last);titel_meldung="Der Port ist eine Zahl von 1 bis 65535.";}
        }
    }else if(c=='p'){
        strcpy(t,port);
        if(input(23,6,t,5)&&!setport(t))titel_meldung="Der Port ist eine Zahl von 1 bis 65535.";
    }else if(c=='n'){
        strcpy(t,titel_name);
        if(input(23,8,t,NET_NAME)&&t[0]&&t[0]!=32&&t[0]!='*')strcpy(titel_name,t);
    }else if(c=='k')input(23,10,titel_passwort,12);
    else{
        strcpy(t,net_code);
        if(input(23,12,t,16)){
            if(t[0]&&strlen(t)<12)titel_meldung="Eine Einladung hat 12 bis 16 Zeichen.";
            else strcpy(net_code,t);
        }
    }
}
byte titel(const char *spiel,const char *kennung,byte plaetze){
    byte c;
    spiel_=spiel;kennung_=kennung;plaetze_=plaetze;
    if(titel_ab&&!seite)seite=1;
    trennen();titel_bild(0);normal();
    for(;;){
        if(titel_ab&&!seite)return TITEL_ENDE;
        anzeigen();
        while(!(c=cbm_k_getin()));
        if(!seite){
            if(c=='q'||c==3)return TITEL_ENDE;
            if(c=='1')return TITEL_ALLEIN;
            if(c=='2')seite=1;
        }else if(c==3||c==27||c=='z')--seite;
        else if(seite==1){
            if(c=='h'||c=='c'){host=c=='h';seite=2;}
        }else if(c==13){if(los(0))return host?TITEL_HOST:TITEL_CLIENT;}
        else if(c=='t'&&titel_test){if(los(1))return TITEL_TEST;}
        else if(c=='a'||c=='p'||c=='n'||c=='k'||c=='e')feld(c);
    }
}
/* Started from the 40 column screen, that one says where to look. The lines go away again
   at the end, what stood there before stays. */
void titel_an(void){
    byte c;
    wasfast=isfast();slow();
    if(!(PEEK(0xd7)&128))out("\ndas spiel laeuft. bitte auf den\n80-zeichen-bildschirm schauen.\n");
    mode=videomode(VIDEOMODE_80COL);
    cursor10=vdc(10,0,0);
    if(!net_config(ip))titel_meldung="Adresse fehlt in C128.TXT auf der KFF2-Karte. Bei Mehrspieler mit A eingeben.";
    if(ip[4]+256u*ip[5]==6433){ip[4]=ALLE&255;ip[5]=ALLE>>8;}
    strcpy(port,digits(ip[4]+256u*ip[5]));
    if(ip[0])for(c=0;c<4;++c){if(c)strcat(address,".");strcat(address,digits(ip[c]));}
}
void titel_aus(void){
    byte i;
    trennen();titel_bild(0);normal();
    videomode(mode);
    if(!(mode&128))for(i=0;i<2;++i){put(145);put(27);put('d');}
    if(wasfast)fast();
}
