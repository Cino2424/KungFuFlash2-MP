/* Telnet, found by itself: IAC followed by an option within the first bytes turns it on.
   Raw BBSes, as most PETSCII boards are, never see any of it. Host-testable. */
static byte tn,tstate,tverb,tsub,tkind;
static word tseen;
static byte theirs,ours;                /* bits: 0 binary, 1 echo, 2 go-ahead off, 3 type, 4 size */
static byte tname;                      /* 0 ANSI, 1 PETSCII */
extern void raw(const byte *p,byte n);
static void tnreset(byte name){tn=tstate=tkind=tsub=0;tseen=0;theirs=ours=0;tname=name;}
static byte optbit(byte o){
    return o==0?1:o==1?2:o==3?4:o==24?8:o==31?16:0;
}
static const byte tsize[]={255,250,31,0,80,0,25,255,240};
static const byte tsize40[]={255,250,31,0,40,0,25,255,240};
static const byte ttype[]={255,250,24,0,65,78,83,73,255,240};
static const byte tpet[]={255,250,24,0,80,69,84,83,67,73,73,255,240};
static void option(byte verb,byte o){
    static byte r[3];
    byte b=optbit(o),yes=0;
    r[0]=255;r[2]=o;
    if(verb==251||verb==252){           /* WILL, WONT: binary, echo and no go-ahead are fine */
        b&=7;
        if(verb==251&&b){if(theirs&b)return;theirs|=b;yes=1;}
        else if(verb==252){if(!(theirs&b))return;theirs&=~b;}
        r[1]=yes?253:254;
    }else{                              /* DO, DONT */
        b&=29;
        if(verb==253&&b){if(ours&b)return;ours|=b;yes=1;}
        else if(verb==254){if(!(ours&b))return;ours&=~b;}
        r[1]=yes?251:252;
    }
    raw(r,3);
    if(yes&&verb==253&&o==31)raw(tname==2?(const byte*)tsize40:tsize,9);
}
/* Removes the protocol from n bytes at p, returns what is left. */
static word telnet(byte *p,word n){
    byte *in=p;byte *out=p;byte c;
    if(!tstate&&!memchr(p,255,n)){tseen+=n;if(tseen>999)tseen=999;return n;}
    while(n--){
        c=*in++;
        if(tseen<999)++tseen;
        switch(tstate){
        case 0:
            if(c==255&&(tn||tseen<256))tstate=1;else *out++=c;
            break;
        case 1:
            tstate=0;
            if(!tn){
                if(c<250||c==255){              /* not telnet; the IAC itself is lost at most */
                    if(c!=255)*out++=c;
                    break;
                }
                tn=1;
            }
            if(c==255)*out++=c;
            else if(c==250){tstate=3;tsub=0;}
            else if(c>250){tverb=c;tstate=2;}
            break;
        case 2:option(tverb,c);tstate=0;break;
        case 3:
            if(c==255)tstate=4;
            else{if(!tsub)tkind=c;else if(tsub==1&&c!=1)tkind=0;if(tsub<9)++tsub;}
            break;
        case 4:
            if(c==240){
                tstate=0;
                if(tkind==24&&tsub==2){if(tname)raw(tpet,13);else raw(ttype,10);}
            }else tstate=3;
            break;
        }
    }
    return out-p;
}
