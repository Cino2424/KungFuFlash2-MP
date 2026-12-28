/* TERM128: BBS terminal for the C128 in 80 columns, with the KFF2 and the ESP32.
   Needs no new firmware. See README.md */
#include <c128.h>
#include <cbm.h>
#include <conio.h>
#include <string.h>
#include <peekpoke.h>
typedef unsigned char byte;
typedef unsigned int word;
#define put cbm_k_bsout
enum{INFO=2,OPEN=5,WRITE,READ,CLOSE};
extern byte link_data[256],link_patience;
extern word link_n,link_size;
void link_take(void);void link_give(void);void link_restart(void);void link_hang(void);
byte __fastcall__ link_call(byte op);
extern word vat;extern byte vattr;
void __fastcall__ vdc_run(const byte *p,byte n);
void __fastcall__ vdc_set(byte r,byte v);
byte __fastcall__ vdc_get(byte r);
void __fastcall__ vdc_fill(word at,word n,byte v);
void __fastcall__ vdc_copy(word to,word from,word n);
void __fastcall__ vdc_read(word at,byte *to,word n);
void __fastcall__ vdc_write(word at,const byte *from,word n);
void __fastcall__ vdc_font(const byte *f);
byte __fastcall__ run_end(const byte *p,byte n);

void quick(void);void calm(void);
#include "ansi.h"
#include "telnet.h"
#include "dns.h"

#define MAXE 18
#define FIRST 4
enum{ANSI,PET80,PET40};
typedef struct{byte name[25];byte host[41];word port;byte mode;}Entry;
static Entry book[MAXE],edit;
static byte used,sel,changed,drive;
static const char *modes[]={"ANSI 80   ","PETSCII 80","PETSCII 40"};
static byte rx[256],font[2048];
static byte shot[4000],shotmode;            /* last screen of the last call */
static byte failed;                         /* error of the last link_call */
static word total,seconds;
static char *result;

static void out(const char *s){while(*s)put(*s++);}
static void at(byte x,byte y){gotoxy(x,y);}
static void spaces(byte n){while(n--)put(32);}
static void field(const byte *s,byte n){
    byte c;
    while(n&&(c=*s++)!=0){put((c&127)<32?46:c);--n;}
    spaces(n);
}
static void number(word n,byte width){
    byte s[6],i=5;s[5]=0;
    do{s[--i]=48+n%10;n/=10;}while(n);
    if(width>5-i)spaces(width-5+i);
    out((char*)s+i);
}
static void colour_(byte c){put(c);}
static void msg(const char *s){at(1,22);colour_(158);field((const byte*)s,78);colour_(5);}
static word now(void){                      /* jiffies */
    byte h,l;
    do{h=PEEK(0xa1);l=PEEK(0xa2);}while(h!=PEEK(0xa1));
    return h*256u+l;
}

/* ---------------------------------------------------------------- connection */
void raw(const byte *p,byte n){             /* n up to 255 */
    if(!n||failed)return;
    memcpy(link_data,p,n);link_n=n;
    failed=link_call(WRITE);
}
void answer(const char *s){raw((const byte*)s,strlen(s));}
static void bell(void){put(7);}
/* Finds the ESP, whatever state REMOTE128 or line noise have left behind. */
static byte reach(void){
    byte i,e;word t;
    for(i=0;i<4;i++){
        link_patience=1;link_n=0;e=link_call(INFO);link_patience=4;
        if(!e&&link_size==4&&link_data[0]==1){
            if(link_data[3])return 1;
            result="Der ESP32 hat kein WLAN.";return 0;
        }
        for(t=now();now()-t<110;);          /* the ESP forgets half a frame and a high baud rate */
        link_hang();link_restart();
    }
    result="Der ESP32 antwortet nicht.";return 0;
}
static byte dial(const byte *ip,word port){
    memcpy(link_data,ip,4);link_data[4]=port&255;link_data[5]=port>>8;link_n=6;
    return link_call(OPEN);
}
static byte resolve(const byte *host,byte *ip){
    static const byte servers[2][4]={{1,1,1,1},{8,8,8,8}};
    byte i,r,n;word have,t;
    if(dotted(host,ip))return 1;
    for(i=0;i<2;i++){
        if(dial(servers[i],53))continue;
        n=dnsask(host,link_data);
        if(!n){result="Dieser Name ist ungueltig.";return 0;}
        link_n=n;if(link_call(WRITE))continue;
        have=0;t=now();
        while(now()-t<300){
            link_n=0;if(link_call(READ))break;
            if(have+link_size>sizeof font)break;
            memcpy(font+have,link_data,link_size);have+=link_size;      /* font is free now */
            if(have>2&&have-2>=font[0]*256u+font[1]){
                r=dnsread(font+2,have-2,ip);
                if(!r)return 1;
                if(r==1){result="Diese Adresse gibt es nicht.";return 0;}
                break;
            }
        }
    }
    result="Die Namensaufloesung antwortet nicht.";return 0;
}

/* ---------------------------------------------------------------- screens */
static byte cursor10;
extern const byte own[],accents[];
static byte code(byte c){                   /* ASCII to screen code, lower case set */
    if(c>=97&&c<=122)return c-96;return c;
}
static void makefont(void){
    const byte *p;byte c,i;byte *d;
    static const byte marks[6][2]={{102,0},{12,24},{48,24},{24,102},{24,36},{118,220}};
    memset(font,0,sizeof font);
    for(c=32;c<127;c++)vdc_read(0x3000+code(c)*16,font+c*8,8);
    for(p=own;*p;p+=9)memcpy(font+*p*8,p+1,8);
    for(p=accents;*p;p+=3){
        d=font+*p*8;
        memcpy(d,font+p[1]*8,8);
        if(p[1]<97){                        /* capitals lose a line */
            for(i=2;i;--i)d[i]=d[i-1];
            d[0]=marks[p[2]][0];
        }else{d[0]=marks[p[2]][0];if(marks[p[2]][1])d[1]=marks[p[2]][1];}
    }
}
static void normal(void){                   /* the kernal's own screen again */
    asm("jsr $ff62");
    POKE(0xe5,0);POKE(0xe4,24);POKE(0xe6,0);POKE(0xe7,79);
    vdc_set(10,cursor10);
    put(27);put('n');                       /* no reverse screen */
    put(14);put(146);put(5);put(147);
}
static void petscii(const byte *p,word n){
    byte c;
    while(n--){
        c=*p++;
        if((c&127)<32)switch(c){
        case 7:case 5:case 13:case 14:case 17:case 18:case 19:case 20:case 28:case 29:
        case 30:case 31:case 129:case 141:case 142:break;
        case 8:c=11;break;                  /* the C64 locks and unlocks SHIFT with C= */
        case 9:c=12;break;
        default:if(c<144)continue;
        }
        put(c);
        POKE(0xf4,0);POKE(0xf5,0);          /* no quote and insert mode as in BASIC */
    }
}
static byte keyraw;
/* A key as the BBS wants it, into p. Returns the length. */
static byte key(byte c,byte mode,byte *p){
    static const byte fkey[8]={80,82,0,0,81,83,0,0};
    byte n=0;
    if(mode!=ANSI){p[0]=c;return 1;}
    if(keyraw&4&&c<32){p[0]=c;return 1;}    /* CTRL */
    switch(c){
    case 13:p[0]=13;if(tn&&!(ours&1)){p[1]=0;return 2;}return 1;
    case 20:p[0]=8;return 1;
    case 148:p[0]=127;return 1;
    case 145:n=65;break;
    case 17:n=66;break;
    case 29:n=67;break;
    case 157:n=68;break;
    case 19:n=72;break;
    case 147:n=75;break;
    case 141:p[0]=10;return 1;
    case 95:p[0]=95;return 1;
    case 179:p[0]=123;return 1;
    case 221:p[0]=124;return 1;
    case 171:p[0]=125;return 1;
    case 177:case 222:case 255:p[0]=126;return 1;
    }
    if(n){p[0]=27;p[1]=91;p[2]=n;return 3;}
    if(c>=133&&c<=140){
        n=fkey[c-133];                      /* F1 F3 F5 F7 F2 F4 F6 F8 */
        p[0]=27;
        if(n){p[1]=79;p[2]=n;if(c==134)p[2]=82;return 3;}
        p[1]=91;
        if(c==135||c==139){p[2]=49;p[3]=c==135?53:55;}      /* F5 15~, F6 17~ */
        else{p[2]=49;p[3]=c==136?56:57;}                    /* F7 18~, F8 19~ */
        p[4]=126;return 5;
    }
    if(c<128){if(c>=65&&c<=90)c+=32;p[0]=c;}
    else if(c>=193&&c<=218)p[0]=c-128;
    else return 0;
    return 1;
}
static void keep(void){vdc_read(0,shot,2000);vdc_read(2048,shot+2000,2000);}
static void showfont(byte mode){
    if(mode==ANSI){makefont();vdc_font(font);}
}
static void place(void){
    word a=row[ay]+(ax>79?79:ax);
    vdc_set(14,a>>8);vdc_set(15,a&255);
    vdc_set(10,shown?(cursor10&31)|96:32);
}
static const char *lost(void){
    if(failed==5)return "Die Gegenstelle hat aufgelegt.";
    if(failed==4)return "Die Verbindung ist abgebrochen.";
    if(failed==3)return "Der ESP32 hat das WLAN verloren.";
    return "Der ESP32 antwortet nicht mehr.";
}
/* limit = 0: until somebody hangs up or ten minutes pass without a sign from either side */
static void session(const Entry *e,byte limit){
    static byte keys[64];
    byte ip[4],c,n,k,stop=0;
    word t,begin,last,stopped=0;
    byte minutes=0;
    total=seconds=0;failed=0;result=0;
    put(147);out("Verbinde mit ");field(e->host,40);put(13);
    if(PEEK(0xde08)!=84&&PEEK(0xd7)){
#ifndef VICE
        result="KFF2 nicht im T80-Modus: im KFF2-Menue F6, REU aus.";return;
#endif
    }
    link_take();
    if(!reach()||!resolve(e->host,ip))goto end;
    if(dial(ip,e->port)){result="Keine Antwort von dieser Adresse.";goto end;}
    tnreset(e->mode);
    if(e->mode==ANSI){
        quick();showfont(ANSI);vdc_set(24,vdc_get(24)&0x7f);reset();
    }else{
        put(147);
        if(e->mode==PET40){POKE(0xe6,20);POKE(0xe7,59);}
        put(142);put(147);
    }
    begin=last=t=now();
    for(;;){
        n=0;
        while(n<58&&(c=cbm_k_getin())!=0){
            keyraw=PEEK(0xd3);last=now();minutes=0;
            if(c==3){                       /* RUN/STOP twice hangs up */
                if(stop&&last-stopped<90){result="Aufgelegt.";goto done;}
                stop=1;stopped=last;
            }else stop=0;
            k=key(c,e->mode,keys+n);
            if(tn&&k==1&&keys[n]==255)keys[n+k++]=255;
            n+=k;
        }
        calm();
        raw(keys,n);
        if(!failed){link_n=0;failed=link_call(READ);}
        if(failed){result=(char*)lost();goto done;}
        if(link_size){
            last=now();minutes=0;
            total+=link_size;if(total<link_size)total=65535u;
            n=link_size&255;                /* 0 means 256 */
            memcpy(rx,link_data,link_size);
            t=telnet(rx,n?n:256);
            if(e->mode==ANSI){quick();ansi(rx,t);place();}
            else petscii(rx,t);
        }
        t=now();
        if(t-begin>=60){begin+=60;++seconds;}
        if(limit&&seconds>=limit){result="Test beendet.";goto done;}
        if(t-last>=3600){last=t;if(++minutes>9){result="Zehn Minuten Ruhe, aufgelegt.";goto done;}}
    }
done:
    quick();keep();shotmode=e->mode;
end:
    calm();
    link_n=0;link_call(CLOSE);
    link_give();
}
static void view(void){
    if(shotmode>PET40){msg("Es gab noch keinen Anruf.");return;}
    if(shotmode==ANSI)showfont(ANSI);
    vdc_write(0,shot,2000);vdc_write(2048,shot+2000,2000);
    while(!cbm_k_getin());
}

/* ---------------------------------------------------------------- phone book */
#define FILE_ "telefonbuch"
static void add(const char *name,const char *host,word port,byte mode){
    Entry *e;
    if(used>=MAXE)return;
    e=&book[used++];
    memset(e,0,sizeof *e);
    strncpy((char*)e->name,name,24);strncpy((char*)e->host,host,40);e->port=port;e->mode=mode;
}
static void defaults(void){
    used=0;
    add("Vertrauen (Synchronet)","vert.synchro.net",23,ANSI);
    add("Level 29","bbs.fozztexx.com",23,ANSI);
    add("20 For Beers","20forbeers.com",1337,ANSI);
    add("Xibalba","xibalba.l33t.codes",44510u,ANSI);
    add("Blackflag","blackflag.acid.org",23,ANSI);
    add("RetroCampus","bbs.retrocampus.com",6510,PET40);
    add("Particles","particlesbbs.dyndns.org",6400,PET40);
    add("Cottonwood","cottonwoodbbs.dyndns.org",6502,PET40);
    add("The Oasis","oasisbbs.hopto.org",6400,PET40);
}
static byte dosok(void){                    /* error channel 15, open as file 15 */
    byte s[3];int n=cbm_read(15,s,2);
    while(n>0&&cbm_read(15,font,64)==64);
    return n==2&&s[0]==48&&s[1]==48;
}
/* mode,host,port,name per line */
static byte load(byte dev){
    static byte line[80];
    byte n=0,c,i,good=0;byte *p,*f[3];int k;word v;
    if(cbm_open(15,dev,15,""))return 0;
    if(!cbm_open(2,dev,2,FILE_ ",s,r")&&dosok()){
        good=1;used=0;
        while((k=cbm_read(2,&c,1))==1||n){
            if(k==1&&c!=13){if(n<79)line[n++]=c;continue;}
            line[n]=0;n=0;
            p=line+2;
            for(i=0;i<2;i++){f[i]=p;while(*p&&*p!=44)++p;if(*p)*p++=0;}
            for(v=0;*f[1]>=48&&*f[1]<=57;++f[1])v=v*10+*f[1]-48;
            if(v&&*f[0]&&line[1]==44&&line[0]>=48&&line[0]<51)add((char*)p,(char*)f[0],v,line[0]-48);
            if(k!=1)break;
        }
    }
    cbm_close(2);cbm_close(15);
    return good;
}
static byte writes(const byte *s){byte n=strlen((const char*)s);return cbm_write(2,s,n)==n;}
static byte save(byte dev){
    byte i,ok=0;byte s[7],j;word v;
    if(cbm_open(15,dev,15,"s0:" FILE_))return 0;
    dosok();
    if(!cbm_open(2,dev,2,FILE_ ",s,w")&&dosok()){
        ok=1;
        for(i=0;i<used&&ok;i++){
            s[0]=48+book[i].mode;s[1]=44;s[2]=0;ok=writes(s)&&writes(book[i].host);
            s[6]=0;j=6;v=book[i].port;
            s[--j]=44;                      /* port, then a comma */
            ok=ok&&writes((byte*)",");
            do{s[--j]=48+v%10;v/=10;}while(v);
            ok=ok&&writes(s+j)&&writes(book[i].name)&&writes((byte*)"\n");
        }
    }
    cbm_close(2);if(ok)ok=dosok();cbm_close(15);
    return ok;
}
static void line(byte i){
    Entry *e=&book[i];
    at(1,FIRST+i);
    if(i>=used){spaces(78);return;}
    colour_(i==sel?5:155);
    if(i==sel)put(18);
    put(32);field(e->name,25);field(e->host,33);number(e->port,5);spaces(2);out(modes[e->mode]);spaces(2);
    put(146);
}
static void page(void){
    byte i;
    normal();
    colour_(159);out(" TERM128   Telefonbuch");
    at(1,2);colour_(154);out(" Name                     Adresse                           Port  Anzeige");
    for(i=0;i<used;i++)line(i);
    at(1,23);colour_(155);out("RETURN anrufen  W andere Adresse  N neu  E aendern  D loeschen  S speichern");
    at(1,24);out("V letzter Bildschirm  T Test 20 s  Q Ende    Im Anruf: 2x RUN/STOP legt auf");
}
/* 1 = RETURN, 0 = given up */
static byte input(byte x,byte y,byte *s,byte max,byte digit){
    byte n=strlen((char*)s),c;
    for(;;){
        at(x,y);field(s,n);put(18);put(32);put(146);spaces(max-n);
        while(!(c=cbm_k_getin()));
        if(c==13)return 1;
        if(c==3||c==27)return 0;
        if(c==20&&n)s[--n]=0;
        else if(n<max&&c>=32&&c<=218&&(c<128||c>192)&&c!=34&&!(digit&&(c<48||c>57))){s[n++]=c;s[n]=0;}
    }
}
static byte form(const char *title,byte brief){
    byte port[6],i;word v;
    normal();colour_(159);out(title);colour_(155);
    at(2,3);out("Name");at(2,5);out("Adresse");at(2,7);out("Port");at(2,9);out("Anzeige");
    at(2,12);out("RETURN weiter, ESC bricht ab");
    colour_(5);
    at(12,3);field(edit.name,24);at(12,5);field(edit.host,40);at(12,7);number(edit.port,0);
    if(!brief&&(!input(12,3,edit.name,24,0)||!edit.name[0]))return 0;
    for(i=0;edit.name[i];i++)if(edit.name[i]==44)edit.name[i]=32;
again:
    if(!input(12,5,edit.host,40,0)||!edit.host[0])return 0;
    for(i=0;edit.host[i];i++)if(edit.host[i]<=44)goto again;
    for(;;){
        i=5;port[5]=0;v=edit.port;do{port[--i]=48+v%10;v/=10;}while(v);
        memmove(port,port+i,6-i);
        if(!input(12,7,port,5,1))return 0;
        for(v=i=0;port[i];i++){if(v>6553||(v==6553&&port[i]>53)){v=0;break;}v=v*10+port[i]-48;}
        if(v){edit.port=v;break;}
    }
    at(2,12);out("A = ANSI 80   P = PETSCII 80   4 = PETSCII 40 (C64-BBS)");
    for(;;){
        i=cbm_k_getin();
        if(i==3||i==27)return 0;
        if(i==13)return 1;
        if(i=='a'){edit.mode=ANSI;return 1;}
        if(i=='p'){edit.mode=PET80;return 1;}
        if(i=='4'){edit.mode=PET40;return 1;}
    }
}
static byte ask(const char *s){
    byte c;
    msg(s);while(!(c=cbm_k_getin()));return c;
}
static void call(const Entry *e,byte limit){
    session(e,limit);
    page();
    msg(result);
    at(45,22);colour_(158);number(total,5);out(" Bytes, ");number(seconds,1);out(" s");
}
/* Started from the 40 column screen, that one says where to look. The lines go away again
   at the end, what stood there before stays. */
static void hint(void){
    if(!(PEEK(0xd7)&128))out("\nterm128 laeuft. bitte auf den\n80-zeichen-bildschirm schauen.\n");
}
static void unhint(byte mode){
    byte i;
    if(!(mode&128))for(i=0;i<2;++i){put(145);put(27);put('d');}
}
int main(void){
    byte mode,wasfast,c;
    wasfast=isfast();slow();
    hint();mode=videomode(VIDEOMODE_80COL);
    cursor10=vdc_get(10);shotmode=9;
    drive=PEEK(0xba);
    if(drive<8||drive>30||!load(drive)){
        c=drive;
        drive=9;
        if(c==9||!load(9)){drive=8;if(c==8||!load(8)){drive=9;defaults();}}
    }
    page();
    msg(used?"":"Das Telefonbuch ist leer. N legt einen Eintrag an.");
    for(;;){
        while(!(c=cbm_k_getin()));
        if(c==3||c=='q'){
            if(!changed||ask("Aenderungen sind nicht gespeichert. Trotzdem beenden? J/N")=='j')break;
            msg("");
        }else if((c==17||c==145)&&used){
            byte old=sel;
            if(c==17)sel=sel+1<used?sel+1:0;else sel=sel?sel-1:used-1;
            line(old);line(sel);
        }else if((c==13||c=='t')&&used)call(&book[sel],c==13?0:20);
        else if(c=='w'){
            if(!edit.port){memset(&edit,0,sizeof edit);edit.port=23;}
            if(form(" Andere Adresse anrufen",1))call(&edit,0);else page();
        }else if(c=='n'&&used<MAXE){
            memset(&edit,0,sizeof edit);edit.port=23;
            if(form(" Neuer Eintrag",0)){book[used]=edit;sel=used++;changed=1;}
            page();
        }else if(c=='e'&&used){
            edit=book[sel];
            if(form(" Eintrag aendern",0)){book[sel]=edit;changed=1;}
            page();
        }else if(c=='d'&&used){
            if(ask("Diesen Eintrag loeschen? J/N")=='j'){
                --used;memmove(&book[sel],&book[sel+1],(used-sel)*sizeof(Entry));
                if(sel&&sel>=used)--sel;
                changed=1;
            }
            page();
        }else if(c=='s'){
            c=ask("Speichern auf Laufwerk 8 oder 9? Andere Taste bricht ab.");
            if(c==56||c==57){
                msg("Speichere...");
                if(save(c-48)){changed=0;msg("Telefonbuch gespeichert.");}
                else msg("Speichern ging nicht, Laufwerk und Karte pruefen.");
            }else msg("");
        }else if(c=='v'){view();page();}
    }
    normal();
    videomode(mode);unhint(mode);
    if(wasfast)fast();
    return 0;
}
