/* ANSI-BBS screen for the VDC: CP437, 80 by 25, wraps at once like ANSI.SYS and SyncTERM.
   The VDC has one background colour for the whole screen, see paint(). Host-testable. */
static byte ax,ay,sx,sy,top,bottom;            /* cursor, saved cursor, scroll region */
static byte fg,bg,bold,blink,under,rev,wrap,shown;
static byte state,mark,npar;
static word par[16];
static byte linebuf[80];
static const word row[]={0,80,160,240,320,400,480,560,640,720,800,880,960,1040,1120,1200,
    1280,1360,1440,1520,1600,1680,1760,1840,1920};
static const byte colour[]={0,8,4,12,2,10,6,14};       /* ANSI red, green, blue to RGBI */
extern void answer(const char *s);                     /* back to the BBS, ASCII bytes */

static byte tint(byte c,byte light){
    c=colour[c];
    if(!light)return c;
    return c|1;
}
/* Attribute without a background, and the one that shows the background instead. */
static byte ink,paper;
static void paint(void){
    byte f=fg,b=bg,l=bold;
    if(rev){f=bg;b=fg;l=0;}
    ink=tint(f,l)|(blink?16:0)|(under?32:0);
    paper=0;
    if(b){
        /* Black letters on dark blue, red or magenta cannot be read, so these get lighter. */
        paper=tint(b,b==1||b==4||b==5||(rev&&bold))|64|(blink?16:0)|(under?32:0);
    }
}
static void blank(word at,word n){
    vdc_fill(at,n,32);vdc_fill(at+2048,n,paper?paper:(ink&15));
}
static void home(void){ax=ay=0;}
static void cls(void){blank(0,2000);home();}
static void plain(void){fg=7;bg=bold=blink=under=rev=0;paint();}
static void reset(void){
    plain();top=0;bottom=24;wrap=shown=1;state=0;sx=sy=0;cls();
}
static void up(byte from,byte to,byte n){              /* lines from..to move up by n */
    word k;
    if(n>to-from)n=to-from+1;
    k=row[to]-row[from]+80-n*80;
    vdc_copy(row[from],row[from]+n*80,k);
    vdc_copy(row[from]+2048,row[from]+n*80+2048,k);
    blank(row[from]+k,n*80);
}
static void down(byte from,byte to,byte n){
    byte y=to;
    if(n>to-from)n=to-from+1;
    while(y>=from+n){
        vdc_copy(row[y],row[y-n],80);vdc_copy(row[y]+2048,row[y-n]+2048,80);--y;
    }
    blank(row[from],n*80);
}
static void linefeed(void){
    if(ay==bottom)up(top,bottom,1);
    else if(ay<24)++ay;
}
static byte solid(byte c){return (c>=176&&c<=178)||(c>=219&&c<=223);}
/* n printable bytes */
static void text(const byte *p,byte n){
    byte k,i,s;
    while(n){
        if(ax>79){
            if(wrap){ax=0;linefeed();}else ax=79;
        }
        k=80-ax;if(k>n)k=n;
        vattr=ink;
        if(paper){                                     /* blocks keep their own colour */
            s=solid(*p);
            for(i=1;i<k&&solid(p[i])==s;++i);
            k=i;if(!s)vattr=paper;
        }
        vat=row[ay]+ax;
        vdc_run(p,k);
        ax+=k;p+=k;n-=k;
    }
    if(ax>79&&wrap){ax=0;linefeed();}
}
static byte count(void){                               /* first parameter, at least 1 */
    if(!par[0])return 1;
    return par[0]>80?80:(byte)par[0];
}
static void sgr(void){
    byte i,c;
    for(i=0;i<npar;i++){
        if(par[i]>255)continue;
        c=(byte)par[i];
        if(!c){fg=7;bg=bold=blink=under=rev=0;}
        else if(c==1)bold=1;
        else if(c==2||c==22)bold=0;
        else if(c==4)under=1;
        else if(c==5||c==6)blink=1;
        else if(c==7)rev=1;
        else if(c==24)under=0;
        else if(c==25)blink=0;
        else if(c==27)rev=0;
        else if(c>=30&&c<=37)fg=c-30;
        else if(c==38||c==48){                         /* 256 colours and RGB: skipped */
            if(par[i+1]==5)i+=2;else if(par[i+1]==2)i+=4;
        }
        else if(c==39)fg=7;
        else if(c>=40&&c<=47)bg=c-40;
        else if(c==49)bg=0;
        else if(c>=90&&c<=97){fg=c-90;bold=1;}
        else if(c>=100&&c<=107)bg=c-100;
    }
    paint();
}
static byte *digits(byte *p,byte n){
    if(n>9)*p++=48+n/10;
    *p++=48+n%10;return p;
}
static void report(void){
    static byte s[10];
    byte *p=s;
    *p++=27;*p++=91;
    p=digits(p,ay+1);*p++=59;p=digits(p,(ax>79?79:ax)+1);*p++=82;*p=0;
    answer((char*)s);
}
static const byte devattr[]={27,91,63,49,59,48,99,0};   /* ESC [?1;0c */
static const byte fine[]={27,91,48,110,0};             /* ESC [0n */
static void insert(byte n){
    word a=row[ay]+ax;byte rest=80-ax;
    if(n>rest)n=rest;
    if(rest-n){
        vdc_read(a,linebuf,rest-n);vdc_write(a+n,linebuf,rest-n);
        vdc_read(a+2048,linebuf,rest-n);vdc_write(a+n+2048,linebuf,rest-n);
    }
    blank(a,n);
}
static void remove_(byte n){
    word a=row[ay]+ax;byte rest=80-ax;
    if(n>rest)n=rest;
    vdc_copy(a,a+n,rest-n);vdc_copy(a+2048,a+n+2048,rest-n);
    blank(a+rest-n,n);
}
static void csi(byte c){
    byte n=count(),i;
    word a;
    if(ax>79)ax=79;
    a=row[ay]+ax;
    if(mark){
        if(mark==63&&(c==104||c==108))                 /* ESC [? h and l */
            for(i=0;i<npar;i++){
                if(par[i]==7)wrap=c==104;
                if(par[i]==25)shown=c==104;
            }
        return;
    }
    switch(c){
    case 64:insert(n);break;                           /* @ */
    case 65:ay=ay>n?ay-n:0;break;                      /* A */
    case 66:case 101:ay=ay+n>24?24:ay+n;break;         /* B e */
    case 67:case 97:ax=ax+n>79?79:ax+n;break;          /* C a */
    case 68:ax=ax>n?ax-n:0;break;                      /* D */
    case 69:ax=0;ay=ay+n>24?24:ay+n;break;             /* E */
    case 70:ax=0;ay=ay>n?ay-n:0;break;                 /* F */
    case 71:case 96:ax=n-1;break;                      /* G */
    case 100:ay=n>25?24:n-1;break;                     /* d */
    case 72:case 102:                                  /* H f */
        ay=n>25?24:n-1;
        ax=!par[1]?0:par[1]>80?79:par[1]-1;break;
    case 74:                                           /* J */
        if(par[0]==0)blank(a,2000-a);
        else if(par[0]==1)blank(0,a+1);
        else if(par[0]==2)cls();
        break;
    case 75:                                           /* K */
        if(par[0]==0)blank(a,80-ax);
        else if(par[0]==1)blank(row[ay],ax+1);
        else blank(row[ay],80);
        break;
    case 76:if(ay>=top&&ay<=bottom)down(ay,bottom,n);break; /* L */
    case 77:if(ay>=top&&ay<=bottom)up(ay,bottom,n);break;   /* M */
    case 80:remove_(n);break;                          /* P */
    case 83:up(top,bottom,n);break;                    /* S */
    case 84:down(top,bottom,n);break;                  /* T */
    case 88:blank(a,n>80-ax?80-ax:n);break;            /* X */
    case 99:if(!par[0])answer((char*)devattr);break;    /* c */
    case 109:sgr();break;                              /* m */
    case 110:                                          /* n */
        if(par[0]==6)report();else if(par[0]==5)answer((char*)fine);
        break;
    case 114:                                          /* r */
        i=24;if(par[1]&&par[1]<25)i=par[1]-1;
        if(n-1<i){top=n-1;bottom=i;home();}
        break;
    case 115:sx=ax;sy=ay;break;                        /* s */
    case 117:ax=sx;ay=sy;break;                        /* u */
    }
}
static void bell(void);
static void control(byte c){
    switch(c){
    case 0:return;
    case 7:bell();return;
    case 8:if(ax)--ax;return;
    case 9:ax=(ax|7)+1;if(ax>79)ax=79;return;
    case 10:linefeed();return;
    case 12:cls();return;
    case 13:ax=0;return;
    case 27:state=1;return;
    }
    text(&c,1);
}
static void ansi(const byte *p,word n){
    byte c,k;
    while(n){
        c=*p;
        if(!state){
            if(c>=32){
                k=run_end(p,n>255?255:(byte)n);
                text(p,k);p+=k;n-=k;continue;
            }
            control(c);
        }else if(state==1){
            state=0;
            switch(c){
            case 91:state=2;npar=1;mark=0;par[0]=par[1]=0;break;
            case 68:linefeed();break;
            case 69:ax=0;linefeed();break;
            case 77:if(ay==top)down(top,bottom,1);else if(ay)--ay;break;
            case 55:sx=ax;sy=ay;break;
            case 56:ax=sx;ay=sy;break;
            case 99:reset();break;
            case 40:case 41:case 35:state=3;break;     /* one more byte, ignored */
            case 93:case 80:case 95:case 94:state=4;break; /* strings up to BEL or ESC \ */
            }
        }else if(state==2){
            if(c>=48&&c<=57){
                if(par[npar-1]<1000)par[npar-1]=par[npar-1]*10+c-48;
            }else if(c==59){
                if(npar<16)par[npar++]=0;
                if(npar<16)par[npar]=0;
            }else if(c>=60&&c<=63)mark=c;
            else if(c>=64&&c<=126){state=0;csi(c);}
            else if(c>=32&&c<=47)mark=c;
            else if(c==27)state=1;
            else if(c==24||c==26)state=0;
            else control(c);
        }else if(state==3)state=0;
        else if(state==4){if(c==7)state=0;else if(c==27)state=5;}
        else state=0;
        ++p;--n;
    }
}
