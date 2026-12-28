#pragma once
#include "service.h"
#include "speed.h"
#include "tap.h"
#include <WiFiClientSecure.h>
#include <mbedtls/pkcs5.h>
#include <mbedtls/md.h>
// Same key as in Game128/server/spiel.py. Slow on purpose, against trying out codes.
static bool key128(const char *code,char *hex){
  static char last[17];static char done[65];
  if(strcmp(code,last)){
    uint8_t k[32];mbedtls_md_context_t c;mbedtls_md_init(&c);
    bool ok=!mbedtls_md_setup(&c,mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),1)&&
      !mbedtls_pkcs5_pbkdf2_hmac(&c,(const uint8_t*)code,strlen(code),(const uint8_t*)"GAME128 TLS",11,4096,32,k);
    mbedtls_md_free(&c);if(!ok)return false;
    for(int i=0;i<32;i++)sprintf(done+2*i,"%02x",k[i]);
    strcpy(last,code);
  }
  strcpy(hex,done);return true;
}
struct GameSocket {
  WiFiClient plain;
  WiFiClientSecure *tls=nullptr;  // only while in use, its buffers take about 40 KB
  WiFiClient *client=&plain;
  void stop(){plain.stop();client=&plain;if(tls){tls->stop();delete tls;tls=nullptr;}}
  uint8_t secure(const uint8_t *p,uint16_t port,const char *code){
    static char key[65];char text[2];
    if(!key128(code,key))return SOCKET128;
    tls=new(std::nothrow) WiFiClientSecure;
    if(!tls)return SOCKET128;
    client=tls;tls->setPreSharedKey("GAME128",key);tls->setHandshakeTimeout(8);
    if(tls->connect(IPAddress(p[0],p[1],p[2],p[3]),port,3000))return OK128;
    int e=tls->lastError(text,sizeof text);  // -1: nobody there or too slow, else TLS said no
    stop();return e==-1||e==0?SOCKET128:DENIED128;
  }
  bool open(const uint8_t *p,uint16_t port){
    bool ok=plain.connect(IPAddress(p[0],p[1],p[2],p[3]),port,3000);
    if(ok)plain.setNoDelay(true);
    return ok;
  }
  bool resolve(const char *name,uint8_t *ip){
    IPAddress a;if(WiFi.hostByName(name,a)!=1)return false;
    for(int i=0;i<4;i++)ip[i]=a[i];
    return true;
  }
  bool sendAll(const uint8_t *p,unsigned n){return client->connected()&&client->write(p,n)==n;}
  int pollRead(uint8_t *p,int n){
    int avail=client->available();
    if(avail>0)return client->read(p,avail<n?avail:n);
    return client->connected()?0:-1;
  }
};
struct Clock128 {
  static uint32_t now(){return millis();}
  static void pause(){vTaskDelay(1);}
};
static Service128<Tap128<GameSocket,Clock128>> game;
static Frame128 frame;
static Speed128 speed;
static uint32_t lastByte;
static uint8_t output128[2*LIMIT128+2];
static void initPages(){
  if(!psramFound()){
#if defined(J3_RX)&&!defined(LINK_S3)
    game.memory=(uint8_t*)calloc(64,1024);  // no PSRAM on this board, leaves enough for WiFi
    if(game.memory)game.pages=256;
#endif
    return;
  }
#ifdef LINK_S3
  const unsigned most=7168;  // of 8 MB, the rest stays free for the system
#else
  const unsigned most=3072;
#endif
  for(unsigned kb=most;kb>=256;kb/=2){
    game.memory=(uint8_t*)ps_calloc(kb,1024);
    if(game.memory){game.pages=kb*4;break;}
  }
}
static void speedLoop(){
  if(!speed.tick(millis(),Serial.available()))return;
  game.baud=0;frame.active=0;
  Serial.updateBaudRate(speed.baud(0));
}
static bool binaryInput(uint8_t c,bool radio){
  if(frame.active && millis()-lastByte>1500)frame.active=0;
  if(!frame.active && c!=192)return false;
  lastByte=millis();
  if(push128(&frame,c)){
    game.wifi=radio&&WiFi.status()==WL_CONNECTED;
    unsigned n=game.reply(frame,output128);
    Serial.write(output128,n);
    if(speed.set(game.baud)){Serial.flush();Serial.updateBaudRate(speed.baud(speed.rate));}
    speed.good(millis());  // after the answer, OPEN can take three seconds
  }
  return true;
}
