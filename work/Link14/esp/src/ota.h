#pragma once
#include <esp_ota_ops.h>
#include <esp_http_server.h>
#include <esp_timer.h>
#include <atomic>
#ifndef CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE
#error Bootloader rollback required
#endif
extern "C" bool verifyRollbackLater(){return true;}
// Different pins, so the two boards must not accept each other's update.
#if defined(LINK_S3)
#define BOARD128 "ESP32-S3"
static const char marker[]="LINK128-S3-OTA-AB-v1:9a82b0";
#elif defined(J3_RX)
#define BOARD128 "ESP32 DevKit"
static const char marker[]="LINK128-DEV-OTA-AB-v1:9a82b0";
#else
#define BOARD128 "ESP32-CAM"
static const char marker[]="LINK128-CAM-OTA-AB-v1:9a82b0";
#endif
static httpd_handle_t web=nullptr;
static char code[25];
static uint32_t deadline,trialStart;
static bool trial=false;
static std::atomic<bool> rebootDue(false);
static bool beforeDeadline(){return (int32_t)(deadline-millis())>0;}
static void trialTimeout(void*){esp_restart();}
static esp_timer_handle_t timer;
static void checkBoot(){
  esp_ota_img_states_t state;
  if(esp_ota_get_state_partition(esp_ota_get_running_partition(),&state)==ESP_OK &&
     state==ESP_OTA_IMG_PENDING_VERIFY){
    trial=true;trialStart=millis();
    esp_timer_create_args_t args={};
    args.callback=trialTimeout;args.name="trial";
    if(esp_timer_create(&args,&timer)!=ESP_OK || esp_timer_start_once(timer,45000000)!=ESP_OK)esp_restart();
  }
}
static void confirmBoot(){
  if(!trial || millis()-trialStart<12000)return;
  bool ok=game.pages && game.memory && Serial && esp_ota_get_next_update_partition(nullptr);
  if(ok){
    volatile uint8_t *p=game.memory+game.pages*256u-1;
    uint8_t old=*p;*p=0x5a;ok=*p==0x5a;*p=0xa5;ok=ok&&*p==0xa5;*p=old;
  }
  if(!ok||esp_ota_mark_app_valid_cancel_rollback()!=ESP_OK){
    Serial.println("TRIAL FAILED");esp_ota_mark_app_invalid_rollback_and_reboot();esp_restart();
  }
  esp_timer_stop(timer);esp_timer_delete(timer);trial=false;Serial.println("OTA BOOT OK");
}
static esp_err_t page(httpd_req_t *r){
  httpd_resp_set_type(r,"text/html; charset=utf-8");
  httpd_resp_set_hdr(r,"Cache-Control","no-store");
  httpd_resp_set_hdr(r,"X-Frame-Options","DENY");
  return httpd_resp_sendstr(r,R"HTML(<!doctype html><html lang="de"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Link128 | Update</title>
<style>body{background:#0b1830;color:#e3eaf4;font:18px system-ui;max-width:32em;margin:8vh auto;padding:1em}h1,output{color:#65f3dc}input,button,output{display:block;font:inherit;padding:.6em;margin:.5em 0 1.4em;max-width:90%}button{background:#65f3dc;border:0;border-radius:.3em}</style>
<h1>Link128 · )HTML" BOARD128 R"HTML(</h1>
<p>Während des Updates die Stromversorgung angeschlossen lassen.</p>
<label>Einmalpasswort aus T80<input type=password id=pin autocomplete=off maxlength=24></label>
<label>Link128 App (.bin)<input type=file id=app accept=".bin"></label>
<button id=go>Update installieren</button><output id=msg></output>
<script>
const el=id=>document.getElementById(id);
el('go').onclick=async()=>{
 const file=el('app').files[0],pass=el('pin').value.trim().toUpperCase();
 if(!file||pass.length!==24){el('msg').textContent='Datei und Passwort prüfen.';return}
 el('go').disabled=true;el('msg').textContent='Übertragung läuft …';
 try{let res=await fetch('/install',{method:'POST',headers:{'X-Link128':pass},body:file});
 el('msg').textContent=await res.text();if(!res.ok)el('go').disabled=false}
 catch{el('msg').textContent='Verbindung beendet. Mit ATI am Gerät prüfen.'}
};
</script></html>)HTML");
}
static esp_err_t reject(httpd_req_t *r,const char *reason){
  httpd_resp_set_status(r,"400 Bad Request");httpd_resp_sendstr(r,reason);return ESP_FAIL;
}
static esp_err_t install(httpd_req_t *r){
  char key[25]={};
  if(rebootDue.load()||!beforeDeadline()||httpd_req_get_hdr_value_str(r,"X-Link128",key,sizeof key)!=ESP_OK||
     strcmp(key,code))return reject(r,"Passwort oder Zeitfenster prüfen.");
  auto dest=esp_ota_get_next_update_partition(nullptr);
  if(!dest||dest==esp_ota_get_running_partition()||r->content_len<4096||r->content_len>dest->size)
    return reject(r,"Unpassende Dateigröße.");
  esp_ota_handle_t h=0;
  size_t left=r->content_len,matched=0;
  bool found=false,started=false;
  static uint8_t chunk[2048];
  while(left){
    int n=httpd_req_recv(r,(char*)chunk,left<sizeof chunk?left:sizeof chunk);
    if(n<=0||!beforeDeadline()||(!started && chunk[0]!=0xe9)){
      if(started)esp_ota_abort(h);
      return reject(r,"Übertragung abgebrochen oder falscher Dateityp.");
    }
    if(!started){
      if(esp_ota_begin(dest,left,&h)!=ESP_OK)return reject(r,"Flash nicht bereit.");
      started=true;
    }
    for(int i=0;i<n&&!found;++i){
      if(chunk[i]==marker[matched])++matched;else matched=chunk[i]==marker[0]?1:0;
      found=matched==sizeof(marker)-1;
    }
    if(esp_ota_write(h,chunk,n)!=ESP_OK){esp_ota_abort(h);return reject(r,"Schreibfehler.");}
    left-=n;
  }
  if(!found){esp_ota_abort(h);return reject(r,"Keine Link128-OTA-App.");}
  if(esp_ota_end(h)!=ESP_OK||esp_ota_set_boot_partition(dest)!=ESP_OK)
    return reject(r,"Imageprüfung fehlgeschlagen.");
  esp_err_t result=httpd_resp_sendstr(r,"App geschrieben. Neustart abwarten, nach 15 Sekunden ATI prüfen.");
  rebootDue.store(true);return result;
}
static void stopWeb(){
  if(web){httpd_stop(web);web=nullptr;memset(code,0,sizeof code);Serial.println("OTA OFF");}
}
static void startWeb(){
  if(web||trial){Serial.println("BUSY");return;}
  if(WiFi.status()!=WL_CONNECTED){Serial.println("NO WIFI");return;}
  snprintf(code,sizeof code,"%08X%08X%08X",(unsigned)esp_random(),(unsigned)esp_random(),(unsigned)esp_random());
  deadline=millis()+300000;
  httpd_config_t config=HTTPD_DEFAULT_CONFIG();config.stack_size=8192;config.lru_purge_enable=true;
  httpd_uri_t home={"/",HTTP_GET,page,nullptr},post={"/install",HTTP_POST,install,nullptr};
  if(httpd_start(&web,&config)!=ESP_OK||httpd_register_uri_handler(web,&home)!=ESP_OK||
     httpd_register_uri_handler(web,&post)!=ESP_OK){stopWeb();Serial.println("OTA FAILED");return;}
  Serial.print("OTA 5 MIN  http://");Serial.println(WiFi.localIP());
  Serial.print("PASSWORD ");Serial.println(code);
}
static void otaLoop(){
  confirmBoot();
  if(web&&!beforeDeadline())stopWeb();
  if(rebootDue.load()){delay(900);esp_restart();}
}
