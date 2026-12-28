/* DNP directory and file chains. T/S expressed as track*256 + sector. */
typedef unsigned char byte;
typedef unsigned short word;
typedef struct { char name[17]; byte type; word ts,blocks; } Entry;
#define MAXFILES 350
#define DIRTYPE 6
#define DNP 8
#define IMAGE 9
#define PLAIN 10
static Entry item[MAXFILES];
static word total;
static char title[17];
byte sector[256];
static byte getblock(word ts);
static byte aborted(void);
static word pair(byte* b){return (word)b[0]*256u+b[1];}
static byte copyname(char* to,const byte* from){
    byte i=0;
    while(i<16 && from[i] && from[i]!=160){to[i]=from[i];++i;}
    while(i && to[i-1]==32)--i;
    to[i]=0;return i;
}
static word chain[48];
static byte dnpdir(word head){
    byte i,j,k=0;word ts;byte* b;Entry *e;
    total=0;
    if(head<256||!getblock(head)||sector[2]!=72)return 0;
    copyname(title,sector+4);ts=pair(sector);
    while(ts>=256){
        if(k>=48||aborted())return 0;
        for(j=0;j<k;j++)if(ts==chain[j])return 0;
        chain[k++]=ts;
        if(!getblock(ts))return 0;
        for(i=0;i<8;i++){
            b=sector+32*i;
            if(!(b[2]&7))continue;
            if(total==MAXFILES)return 2;
            e=&item[total++];
            e->ts=pair(b+3);e->type=b[2]&7;
            e->blocks=b[30]+b[31]*256u;
            copyname(e->name,b+5);
        }
        ts=pair(sector);
    }
    return 1;
}
static byte sample[512];
static word length;
static byte preview(word ts){
    byte i,k=0;word n;
    length=0;
    while(ts>=256 && length<512){
        for(i=0;i<k;i++)if(chain[i]==ts)return 0;
        chain[k++]=ts;
        if(!getblock(ts)||(!sector[0]&&!sector[1]))return 0;
        n=sector[0]?254:sector[1]-1;
        if(n>512-length)n=512-length;
        memcpy(sample+length,sector+2,n);length+=n;
        ts=pair(sector);
    }
    return length!=0;
}
