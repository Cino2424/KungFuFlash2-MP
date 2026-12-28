/* Name lookup over TCP, so the ESP needs no new command. RFC 1035. Host-testable. */
static byte dnsid;
static byte lower(byte c){              /* C128 keys to ASCII */
    if(c>=193&&c<=218)return c-96;
    if(c>=97&&c<=122)return c;
    if(c>=65&&c<=90)return c+32;
    return c;
}
/* a.b.c.d with nothing else. ip[4] is only valid then. */
static byte dotted(const byte *s,byte *ip){
    byte i,k;word v;
    for(i=0;i<4;i++){
        for(v=k=0;*s>=48&&*s<=57&&k<3;++s,++k)v=v*10+*s-48;
        if(!k||v>255)return 0;
        ip[i]=(byte)v;
        if(*s!=(i<3?46:0))return 0;
        ++s;
    }
    return 1;
}
/* Query with its length in front at o, returns the size or 0 for a bad name. */
static byte dnsask(const byte *s,byte *o){
    byte *p=o+14,*len;
    byte n,c;
    memset(o,0,14);
    o[3]=++dnsid;o[2]=0x4b;o[4]=1;o[7]=1;
    do{
        len=p++;n=0;
        while((c=lower(*s))!=0&&c!=46){
            if(++n>63||p-o>200)return 0;
            *p++=c;++s;
        }
        if(!n)return 0;
        *len=n;
        if(*s)++s;
    }while(*s);
    *p++=0;*p++=0;*p++=1;*p++=0;*p++=1;
    o[1]=p-o-2;
    return p-o;
}
static word dnsname(const byte *b,word i,word n){      /* behind a name, 0 if broken */
    while(i<n){
        if(!b[i])return i+1;
        if(b[i]>=192)return i+2;
        i+=b[i]+1;
    }
    return 0;
}
/* Answer without the length. 0 found, 1 no such host, 2 broken */
static byte dnsread(const byte *b,word n,byte *ip){
    word i=12,size;byte k;
    if(n<12||b[0]!=0x4b||b[1]!=dnsid||!(b[2]&128)||b[4]||b[5]!=1)return 2;
    if(b[3]&15)return (b[3]&15)==3?1:2;
    i=dnsname(b,i,n);if(!i)return 2;
    i+=4;
    for(k=b[7];k;--k){
        i=dnsname(b,i,n);
        if(!i||i+10>n)return 2;
        size=(b[i+8]<<8)|b[i+9];
        if(size>n||i+10+size>n)return 2;
        if(!b[i]&&b[i+1]==1&&size==4){memcpy(ip,b+i+10,4);return 0;}
        i+=10+size;
    }
    return 1;
}
