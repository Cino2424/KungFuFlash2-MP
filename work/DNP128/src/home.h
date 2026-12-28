/* START128: start page in front of the browser. It shows what can be started in the
   folder C128 of the KFF2 card. */
#define HOMEDIR "c128"
static byte athome,more,state;          /* state: 0 ok, else why the list is empty */
static const char *why[]={"","kff2 nicht im t80-modus. im kff2-menue f6 druecken, reu aus",
    "startseite braucht kff2-firmware 2.t6","ordner c128 fehlt auf der kff2-karte",
    "keine programme im ordner c128","kff2-karte nicht lesbar"};
static byte same(const char *a,const char *b){
    while(*a&&fold(*a)==fold(*b)){++a;++b;}
    return !*a&&!*b;
}
static byte homelist(void){
    word i,n=0;
    byte r;
    selected=0;total=0;inside=0;depth=0;more=0;kff=1;
    if(PEEK(0xde08)!=84||PEEK(0xde0b)!=75)return 1;
    /* older firmware ignores command 10, klist() finds out */
    kread(10,0,kbuf,0);
    if(!klist()){total=0;return 5;}
    if(!kfull){r=total?2:3;total=0;return r;}
    for(i=0;i<total;i++)if(item[i].type==DIRTYPE&&same(HOMEDIR,item[i].name))break;
    if(i==total){total=0;return 3;}
    n=item[i].ts;kept=0;
    if(!kread(1,1,kbuf,0)||!kread(3,n,kbuf,0)||!klist()){total=0;return 5;}
    for(i=n=0;i<total;i++)if(startable(item[i].type)){
        if(n==HOMEROWS){more=1;break;}
        item[n++]=item[i];              /* longname[n] was kept in the same order */
    }
    total=n;
    return n?0:4;
}
static void homeline(byte n){
    char *p=longname[n];
    byte len=strlen(p);
    at(3,n+4);
    if(n==selected)put(18);
    put(item[n].type==2?WHITE:CYAN);
    put(n==selected?62:32);
    if(n<9)put(49+n);else put(32);
    spaces(2);
    if(len>4&&p[len-4]==46)len-=4;              /* the type has its own column */
    p+=len;len=LONGNAME-len;
    {char old=*p;*p=0;field(longname[n],LONGNAME);*p=old;}
    spaces(2);out(names[item[n].type]);spaces(2);put(146);
}
static void homedraw(void){
    byte i;
    put(147);put(CYAN);at(1,0);put(18);
    field("  c128   /   start",76);put(146);
    at(3,2);out("    programm                                typ");
    for(i=0;i<total;i++)homeline(i);
    at(58,4);put(CYAN);out("werkzeuge");put(WHITE);
    at(58,6);out("d  kff2-karte");
    at(58,7);out("l  laufwerke 8 und 9");
    at(58,10);out("r  neu einlesen");
    at(58,11);out("q  basic");
    if(more){at(58,14);put(LIGHT);out("weitere mit d");}
    at(1,23);put(LIGHT);out("cursor auswahl     return starten     1-9 direkt starten");
    msg(why[state]);
}
static void again(void){if(athome)homedraw();else draw();}
static void home(void){
    byte c;
    for(;;){
        put(147);busy();
        state=homelist();
        athome=1;homedraw();
        for(;;){
            c=key();
            if(c==3||c==81)return;
            if(c==82)break;
            if(c==68||c==76){
                if(c==68&&state==1){msg(why[1]);continue;}
                kff=c==68;
                if(kff)kread(10,0,kbuf,0);
                athome=0;put(147);busy();refresh(listing());browse();
                if(launched)return;
                if(inside&&!kff){while(depth)--depth;back();}
                break;
            }
            if(total&&(c==17||c==145)){
                byte old=selected;
                selected=c==17?(old+1<total?old+1:0):(old?old-1:total-1);
                homeline(old);homeline(selected);
            }
            if(c>=49&&c<=57&&c-49<total){
                byte old=selected;
                selected=c-49;homeline(old);homeline(selected);c=13;
            }
            if(c==13&&total){start();if(launched)return;}
        }
    }
}
