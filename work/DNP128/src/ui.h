#define CYAN 159
#define WHITE 5
#define GREEN 30
#define YELLOW 158
#define LIGHT 155
#define ROWS 17
static word base;

static const char *names[]={"del","seq","prg","usr","rel","cbm","dir","???","dnp","img","---","crt"};
#ifndef LAB
static byte launched;
static void again(void);        /* the page the user came from */
#endif
static void spaces(byte n){while(n--)put(32);}
static void out(const char *s){while(*s)put(*s++);}
static void safe(byte c){
    c=fold(c);
    if(c<32||c>95||c==34)c=46;
    put(c);
}
static void field(const char *s,byte n){
    while(n&&*s){safe(*s++);--n;}
    spaces(n);
}
static void num(word n,byte width){
    char s[6];byte i=5;
    do{s[--i]=48+n%10;n/=10;}while(n);
    if(width>5-i)spaces(width-(5-i));
    while(i<5)put(s[i++]);
}
static void hex(byte n){
    const char *h="0123456789abcdef";
    put(h[n>>4]);put(h[n&15]);
}
static void msg(const char *s){
    at(1,22);put(YELLOW);field(s,76);put(WHITE);
}
static void line(byte row){
    word n=base+row;
    Entry *e;
    at(2,row+4);
    if(n>=total){spaces(44);return;}
    e=&item[n];
    if(e->type==DNP)put(GREEN);else if(e->type==DIRTYPE)put(CYAN);else put(WHITE);
    if(n==selected)put(18);
    put(n==selected?62:32);num(n+1,4);spaces(2);
    field(e->name,18);out(names[e->type]);spaces(3);num(e->blocks,5);
    spaces(2);put(146);
}
static void info(void){
    Entry *e;
    at(46,4);put(CYAN);out("auswahl");
    at(46,6);put(WHITE);
    if(!total){out("keine eintraege");return;}
    e=&item[selected];field(e->name,18);
    at(46,8);out("typ     ");out(names[e->type]);
    at(46,9);out("bloecke ");num(e->blocks,5);
    at(46,10);
    if(inside){out("spur    ");num(e->ts>>8,3);out("   sektor ");num((byte)e->ts,3);}
    at(46,13);put(CYAN);out("quelle");
    at(46,15);put(WHITE);
    if(kff)out("kff2 / sd");
    else{out("iec / laufwerk ");num(dev,1);}
    at(46,16);
    if(inside){out("dnp / ebene ");num(depth,1);}
    else out("verzeichnis");
    at(46,19);put(GREEN);out("nur lesen");
}
static void draw(void){
    byte i;
    put(147);put(CYAN);at(1,0);put(18);
    out("  dnp128   /   dateibrowser   ");field(title,17);
    out("   ");num(total,4);out(" eintraege  ");out(limited?"  limit  ":"         ");put(146);
    at(3,2);out(" nr   dateiname          typ    bloecke");
    base=(selected/ROWS)*ROWS;
    for(i=0;i<ROWS;i++)line(i);
    info();
    msg("cursor  auswahl     links/rechts  seite     return  oeffnen     del  zurueck");
    at(1,23);put(LIGHT);out("8/9 iec    k kff2    s starten    r aktualisieren    home anfang    q beenden");
    put(WHITE);
#ifdef LAB
    box[0]=81;box[1]=total;box[2]=total>>8;box[3]=inside;
    memcpy((byte*)0xbf20,title,17);
    if(total)memcpy((byte*)0xbf40,item[selected].name,17);
#endif
}
static void choose(word n){
    word old=selected;
    if(n>=total)return;
    selected=n;
    if(n<base||n>=base+ROWS){draw();return;}
    line(old-base);line(n-base);info();
#ifdef LAB
    memcpy((byte*)0xbf40,item[n].name,17);
#endif
}
static byte key(void){
    byte c;
    do{if(aborted())return 3;c=cbm_k_getin();}while(!c);
    if(c>=193&&c<=218)c-=128;
    return c;
}
static void inspect(void){
    word offset=0,i,j;
    byte k;
    Entry *e=&item[selected];
    msg("lese vorschau ...");
    if(inside){
        if(!preview(e->ts)){msg("dateikette nicht lesbar");return;}
    }else if(kff){
        if(!kopen(e->ts)){msg("datei nicht lesbar");return;}
        length=kbuf[2]||kbuf[3]||kbuf[1]>1?512:kbuf[0]+256u*kbuf[1];
        if(!length){msg("keine daten");return;}
        if(!kread(9,0,sample,256)||(length>256&&!kread(9,1,sample+256,256))){msg("datei nicht lesbar");return;}
    }else{
        int got;
        if(!e->name[0]||strpbrk(e->name,"*?,:/")||e->type!=2){msg("vorschau fuer prg oder dnp-eintrag");return;}
        if(cbm_open(6,dev,0,e->name)){closech(6);msg("datei nicht gefunden");return;}
        got=cbm_read(6,sample,512);closech(6);
        if(got<1){msg("keine daten");return;}length=got;
    }
    do{
        put(147);at(2,0);put(CYAN);out("vorschau    ");field(e->name,18);
        out("   ");num(length,1);out(" bytes gelesen");
        if(e->type==2&&length>=2){out("    ladeadresse $");hex(sample[1]);hex(sample[0]);}
        for(i=0;i<16&&offset+i*16<length;i++){
            word p=offset+i*16;
            at(2,i+3);put(CYAN);hex(p>>8);hex(p);spaces(2);put(WHITE);
            for(j=0;j<16&&p+j<length;j++){hex(sample[p+j]);put(32);}
            at(58,i+3);put(GREEN);
            for(j=0;j<16&&p+j<length;j++)safe(sample[p+j]);
        }
        msg("links/rechts  seite    return oder del  zurueck");
#ifdef LAB
        box[0]=82;box[1]=length;box[2]=length>>8;
#endif
        k=key();
        if(k==29&&length>256)offset=256;
        if(k==157)offset=0;
    }while(k==29||k==157);
    draw();
}
#ifndef LAB
extern const byte runcode[];
extern const word runsize;
#define RUNARG ((byte*)0x0ff0)
/* BASIC 7 programs are loaded by run.s after the browser has ended. Everything else
   goes through the firmware, which restarts the C128 in C64 mode. */
static void launch(byte opn,word arg,word size){
    if(PEEK(0x2d)!=1||PEEK(0x2e)!=0x1c){msg("erst graphic clr eingeben, das basic liegt nicht ab $1c01");return;}
    memcpy((byte*)0x0e00,runcode,runsize);
    RUNARG[0]=opn;RUNARG[1]=arg;RUNARG[2]=arg>>8;RUNARG[3]=size;RUNARG[4]=size>>8;
    launched=1;
}
static void start(void){
    Entry *e=&item[selected];
    if(!kff){msg("starten geht nur von der kff2-karte");return;}
    if(inside){
        if(e->type!=2||!getblock(e->ts)||sector[2]!=1||sector[3]!=0x1c)
            msg("aus dem dnp starten nur basic-7-programme ab $1c01");
        else launch(6,e->ts,0);
        return;
    }
    if(e->type!=2&&e->type!=IMAGE&&e->type!=CRT){msg("starten geht mit prg, d64, d71, d81 und crt");return;}
    if(!kopen(e->ts)){msg("starten braucht eine neuere kff2-firmware");return;}
    if(e->type==2){
        word size=kbuf[0]+256u*kbuf[1];
        byte big=kbuf[2]|kbuf[3];
        if(!kread(9,0,kbuf,2)){msg("datei nicht lesbar");return;}
        if(kbuf[0]==1&&kbuf[1]==0x1c){
            if(big||size<3||size>0xff00u-0x1c01u+2)msg("programm zu gross");
            else launch(9,0,size);
            return;
        }
    }
    msg("startet im c64-modus, die fernsteuerung endet.   j starten   sonst abbruch");
    if(key()==74)kread(11,0x4b46,kbuf,0);
    else {again();return;}
    msg("die firmware kann diese datei nicht starten");
}
#endif
static void busy(void){
    msg("lese verzeichnis ...");
#ifdef LAB
    box[0]=80;
#endif
}
static void refresh(byte ok){
    draw();if(!ok)msg("lesefehler   del zurueck oder r zum erneuten lesen");
}
static void browse(void){
    byte c;
    while(!aborted()){
        c=key();
        if(c==3||c==81)break;
        if(c==17&&total)choose(selected+1<total?selected+1:0);
        if(c==145&&total)choose(selected?selected-1:total-1);
        if(c==29&&total)choose(selected+ROWS<total?selected+ROWS:total-1);
        if(c==157&&total)choose(selected>ROWS?selected-ROWS:0);
        if(c==19)choose(0);
        if(c==82){busy();refresh(listing());}
#ifndef LAB
        if(c==83&&total){start();if(launched)break;}
#endif
        if(c==20||c==95){busy();refresh(back());}
        if(c==56||c==57||c==75){
            if(c==75&&(PEEK(0xde08)!=84||PEEK(0xde0b)!=75)){msg("kff2 braucht die sd-erweiterung 2.t2 im t80-modus");continue;}
            if(inside){msg("erst mit del aus dem dnp zurueckkehren");continue;}
            kff=c==75;if(!kff)dev=c-48;
            busy();refresh(listing());
        }
        if(c==13&&total){
            byte type=item[selected].type;
            if(type==DIRTYPE||type==DNP||(type==IMAGE&&!kff)){busy();refresh(enter(selected));}
            else inspect();
        }
    }
}
#ifdef LAUNCHER
#include "home.h"
#elif !defined(LAB)
static void again(void){draw();}
#endif
#ifndef LAB
#ifdef LAUNCHER
#define NAME_ "start128"
#else
#define NAME_ "dnp128"
#endif
/* Started from the 40 column screen, that one says where to look. The lines go away again
   at the end, what stood there before stays. */
static void hint(void){
    if(!(PEEK(0xd7)&128))out("\n" NAME_ " laeuft. bitte auf den\n80-zeichen-bildschirm schauen.\n");
}
static void unhint(byte mode){
    byte i;
    if(!(mode&128))for(i=0;i<2;++i){put(145);put(27);put('d');}
}
#endif
int main(void){
#ifndef LAB
    byte mode,fastmode=isfast();
    slow();hint();mode=videomode(VIDEOMODE_80COL);
#endif
#ifdef LAUNCHER
    put(14);home();
#else
    put(14);put(147);busy();refresh(listing());
#ifdef LIVE
    {word i;
    for(i=0;i<total;i++)if(item[i].type==DNP){
        busy();refresh(enter(i));break;
    }}
#endif
    browse();
#endif
#ifndef LAB
    if(launched){
        put(147);put(WHITE);videomode(mode);unhint(mode);
        memcpy((byte*)0x034a,"sys3584\n",8);POKE(0xd0,8);     /* stay in SLOW */
        return 0;
    }
#endif
    if(kff)kread(5,0,kbuf,0);
    if(inside&&!kff){while(depth)--depth;back();}
    put(147);put(WHITE);
#ifndef LAB
    videomode(mode);unhint(mode);if(fastmode)fast();
#endif
    return 0;
}
