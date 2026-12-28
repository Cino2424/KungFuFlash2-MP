// T80 v2.0. ESP32 UART0 to J3, ASCII commands. HTTP only on explicit request.
#include <Arduino.h>
#include <WiFi.h>
#include <esp_wifi.h>
#include <esp_system.h>
#define VERSION128 "2.0"
#include "bridge.h"
#include "ota.h"
#include "web.h"
#include "autojoin.h"
#include <Preferences.h>
bool radioOn=false;
AutoJoin autojoin;
// Modem sleep delays every packet to this side by up to a beacon interval, about 80 ms.
// Only the ESP32-CAM needs it, its supply was too weak without.
#ifdef J3_RX
#define SLEEP128 WIFI_PS_NONE
#else
#define SLEEP128 WIFI_PS_MIN_MODEM
#endif
// Credentials in NVS are not encrypted. Only written by AT+SAVE, erased by AT+FORGET.
String ssid,pass;
bool saved=false;
bool loadNetwork(){
  Preferences p;
  if(!p.begin("link128",true))return false;
  String name=p.getString("ssid",""),key=p.getString("key","");
  p.end();
  if(!name.length())return false;
  ssid=name;pass=key;return true;
}
bool saveNetwork(){
  Preferences p;
  if(!p.begin("link128",false))return false;
  p.clear();p.putString("key",pass);p.putString("ssid",ssid);
  bool ok=p.getString("ssid","")==ssid&&p.getString("key","")==pass;
  if(!ok)p.clear();
  p.end();return ok;
}
bool forgetNetwork(){
  Preferences p;
  if(!p.begin("link128",false))return false;
  bool ok=p.clear();p.end();return ok;
}
void report(){
  Serial.print("T80 " VERSION128 " LOW POWER / J3 115200 / CPU ");
  Serial.print((int)getCpuFrequencyMhz());
  Serial.print(" MHz / WIFI ");Serial.println(radioOn?"ON":"OFF");
  Serial.print("SLOT ");Serial.print(esp_ota_get_running_partition()->label);
  Serial.println(trial?" TRIAL":" ACTIVE");
  Serial.print("PSRAM BYTES ");Serial.println(ESP.getPsramSize());
  Serial.print("RAM PAGES: "); Serial.println(game.pages);
  Serial.print("NETWORK: ");Serial.println(saved?"SAVED":"NOT SAVED");
  Serial.print("RESET: ");
  switch(esp_reset_reason()){
    case ESP_RST_BROWNOUT:Serial.println("BROWNOUT");break;
    case ESP_RST_POWERON:Serial.println("POWER ON");break;
    case ESP_RST_SW:Serial.println("SOFTWARE");break;
    default:Serial.println((int)esp_reset_reason());
  }
}
// No output here: joining at boot must not disturb whoever is using J3.
bool startRadio(){
  if(!WiFi.mode(WIFI_STA))return false;
  if(esp_wifi_set_max_tx_power(34)!=ESP_OK || esp_wifi_set_ps(SLEEP128)!=ESP_OK){
    WiFi.mode(WIFI_OFF);return false;
  }
  return radioOn=true;
}
void joinLoop(){
  bool busy=trial||web||rebootDue.load();
  auto action=autojoin.tick(millis(),radioOn,radioOn&&WiFi.status()==WL_CONNECTED,busy);
  if(action==AutoJoin::NONE)return;
  if(action==AutoJoin::START&&!startRadio())return;
  WiFi.disconnect();WiFi.begin(ssid.c_str(),pass.c_str());
}
void radio(bool enable){
  if(!enable)autojoin.off();
  if(enable==radioOn){Serial.println(enable?"WIFI ON":"WIFI OFF");return;}
  if(!enable){
    filesStop();
    game.socket.stop();
    WiFi.disconnect();
    if(!WiFi.mode(WIFI_OFF)){Serial.println("OFF FAILED");return;}
    radioOn=false;Serial.println("WIFI OFF");return;
  }
  Serial.println("WIFI START");Serial.flush();
  if(!startRadio()){Serial.println("START FAILED");return;}
  if(saved&&loadNetwork()){
    WiFi.begin(ssid.c_str(),pass.c_str());autojoin.joined(millis());
    Serial.println("JOINING SAVED NETWORK");
  }
  Serial.println("WIFI ON / POWER LIMIT 8.5 DBM");
}
WiFiClient peer;
String line;
bool online=false,secret=false,telnet=false;
uint8_t state=0,verb=0;
uint32_t due=0;
void hang(){
  peer.stop(); online=false; secret=false; line=""; state=0;
  Serial.println("\r\nNO CARRIER");
}
void dial(String target){
  int i=target.lastIndexOf(':');
  if(i<1){Serial.println("USE HOST:PORT");return;}
  String port=target.substring(i+1);
  long p=port.toInt();
  if(p<1||p>65535||String(p)!=port){Serial.println("BAD PORT");return;}
  if(!radioOn||WiFi.status()!=WL_CONNECTED){Serial.println("NO WIFI");return;}
  Serial.println("DIALING");
  online=peer.connect(target.substring(0,i).c_str(),(uint16_t)p,5000);
  state=0;
  Serial.println(online?"CONNECT":"NO CARRIER");
}
void command(String s){
  String key=s;key.toUpperCase();
  if(secret){
    secret=false;
    if(s.length()>63 || (s.length() && s.length()<8)){Serial.println("BAD KEY LENGTH");return;}
    pass=s;WiFi.disconnect();WiFi.begin(ssid.c_str(),pass.c_str());autojoin.joined(millis());
    Serial.println("JOINING - CHECK AT+IP");return;
  }
  if(key=="AT")Serial.println("OK");
  else if(key=="ATI")report();
  else if(key=="AT+OTA"){filesStop();startWeb();}
  else if(key=="AT+OTA=0")stopWeb();
  else if(web)Serial.println("OTA ACTIVE / AT+OTA=0");
  else if(key=="AT+WIFI=1")radio(true);
  else if(key=="AT+WIFI=0")radio(false);
  else if(key=="AT+WEBRESET")Serial.println(filesReset()?"WEB PASSWORD CLEARED":"FAILED");
  else if(key=="AT+WIFI?")Serial.println(radioOn?"WIFI ON":"WIFI OFF");
  else if(key=="AT+IP"){
    if(radioOn&&WiFi.status()==WL_CONNECTED)Serial.println(WiFi.localIP());
    else Serial.println("NO WIFI");
  }
  else if(key.startsWith("AT+JOIN=")&&s.length()>8&&s.length()<=40){
    if(!radioOn){Serial.println("FIRST AT+WIFI=1");return;}
    autojoin.off();ssid=s.substring(8); secret=true; Serial.print("KEY (AT+SAVE KEEPS IT): ");
  }
  else if(key=="AT+SAVE"){
    if(!radioOn||WiFi.status()!=WL_CONNECTED||WiFi.SSID()!=ssid)Serial.println("FIRST JOIN, THEN SAVE");
    else if((saved=saveNetwork()))Serial.println("NETWORK SAVED (NOT ENCRYPTED)");
    else Serial.println("SAVE FAILED");
  }
  else if(key=="AT+FORGET"){
    if(forgetNetwork()){saved=false;Serial.println("NETWORK FORGOTTEN / STILL ON UNTIL AT+WIFI=0");}
    else Serial.println("FORGET FAILED");
  }
  else if(key.startsWith("ATDT")||key.startsWith("ATD=")){
    telnet=key[3]=='T';dial(s.substring(4));
  }
  else if(key=="ATH")hang();
  else if(key=="AT?")Serial.println("AT  ATI  AT+OTA  AT+OTA=0  AT+WEBRESET  AT+WIFI?  AT+WIFI=1  AT+WIFI=0  AT+JOIN=ssid  AT+SAVE  AT+FORGET  AT+IP  ATDThost:port (TELNET)  ATD=host:port (RAW)");
  else if(s.length())Serial.println("ERROR / AT?");
}
// Minimal NVT negotiation: decline options and skip subnegotiation.
void receiveByte(uint8_t b){
  if(telnet){
    if(state==1){
      state=0;
      if(b==250)state=3;
      else if(b>=251&&b<=254){verb=b;state=2;}
      return;
    }
    if(state==2){
      if(verb==251||verb==253){
        uint8_t reply[]={255,(uint8_t)(verb==251?254:252),b};peer.write(reply,3);
      }
      state=0;return;
    }
    if(state==3){if(b==255)state=4;return;}
    if(state==4){state=b==240?0:3;return;}
    if(b==255){state=1;return;}
  }
  if(b>0&&b<128)Serial.write(b);
}
void setup(){
  Serial.setRxBufferSize(2048);
  Serial.begin(115200);
  checkBoot();
  initPages();
  WiFi.persistent(false);
  saved=loadNetwork();
  filesInit();
  autojoin.boot(millis(),saved,esp_reset_reason()==ESP_RST_BROWNOUT);
  report();
#ifdef J3_RX
  // The report above went to USB. A CR within two seconds keeps the commands on
  // USB until the next reset (WiFi setup), otherwise UART0 moves to the J3 pins.
  bool usb=false;
  for(uint32_t start=millis();!usb&&millis()-start<2000;delay(2))usb=Serial.available()&&Serial.read()==13;
  if(usb)Serial.println("USB SETUP / RESET FOR J3");
  else{Serial.flush();Serial.begin(115200,SERIAL_8N1,J3_RX,J3_TX);}
#endif
  line.reserve(129);
}
void loop(){
  otaLoop();
  joinLoop();
  filesLoop(!trial&&!web&&!rebootDue.load());
  speedLoop();
  if(Serial.available()){
    uint8_t c=Serial.read();
    if(!online && !secret && !line.length() && binaryInput(c,radioOn)){
      // The rest of the frame at once. One byte per loop() is too slow for 460800 baud.
      while(frame.active&&Serial.available())binaryInput(Serial.read(),radioOn);
      return;
    }
    if(speed.rate)return;  // noise, the other side is back at 115200
    if(c==29){hang();return;}
    if(online){
      peer.write(c); if(c==13&&telnet)peer.write((uint8_t)10);
    }else if(c==13){
      Serial.println();command(line);line="";
    }else if(c==8||c==127){
      if(line.length()){line.remove(line.length()-1);if(!secret)Serial.print("\b \b");}
    }else if(c>=32&&c<=126&&line.length()<128){
      line+=(char)c;if(!secret)Serial.write(c);
    }
  }
  if(online){
    if(peer.available()){
      if((int32_t)(millis()-due)>=0){receiveByte(peer.read());due=millis()+10;}
    }else if(!peer.connected())hang();
  }
  delay(1);
}
