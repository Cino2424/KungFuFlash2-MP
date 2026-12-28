/* T80 native C128 terminal, 1 MHz with VDC. */
#include <c128.h>
#include <cbm.h>
#include <conio.h>
#include <peekpoke.h>
typedef unsigned char byte;
#define ID 0xde08
#define STATUS 0xde09
#define DATA 0xde0a
#define out cbm_k_bsout
static void print(const char *s){while(*s)out(*s++);}
static byte ascii(byte c){
    if(c>=65 && c<=90)return c+32;
    if(c>=193 && c<=218)return c-128;
    if(c==CH_DEL)return 8;
    if(c==13 || (c>=32 && c<96))return c;
    return 0;
}
static byte escape,lastcr;
static void display(byte c){
    if(c==27){escape=1;return;}
    if(escape){
        if(escape==1)escape=c==91?2:0;
        else if(c>=64 && c<=126)escape=0;
        return;
    }
    if(c==10 && lastcr){lastcr=0;return;}
    lastcr=c==13;
    if(c==10||c==13)out(13);
    else if(c==8||c==127)out(157);
    else if(c==9)out(32);
    else if(c>=97&&c<=122)out(c-32);
    else if(c>=65&&c<=90)out(c+128);
    else if(c>=32&&c<=126)out(c);
}
static byte send(byte c){
    unsigned n=30000;
    while(!(PEEK(STATUS)&64))if(!--n)return 0;
    POKE(DATA,c);return 1;
}
int main(void){
    byte c,loss=0,mode,wasfast=isfast();
    slow();
    mode=videomode(VIDEOMODE_80COL);
    out(147);out(14);out(159);
    print("T80  /  C128   +   KFF2 J3   +   ESP32\r\n");
    out(5);
    print("AT?  help     CTRL-X  hang up     RUN/STOP  exit\r\n");
    if(PEEK(ID)!=0x54 || (PEEK(STATUS)&0x3e)!=32){
        print("No T80 interface. Local keyboard test. RUN/STOP exits.\r\n");
        while((c=cgetc())!=CH_STOP)display(ascii(c));
    }else{
        POKE(ID,0x54);
        print("J3 ready. Type AT and press RETURN.\r\n");
        while(1){
            if((PEEK(STATUS)&1)&&!loss){loss=1;print("\r\n[RX overflow]\r\n");}
            if(PEEK(STATUS)&128)display(PEEK(DATA));
            if(kbhit()){
                c=cgetc();
                if(c==CH_STOP){send(29);break;}
                c=c==24?29:ascii(c);
                if(c&&!send(c)){print("\r\n[TX timeout]\r\n");break;}
            }
        }
        POKE(ID,0);
    }
    videomode(mode);
    if(wasfast)fast();
    return 0;
}
