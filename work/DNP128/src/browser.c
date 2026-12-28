#include <cbm.h>
#include <c128.h>
#include <string.h>
#include <peekpoke.h>
#include "core.h"
#ifdef LAB
#define box ((volatile byte*)0xbf00)
static byte aborted(void){return box[254];}
#else
static byte aborted(void){return 0;}
#endif
extern void __fastcall__ pos(word);
extern byte op(void),fetch(void);
extern byte __fastcall__ input(byte lfn);
#define at(x,y) pos((word)(y)*256u+(x))
#define put cbm_k_bsout
static byte dev=9,kff,inside,depth,limited;
static word heads[12],history[12],selected;
static char dos[36],path[32];
static byte rawopen(byte l,byte sa,const char *name){
    cbm_k_setnam(name);cbm_k_setlfs(l,dev,sa);return op()==0;
}
static void closech(byte l){cbm_k_clrch();cbm_k_close(l);}
static byte doscmd(char *s){
    byte i=0,c;
    dos[0]=0;
    if(rawopen(15,15,s)&&!input(15)){
        do{
            c=cbm_k_basin();
            if(c==13)break;
            dos[i++]=c;
        }while(i<32&&!cbm_k_readst());
    }
    dos[i]=0;cbm_k_clrch();
    return i>=2&&dos[0]==48&&dos[1]==48;
}
static void dec3(char *p,byte n){
    p[0]=48+n/100;p[1]=48+(n/10)%10;p[2]=48+n%10;
}
static byte kbuf[32];
/* 2.T2 loses most plain STA $DE0B/$DE0E/$DE0F. An indexed store reads the same
   address one cycle earlier and got through every time on the real C128. */
static void kput(byte reg,byte value){((volatile byte*)0xde00)[reg]=value;}
static byte kread(byte opn,word arg,byte *dst,word size){
    word t=60000u;
    if(PEEK(0xde0b)!=0x4b || PEEK(0xde0c)==128)return 0;
    kput(14,(byte)arg);kput(15,arg>>8);
    kput(11,opn);
    while(PEEK(0xde0c)==128)if(!--t)return 0;
    if(PEEK(0xde0c)!=1)return 0;
    while(size--)*dst++=PEEK(0xde0d);
    return 1;
}
static byte getblock(word ts){
    byte ok=0;
    if(kff)return kread(6,ts,sector,256);
    strcpy(path,"u1:2 0 000 000");
    dec3(path+7,ts>>8);dec3(path+11,(byte)ts);
    if(rawopen(2,2,"#")&&doscmd(path)&&!input(2))ok=fetch()==0;
    closech(2);closech(15);return ok;
}
static byte fold(byte c){
    if(c>=193 && c<=218)c-=128;
    if(c>=97 && c<=122)c-=32;
    return c;
}
static byte kind(char *s,byte folder){
    byte len=strlen(s),i;
    char ext[5];
    if(len>=4){
        for(i=0;i<4;i++){ext[i]=fold(s[len-4+i]);}
        ext[4]=0;
        if(!strcmp(ext,".dnp"))return DNP;
        if(!strcmp(ext,".d64")||!strcmp(ext,".d71")||!strcmp(ext,".d81"))return IMAGE;
    }
    return folder?DIRTYPE:PLAIN;
}
static byte ieclist(void){
    byte line[65],i,j,quoted,first=1,c;
    word blocks;
    total=0;
    if(!rawopen(5,0,"$")||input(5)){closech(5);return 0;}
    cbm_k_basin();cbm_k_basin();
    while(!cbm_k_readst()&&!aborted()){
        c=cbm_k_basin();if(cbm_k_readst())break;
        if(!(cbm_k_basin()|c))break;
        blocks=cbm_k_basin();blocks+=256u*cbm_k_basin();
        i=0;
        while(!cbm_k_readst()&&(c=cbm_k_basin())!=0)if(i<64)line[i++]=c;
        for(j=0;j<i&&line[j]!=34;j++){}
        if(j>=i)continue;
        quoted=++j;
        while(j<i&&line[j]!=34)j++;
        if(j>=i)continue;
        line[j]=0;
        if(first){copyname(title,line+quoted);first=0;continue;}
        if(total>=MAXFILES){closech(5);return 2;}
        copyname(item[total].name,line+quoted);
        ++j;while(j<i&&line[j]==32)++j;
        item[total].type=kind(item[total].name,j+2<i&&line[j]==68&&line[j+1]==73&&line[j+2]==82);
        if(item[total].type==PLAIN&&j<i&&line[j]==80)item[total].type=2;
        item[total].ts=0;item[total++].blocks=blocks;
    }
    closech(5);return !first;
}
/* Firmware after 2.T5: argument 1 lists all files and entries carry the length of
   the long name. Older firmware ignores the argument. Opening a file ends the
   listing, so both start with command 1 again. */
#define CRT 11
static byte kfull;
#ifdef LAUNCHER
#define HOMEROWS 17
#define LONGNAME 38
static char longname[HOMEROWS][LONGNAME+1];     /* of the first startable entries */
static byte kept;
static byte startable(byte type){return type==2||type==IMAGE||type==CRT;}
static void keepname(void){
    byte n=kbuf[25],i;
    char *p;
    if(kept==HOMEROWS||!startable(kbuf[0]))return;
    p=longname[kept++];
    if(n>LONGNAME)n=LONGNAME;
    for(i=0;i<n;i++)p[i]=PEEK(0xde0d);          /* goes on behind the 26 bytes */
    p[n]=0;
}
#endif
static byte klist(void){
    total=0;kfull=0;
    if(!kread(1,1,kbuf,17))return 0;
    copyname(title,kbuf);
    while(total<MAXFILES){
        if(!kread(2,0,kbuf,26))return 0;
        if(!kbuf[0])return 1;
        kfull=kbuf[25];
#ifdef LAUNCHER
        keepname();
#endif
        item[total].type=kbuf[0];item[total].ts=kbuf[1]+256u*kbuf[2];
        item[total].blocks=kbuf[3]+256u*kbuf[4];copyname(item[total++].name,kbuf+5);
    }
    return 2;
}
/* size in kbuf[0] to kbuf[3], then blocks with command 9 */
static byte kopen(word ts){
    return kfull&&kread(1,1,kbuf,0)&&kread(8,ts,kbuf,5);
}
static byte listing(void){
    byte r;
    selected=0;total=0;title[0]=0;
    if(inside)r=dnpdir(heads[depth]);
    else if(kff)r=klist();
    else r=ieclist();
    limited=r==2;return r;
}
static byte cd(const char *s){
    byte i;
    for(i=0;s[i];i++)if(s[i]==13||s[i]==42||s[i]==63||s[i]==58||s[i]==47)return 0;
    strcpy(path,"cd:");strcat(path,s);i=doscmd(path);closech(15);return i;
}
static byte enter(word n){
    Entry *e=&item[n];
    if(inside){
        if(e->type!=DIRTYPE||depth>=11)return 0;
        history[depth]=n;heads[++depth]=e->ts;
        if(listing())return 1;
        --depth;listing();return 0;
    }
    if(kff){
        if(!kread(1,1,kbuf,0)||!kread(e->type==DNP?4:3,e->ts,kbuf,0))return 0;
    }else if(!cd(e->name))return 0;
    if(e->type==DNP){inside=1;depth=0;heads[0]=257;}
    return listing();
}
static byte back(void){
    word old=0;
    if(inside&&depth)old=history[--depth];
    else{
        if(kff){if(!kread(inside?5:7,0,kbuf,0))return 0;}
        else {char parent[2];parent[0]=95;parent[1]=0;if(!cd(parent))return 0;}
        inside=0;
    }
    if(!listing())return 0;
    if(old<total)selected=old;
    return 1;
}
#ifdef PROBE
int main(void){
    word j,i;
    byte hit=0,ok=0;
    box[0]=1;
    if(!listing())return 0;
    box[1]=total;
    for(j=0;j<total;j++)if(item[j].type==DNP){
        byte *log=(byte*)0xbf20+hit*40;
        if(hit>=4)break;
        box[0]=10+hit;box[2]=j;
        memcpy(log,item[j].name,17);
        if(enter(j)){
            log[17]=total;log[18]=total>>8;
            memcpy(log+19,title,17);
            for(i=0;i<total;i++)if(item[i].type==2||item[i].type==1){
                if(preview(item[i].ts)){log[36]=length;log[37]=length>>8;++ok;}
                break;
            }
        }
        hit++;box[3]=ok;
        if(!inside||!back())return 0;
    }
    box[0]=20;box[1]=hit;box[2]=ok;
    return 0;
}
#endif
#ifndef PROBE
#include "ui.h"
#endif
