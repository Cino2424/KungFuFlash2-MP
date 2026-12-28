#pragma once
#include "tap.h"
#include <stdio.h>
#include <stdlib.h>
#include <strings.h>
// File manager for the card in the KFF2, as a web page of the ESP32. No other part of the C128 is reached.
// The page (web/files.html) knows how files are uploaded, copied and so on, this side passes on
// requests to the KFF2 (SDWeb/README.md, "Firmware 2.T6"), checks them and repeats lost ones.
//
//   GET  /             the page, also without a password
//   GET  /s            state as JSON
//   POST /login        password                      POST /password  new password, the first one without login
//   POST /code         eight characters from C128.TXT, only needed if the service was never there
//   POST /k            requests: command, length, data, ... Answers: status, length, data, ... up to the first error
//   POST /l            path. Answer: status, then all entries as in NEXT with dates
//   POST /w            position (4), data. Answer: status, next position (4)
//   GET  /r?p=&n=      status, then data of the opened file from position p
//
// X-Job is a number the page chooses. BEGIN and OPEN take the card for that number, COMMIT and ABORT
// give it back, as do 30 seconds without a request.
template<class Tap,class Os> struct Kff128 {
  Tap &tap;
  enum { HELLO=1,LIST,NEXT,MKDIR,BEGIN,WRITE,VERIFY,COMMIT,ABORT,DELETE,SOURCE,RENAME,COPY,STAMP,OPEN,READ,SPACE };
  enum { OK=1,BADCRC,BAD,STATE,OFFSET=10 };
  // Our own, not from the KFF2
  enum { NOLINK=100,BUSYPI,BUSYTAB,NOKFF,OLDKFF,LOSTLINK };
  uint16_t base=0;
  uint8_t tag;
  uint32_t job=0,jobEnd=0;
  bool leftover=false;uint32_t leftTime=0;   // a transfer of ours was given up
  uint8_t msg[224],ans[224];           // ans: answer of the KFF2, data from ans+11, length ans[6]
  explicit Kff128(Tap &t):tap(t),tag(Os::random()){}
  static void put(uint8_t *p,uint32_t v){for(int i=0;i<4;i++,v>>=8)p[i]=v;}
  static uint32_t get(const uint8_t *p){return p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;}
  static uint32_t crc(uint32_t c,const uint8_t *p,unsigned n){
    c=~c;
    while(n--){c^=*p++;for(int i=0;i<8;i++)c=c>>1^(c&1?0xedb88320:0);}
    return ~c;
  }
  bool peek(uint16_t a,uint8_t n,uint8_t *o){
    uint8_t q[4]={(uint8_t)a,(uint8_t)(a>>8),0,n},b[256];
    if(tap.ask(2,q,4,b,6000)!=n)return false;
    memcpy(o,b,n);return true;
  }
  unsigned size=0;                     // of msg
  void build(uint8_t cmd,const uint8_t *d,uint8_t n){
    uint8_t *h=msg+n;memcpy(msg,d,n);h[0]=cmd;h[1]=++tag;h[2]=n;
    put(h+3,crc(crc(0,h,3),msg,n));h[7]=0xa5;size=n+8;
  }
  bool send(){
    uint8_t q[227],b[256];uint16_t a=0xe000-size;
    q[0]=a;q[1]=a>>8;q[2]=0;memcpy(q+3,msg,size);
    return tap.ask(3,q,3+size,b,6000)==1;
  }
  // The answer at $DF00 or $DF20 if it is complete and belongs to the last request
  bool answer(uint8_t expect){
    if(!peek(base,11+expect,ans)||memcmp(ans,"KW81",4)||ans[4]!=tag||ans[6]>213)return false;
    if(ans[6]>expect&&!peek(base+11+expect,ans[6]-expect,ans+11+expect))return false;
    return get(ans+7)==crc(crc(0,ans+4,3),ans+11,ans[6]);
  }
  // The same request until its answer comes. The KFF2 carries it out only once.
  uint8_t call(uint8_t cmd,const uint8_t *d,uint8_t n,uint8_t expect=6,uint32_t patience=20000){
    uint32_t start=Os::now();
    build(cmd,d,n);
    for(;;){
      tap.want(90000);tap.hold(60000);
      if(send())for(int i=0;i<3;i++){
        if(answer(expect)){if(ans[5]==BADCRC)break;return ans[5];}
        if(!tap.ready())break;
        Os::sleep(20<<i);
      }
      if(tap.closing||Os::now()-start>patience)return LOSTLINK;
      Os::sleep(200);
    }
  }
  void lose(){leftover=true;leftTime=Os::now();}
  // Before each web request that reaches the card. 0 or an error
  uint8_t enter(uint32_t who){
    tap.want(90000);
    if(job&&!Tap::ahead(jobEnd)){job=0;lose();}
    if(job&&job!=who)return BUSYTAB;
    uint32_t start=Os::now();
    while(!tap.ready()){if(tap.closing||Os::now()-start>12000)return NOLINK;Os::sleep(20);}
    while(!tap.claim(60000)){if(tap.closing||Os::now()-start>12000)return BUSYPI;Os::sleep(100);}
    if(job)return 0;
    // Only read at first, there could be a REU at $DF00. $DF00 itself stays unread too, see SDWeb/cards.py.
    uint8_t b[4];
    for(int i=0;;i++){
      if(peek(0xdf01,3,b)){
        if(!memcmp(b,"W81",3)){base=0xdf00;break;}
        if(peek(0xdf20,4,b)){if(!memcmp(b,"KW81",4)){base=0xdf20;break;}return NOKFF;}
      }
      if(i==3||tap.closing)return LOSTLINK;
      Os::sleep(300);
    }
    uint8_t s=call(HELLO,msg,0,6,8000);
    if(s!=OK)return s;
    if(ans[6]<6||!(ans[16]&1))return OLDKFF;
    if(ans[11]){                       // a transfer was left behind, or the service pauses in one
      if(!(leftover&&(int32_t)(leftTime-tap.touched)>0)&&Os::now()-tap.touched<60000)return BUSYPI;
      s=call(ABORT,msg,0);if(s!=OK)return s;
    }
    leftover=false;return 0;
  }
  void leave(){
    if(job)jobEnd=Os::now()+30000;
    tap.hold(job?30000:0);
  }
  static bool allowed(uint8_t c){return c>=MKDIR&&c<=SPACE&&c!=WRITE&&c!=READ;}   // not START and GO
  // One request of /k
  uint8_t run(uint32_t who,uint8_t cmd,const uint8_t *d,uint8_t n){
    uint8_t s=call(cmd,d,n,6,cmd==SPACE?60000:30000);
    if((cmd==BEGIN||cmd==OPEN)&&s==OK)job=who;
    if(s==LOSTLINK)lose();
    if((cmd==COMMIT&&s==OK)||cmd==ABORT)job=0;
    return s;
  }
  // Writes a piece of the file. Every 16th block waits for its answer, a gap shows there.
  uint8_t write(uint32_t &pos,const uint8_t *d,unsigned n){
    uint32_t from=pos;unsigned count=0,faults=0;
    while(pos-from<n){
      uint8_t b[213];unsigned at=pos-from,k=n-at<209?n-at:209;
      put(b,pos);memcpy(b+4,d+at,k);
      if(++count%16&&at+k<n){
        build(WRITE,b,4+k);tap.want(90000);tap.hold(60000);
        if(send()){pos+=k;continue;}
      }
      uint8_t s=call(WRITE,b,4+k);
      if(s!=OK&&s!=OFFSET)return s;
      uint32_t next=ans[6]==4?get(ans+11):0;
      if(s==OFFSET&&(++faults>8||next<from||next>from+n)){pos=next;return s;}
      pos=next;
    }
    return OK;
  }
};

// R: one HTTP request. method(), path(), query(), header(name,buffer,size), length(), recv(buffer,size),
// begin(code,type,cookie), send(data,size), end(), local(text) and peer(ip)
template<class Tap,class Os> struct Files128 {
  Tap &tap;
  Kff128<Tap,Os> kff;
  const uint8_t *page;unsigned pageSize;
  // Password: salt and hash in flash, see Os::load and Os::save
  uint8_t secret[48]={};bool set=false;
  std::atomic<bool> forget{false};     // AT+WEBRESET
  struct Session{char id[33];uint32_t used;} session[4]={};
  unsigned fails=0;uint32_t failTime=0;
  enum{PIECE=4096};
  Files128(Tap &t,const uint8_t *p,unsigned n):tap(t),kff(t),page(p),pageSize(n){}
  void start(){set=Os::load(secret);}
  static bool same(const uint8_t *a,const uint8_t *b,unsigned n){uint8_t d=0;while(n--)d|=*a++^*b++;return !d;}
  template<class R> static bool fail(R &r,int code,const char *text){
    r.begin(code,"text/plain; charset=utf-8",nullptr);r.send(text,strlen(text));r.end();return true;
  }
  template<class R> static bool full(R &r,uint8_t *b,unsigned n){
    for(unsigned k=0;k<n;){int g=r.recv(b+k,n-k);if(g<=0)return false;k+=g;}
    return true;
  }
  static void random(uint8_t *b,unsigned n){while(n--)*b++=Os::random();}
  template<class R> int who(R &r){
    char c[256],*p;
    if(!r.header("Cookie",c,sizeof c)||!(p=strstr(c,"c128esp="))||strlen(p+8)<32)return -1;
    for(int i=0;i<4;i++)if(session[i].id[0]&&same((uint8_t*)p+8,(uint8_t*)session[i].id,32)){session[i].used=Os::now();return i;}
    return -1;
  }
  template<class R> bool welcome(R &r){
    int k=0;uint8_t b[16];char cookie[100];
    for(int i=0;i<4;i++){if(!session[i].id[0]){k=i;break;}if((int32_t)(session[i].used-session[k].used)<0)k=i;}
    random(b,16);for(int i=0;i<16;i++)snprintf(session[k].id+2*i,3,"%02x",b[i]);
    session[k].used=Os::now();
    snprintf(cookie,sizeof cookie,"c128esp=%s; Path=/; HttpOnly; SameSite=Strict",session[k].id);
    r.begin(200,"text/plain",cookie);r.end();return true;
  }
  template<class R> bool password(R &r,bool in,bool choose){
    char text[65]={};uint8_t h[32];unsigned n=r.length();
    if(n>64||!full(r,(uint8_t*)text,n))return fail(r,400,"Das Passwort ist zu lang.");
    if(choose){
      if(set&&!in)return fail(r,401,"Bitte erst anmelden.");
      if(n<8||strlen(text)!=n)return fail(r,400,"Das Passwort braucht mindestens 8 Zeichen.");
      random(secret,16);
      if(!Os::hash(text,secret,secret+16)||!Os::save(secret)){start();return fail(r,500,"Das Passwort ließ sich nicht speichern.");}
      set=true;memset(session,0,sizeof session);fails=0;return welcome(r);
    }
    if(!set)return fail(r,409,"Es ist noch kein Passwort festgelegt.");
    if(fails>=5&&Os::now()-failTime<60000)return fail(r,429,"Zu viele Versuche. Bitte eine Minute warten.");
    if(!Os::hash(text,secret,h)||!same(h,secret+16,32)){
      fails=fails>=5?1:fails+1;failTime=Os::now();return fail(r,403,"Das Passwort stimmt nicht.");
    }
    fails=0;return welcome(r);
  }
  template<class R> bool state(R &r,bool in){
    char t[260];
    bool up=tap.ready();
    int n=snprintf(t,sizeof t,"{\"set\":%s,\"in\":%s",set?"true":"false",in?"true":"false");
    if(in)n+=snprintf(t+n,sizeof t-n,",\"link\":\"%s\",\"pi\":%s,\"code\":%s,\"heap\":%u,\"least\":%u,\"version\":\"%s\"",
      up?"on":tap.link==Tap::OTHER?"other":"off",up&&!tap.local?"true":"false",tap.known?"true":"false",
      (unsigned)Os::heap(),(unsigned)Os::least(),Os::version());
    t[n++]='}';
    r.begin(200,"application/json",nullptr);r.send(t,n);r.end();return true;
  }
  template<class R> static bool octets(R &r){r.begin(200,"application/octet-stream",nullptr);return true;}
  template<class R> static bool only(R &r,uint8_t s){octets(r);r.send(&s,1);r.end();return true;}
  template<class R> bool requests(R &r,uint32_t job){
    uint8_t b[520];unsigned n=r.length();
    if(!job||!n||n>sizeof b||!full(r,b,n))return fail(r,400,"Ungültig");
    for(unsigned i=0;i<n;i+=2+b[i+1])if(i+2>n||i+2+b[i+1]>n||b[i+1]>213||!kff.allowed(b[i]))return fail(r,400,"Ungültig");
    uint8_t s=kff.enter(job);
    if(s){if(s!=kff.BUSYTAB)kff.leave();return only(r,s);}
    octets(r);
    for(unsigned i=0;i<n;i+=2+b[i+1]){
      uint8_t o[215];
      s=kff.run(job,b[i],b+i+2,b[i+1]);
      o[0]=s;o[1]=s<100?kff.ans[6]:0;memcpy(o+2,kff.ans+11,o[1]);
      r.send(o,2+o[1]);
      if(s!=kff.OK)break;
    }
    kff.leave();r.end();return true;
  }
  template<class R> bool list(R &r,uint32_t job){
    uint8_t p[213];unsigned n=r.length();static const uint8_t dates=1;
    if(!n||n>sizeof p||!full(r,p,n))return fail(r,400,"Ungültig");
    uint8_t s=kff.enter(job);
    if(s){if(s!=kff.BUSYTAB)kff.leave();return only(r,s);}
    octets(r);s=kff.call(kff.LIST,p,n);
    // Each piece starts with its status. Only OK with no data is the end.
    while(s==kff.OK){
      s=kff.call(kff.NEXT,&dates,1,213);
      if(s!=kff.OK)break;
      uint8_t o[215]={s,kff.ans[6]};memcpy(o+2,kff.ans+11,o[1]);
      if(!r.send(o,2+o[1])||!o[1])break;
    }
    if(s!=kff.OK){uint8_t o[2]={s,0};r.send(o,2);}
    kff.leave();r.end();return true;
  }
  template<class R> bool write(R &r,uint32_t job){
    unsigned n=r.length();uint8_t o[5]={};
    if(n<5||n>4+PIECE)return fail(r,400,"Ungültig");
    uint8_t *b=(uint8_t*)malloc(n);
    if(!b)return fail(r,503,"Zu wenig Speicher");
    if(!full(r,b,n)){free(b);return false;}
    uint8_t s=job&&job==kff.job?kff.enter(job):(uint8_t)kff.STATE;uint32_t pos=kff.get(b);
    if(!s){s=kff.write(pos,b+4,n-4);}
    if(job&&job==kff.job)kff.leave();
    free(b);o[0]=s;kff.put(o+1,pos);
    octets(r);r.send(o,5);r.end();return true;
  }
  template<class R> bool read(R &r,uint32_t job){
    char q[40];unsigned long p=0,n=0;
    if(!r.query(q,sizeof q)||sscanf(q,"p=%lu&n=%lu",&p,&n)!=2||!n||n>65536)return fail(r,400,"Ungültig");
    uint8_t s=job&&job==kff.job?kff.enter(job):(uint8_t)kff.STATE;
    if(s)return only(r,s);
    octets(r);
    // The first block is asked for, the KFF2 shows each further one by itself once the last is read.
    // Pieces start with status and length like in list().
    uint32_t pos=p,end=p+n;bool fresh=false;int old=0;
    while(pos<end){
      bool good=false;
      if(fresh){
        good=kff.answer(213)&&kff.ans[5]==kff.OK&&kff.ans[6]>=4;
        if(good&&kff.get(kff.ans+11)<pos&&old++<3)continue;         // still the old one
        good=good&&kff.get(kff.ans+11)==pos;
      }
      if(!good){
        uint8_t a[4];kff.put(a,pos);s=kff.call(kff.READ,a,4,213);
        if(s!=kff.OK||kff.ans[6]<4||kff.get(kff.ans+11)!=pos){uint8_t o[2]={(uint8_t)(s==kff.OK?9:s),0};r.send(o,2);break;}
      }
      tap.want(90000);tap.hold(60000);
      uint8_t o[211]={1,(uint8_t)(kff.ans[6]-4)};
      if(o[1]>end-pos)o[1]=end-pos;
      memcpy(o+2,kff.ans+15,o[1]);
      if(!r.send(o,2+o[1])||!o[1])break;
      pos+=o[1];fresh=kff.ans[6]==213;old=0;
    }
    kff.leave();r.end();return true;
  }
  // Only the home network, only under the own address (another site could point its name here), and
  // changes only from the own page.
  template<class R> bool outside(R &r,bool post){
    uint8_t ip[4];char own[24],h[64],o[80];
    if(!r.peer(ip)||!(ip[0]==10||ip[0]==127||(ip[0]==192&&ip[1]==168)||(ip[0]==172&&(ip[1]&0xf0)==16)))return true;
    if(!r.local(own,sizeof own)||!r.header("Host",h,sizeof h)||strcmp(h,own))return true;
    return post&&(!r.header("Origin",o,sizeof o)||strncmp(o,"http://",7)||strcmp(o+7,own));
  }
  // false: close the connection. A short body is read to its end, otherwise the browser would lose the answer.
  template<class R> bool handle(R &r){
    bool ok=route(r);uint8_t b[64];
    for(unsigned k=0;k<=PIECE&&r.recv(b,sizeof b)>0;k+=sizeof b);
    return ok;
  }
  template<class R> bool route(R &r){
    bool post=r.post();const char *u=r.path();
    if(outside(r,post))return fail(r,403,"Nur im Heimnetz unter der eigenen Adresse");
    if(forget.exchange(false)){set=false;memset(session,0,sizeof session);}
    if(!post&&!strcmp(u,"/")){r.begin(200,"text/html; charset=utf-8",nullptr,true);r.send(page,pageSize);r.end();return true;}
    bool in=who(r)>=0;
    if(!post&&!strcmp(u,"/s"))return state(r,in);
    if(post&&!strcmp(u,"/login"))return password(r,in,false);
    if(post&&!strcmp(u,"/password"))return password(r,in,true);
    if(!in)return fail(r,401,"Bitte anmelden.");
    char j[12]="";r.header("X-Job",j,sizeof j);uint32_t job=strtoul(j,nullptr,10);
    if(post&&!strcmp(u,"/k"))return requests(r,job);
    if(post&&!strcmp(u,"/l"))return list(r,job);
    if(post&&!strcmp(u,"/w"))return write(r,job);
    if(!post&&!strcmp(u,"/r"))return read(r,job);
    if(post&&!strcmp(u,"/code")){
      char t[9]={};
      if(r.length()!=8||!full(r,(uint8_t*)t,8))return fail(r,400,"Der Code hat 8 Zeichen.");
      for(int i=0;i<8;i++)if(t[i]<33||t[i]>126)return fail(r,400,"Der Code hat 8 Zeichen.");
      tap.remember(t,nullptr);tap.news=true;tap.want(90000);
      r.begin(200,"text/plain",nullptr);r.end();return true;
    }
    return fail(r,404,"Gibt es nicht");
  }
};
