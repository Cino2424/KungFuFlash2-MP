#pragma once
#include "files.h"
#include "page128.h"      // made from web/files.html by tools/page.py
#include <esp_http_server.h>
#include <Preferences.h>
#include <lwip/sockets.h>
#include <mbedtls/pkcs5.h>
#include <mbedtls/md.h>
// The file manager on port 80. Runs in the task of the web server, the loop only serves J3.
struct Kdf128 {
  static const char *version(){return VERSION128;}
  static void sleep(uint32_t ms){vTaskDelay(pdMS_TO_TICKS(ms));}
  static uint32_t random(){return esp_random();}
  static uint32_t heap(){return ESP.getFreeHeap();}
  static uint32_t least(){return ESP.getMinFreeHeap();}
  static bool hash(const char *text,const uint8_t *salt,uint8_t *out){
    mbedtls_md_context_t c;mbedtls_md_init(&c);
    bool ok=!mbedtls_md_setup(&c,mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),1)&&
      !mbedtls_pkcs5_pbkdf2_hmac(&c,(const uint8_t*)text,strlen(text),salt,16,4096,32,out);
    mbedtls_md_free(&c);return ok;
  }
  static bool load(uint8_t *b){
    Preferences p;if(!p.begin("files128",true))return false;
    bool ok=p.getBytes("secret",b,48)==48;p.end();return ok;
  }
  static bool save(const uint8_t *b){
    Preferences p;if(!p.begin("files128",false))return false;
    bool ok=p.putBytes("secret",b,48)==48;p.end();return ok;
  }
};
struct Os128:Clock128,Kdf128 {};
typedef Files128<Tap128<GameSocket,Clock128>,Os128> Files;
static Files files(game.socket,page128,sizeof page128);

struct EspRequest {
  httpd_req_t *q;char uri[64];unsigned left;
  explicit EspRequest(httpd_req_t *r):q(r),left(r->content_len){
    unsigned n=strcspn(r->uri,"?");if(n>=sizeof uri)n=0;
    memcpy(uri,r->uri,n);uri[n]=0;
  }
  bool post(){return q->method==HTTP_POST;}
  const char *path(){return uri;}
  bool query(char *b,unsigned n){return httpd_req_get_url_query_str(q,b,n)==ESP_OK;}
  bool header(const char *name,char *b,unsigned n){return httpd_req_get_hdr_value_str(q,name,b,n)==ESP_OK;}
  unsigned length(){return q->content_len;}
  int recv(uint8_t *b,unsigned n){
    if(!left)return 0;
    int k=httpd_req_recv(q,(char*)b,n<left?n:left);
    if(k>0)left-=k;
    return k;
  }
  void begin(int code,const char *type,const char *cookie,bool zipped=false){
    httpd_resp_set_status(q,code==200?"200 OK":code==400?"400 Bad Request":code==401?"401 Unauthorized":code==403?"403 Forbidden":
      code==404?"404 Not Found":code==409?"409 Conflict":code==429?"429 Too Many Requests":code==503?"503 Service Unavailable":"500 Internal Server Error");
    httpd_resp_set_type(q,type);
    httpd_resp_set_hdr(q,"Cache-Control","no-store");httpd_resp_set_hdr(q,"X-Frame-Options","DENY");
    httpd_resp_set_hdr(q,"X-Content-Type-Options","nosniff");
    httpd_resp_set_hdr(q,"Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src data:");
    if(zipped)httpd_resp_set_hdr(q,"Content-Encoding","gzip");
    if(cookie)httpd_resp_set_hdr(q,"Set-Cookie",cookie);   // stays valid, end() comes in the same call
  }
  bool send(const void *b,unsigned n){return !n||httpd_resp_send_chunk(q,(const char*)b,n)==ESP_OK;}
  void end(){httpd_resp_send_chunk(q,nullptr,0);}
  bool local(char *b,unsigned n){
    if(WiFi.status()!=WL_CONNECTED)return false;
    IPAddress a=WiFi.localIP();snprintf(b,n,"%u.%u.%u.%u",a[0],a[1],a[2],a[3]);return true;
  }
  bool peer(uint8_t *ip){
    sockaddr_storage a;socklen_t n=sizeof a;
    if(getpeername(httpd_req_to_sockfd(q),(sockaddr*)&a,&n))return false;
    if(a.ss_family==AF_INET)memcpy(ip,&((sockaddr_in*)&a)->sin_addr,4);
#if LWIP_IPV6
    else if(a.ss_family==AF_INET6)memcpy(ip,(uint8_t*)&((sockaddr_in6*)&a)->sin6_addr+12,4);   // ::ffff:1.2.3.4
#endif
    else return false;
    return true;
  }
};
static httpd_handle_t filesWeb=nullptr;
static esp_err_t filesHandler(httpd_req_t *r){
  EspRequest q(r);
  return files.handle(q)&&!q.left?ESP_OK:ESP_FAIL;      // ESP_FAIL closes the connection
}
// Called by the loop, which a request may be waiting for. It gives up then.
static void filesStop(){
  if(!filesWeb)return;
  game.socket.closing=true;httpd_stop(filesWeb);filesWeb=nullptr;game.socket.closing=false;
}
// Port 80 belongs to the update page while that is open.
static void filesLoop(bool wanted){
  static uint32_t next=0;
  if(game.socket.news.exchange(false)){
    // The code of REMOTE128, so the card can also be reached while the service is off
    Preferences p;
    if(p.begin("files128",false)){p.putBytes("token",game.socket.token,8);p.putBytes("target",game.socket.target,6);p.end();}
  }
  if(!wanted||WiFi.status()!=WL_CONNECTED||filesWeb||(int32_t)(millis()-next)<0)return;
  next=millis()+5000;
  httpd_config_t c=HTTPD_DEFAULT_CONFIG();
  c.stack_size=8192;c.max_open_sockets=4;c.lru_purge_enable=true;c.uri_match_fn=httpd_uri_match_wildcard;c.max_resp_headers=8;
  httpd_uri_t get={"/*",HTTP_GET,filesHandler,nullptr},post={"/*",HTTP_POST,filesHandler,nullptr};
  if(httpd_start(&filesWeb,&c)!=ESP_OK){filesWeb=nullptr;return;}
  if(httpd_register_uri_handler(filesWeb,&get)!=ESP_OK||httpd_register_uri_handler(filesWeb,&post)!=ESP_OK)filesStop();
}
static void filesInit(){
  files.start();
  Preferences p;char t[8];uint8_t to[6];
  if(!p.begin("files128",true))return;
  if(p.getBytes("token",t,8)==8)game.socket.remember(t,p.getBytes("target",to,6)==6?to:nullptr);
  p.end();
}
static bool filesReset(){
  Preferences p;if(!p.begin("files128",false))return false;
  bool ok=!p.isKey("secret")||p.remove("secret");p.end();
  if(ok)files.forget=true;
  return ok;
}
