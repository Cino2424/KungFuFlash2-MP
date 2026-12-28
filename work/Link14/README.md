# Link128 1.5 · OTA und automatische WLAN-Anmeldung für ESP32-CAM

**Stand 27.12.2026:** 1.5 ist per OTA installiert. Die automatische Anmeldung nach Aus- und Einschalten und der Binärdienst mit REMOTE128 funktionieren am echten Gerät. Wiederanmeldung nach WLAN-Ausfall und Brownout-Pause sind nur auf dem Mac geprüft.

## Automatische WLAN-Anmeldung (neu in 1.5)

- AT+SAVE speichert das Netz, mit dem der ESP gerade nach AT+JOIN verbunden ist. Danach meldet er sich etwa drei Sekunden nach jedem Start selbst an und versucht es nach einem Ausfall alle 30 Sekunden erneut. Er gibt dabei nichts auf J3 aus.
- AT+FORGET löscht die gespeicherten Daten. AT+WIFI=0 schaltet das WLAN bis zum nächsten Start oder bis AT+WIFI=1 aus. ATI zeigt NETWORK: SAVED oder NOT SAVED, nie das Passwort.
- **Name und Passwort liegen unverschlüsselt im Flash des ESP.** Wer das Modul in die Hand bekommt, kann sie auslesen. Vor der Weitergabe AT+FORGET eingeben und für sicheres Löschen den Flash per USB vollständig löschen. Flash-Abbilder enthalten die Daten ebenfalls. Ohne AT+SAVE bleibt alles wie bisher nur im RAM.
- Nach einem Brownout wartet der ESP 60 Sekunden, damit eine zu schwache Versorgung keine schnelle Neustartschleife auslöst. Während eines OTA-Probelaufs und bei offener Update-Seite meldet er sich nicht an.
- Ein Update löscht die gespeicherten Daten nicht. Version 1.4 beachtet sie nicht.

Für den bereits auf dual.csv umgestellten ESP32-CAM am KFF2 mit T80. Nur die ESP-App wird per WLAN aktualisiert. C128-Programme und die KFF2-Firmware sind davon unabhängig.

## Höhere Baudrate (neu in 1.6)

Der Binärbefehl 9 mit 0, 1 oder 2 stellt J3 auf 115200, 230400 oder 460800 Baud. Der ESP antwortet noch mit der alten Rate und schaltet dann um. Nach drei Sekunden ohne gültiges Paket geht er auf 115200 zurück, das KFF2 (ab 2.T6) tut das bei Reset und Abbruch selbst. DevKit und S3 verzichten außerdem auf den WLAN-Schlafmodus, der jede Antwort verzögert. Der ESP32-CAM behält ihn wegen der schwachen Versorgung.

Stand 27.12.2026: 1.6 läuft auf dem HW-394 (nur der App-Bereich ab 0x10000 wurde per USB geschrieben, das WLAN blieb erhalten). Über USB geprüft: 230400 Baud mit 50 von 50 Paketen, Rückfall nach Stille, Ping im Mittel 17 ms. Bei 460800 kamen die Befehle an, den Antworten fehlte über den USB-Baustein aber der Anfang. An J3 laufen 460800 Baud am echten C128 fehlerfrei (46-mal 16 KB geschrieben und gelesen). 1.7 holt ganze Pakete auf einmal, damit das Lesen schneller wird. Sie läuft seit dem 27.12.2026 auf dem HW-394, wieder nur der App-Bereich per USB geschrieben, WLAN und Einstellungen unverändert. Gemessen am echten C128DCR (27.12.2026, KFF2 2.T7, ESP 1.7, 460800 Baud, Dienst auf dem Pi): 16 KB lesen 6,4 bis 6,5 KB/s, schreiben 11,0 bis 11,8 KB/s, 13 Durchgänge mit Rücklesen ohne Fehler. Mit 1.6 las der Pi 5,5 KB/s.

1.9 läuft seit dem 27.12.2026 abends auf dem HW-394, über WLAN aufgespielt (Platz app1, 1.7 bleibt in app0). Start, WLAN, REMOTE128 mit 460800 Baud und Vier gewinnt über die FujiNet-Befehle sind am echten C128 geprüft, die Verschlüsselung nicht. Den Rückfall nach einem Fehlstart hat noch niemand ausgelöst.

## Update über WLAN, ohne am C128 zu tippen

Voraussetzung: REMOTE128 läuft, am C128 steht READY, ab $2000 liegt nichts Wichtiges. `c128/atcmd.s` schickt `AT+OTA` an den ESP32 und legt die Antwort mit dem Einmalpasswort im Speicher ab, `tools/ota.py` prüft laufende Version, Adresse und Boardkennung und lädt die Datei hoch. REMOTE128 trennt sich dabei kurz.

1. `remote.py poke 2000 $(python3 tools/ota.py hex ota) 0`, dann `remote.py type 'sys8192{return}'`
2. 15 Sekunden warten, dann `remote.py peek 21fe 514 0 | python3 tools/ota.py lade <ESP-IP> <Datei> <laufende Version>`. Die Ausgabe von `peek` allein enthält das Passwort.
3. Nach 30 Sekunden dasselbe mit `hex ati` und `ota.py zeig`: neue Version, anderer Platz, `ACTIVE`.

`tests/atcmd.py` prüft das neben dem laufenden REMOTE128 in VICE, Textmodem und Update-Seite sind dort nachgebaut.

## Verschlüsselte Verbindung (neu in 1.8, nur gebaut)

Der Binärbefehl 10 (`SECURE128`) öffnet eine Verbindung wie Befehl 5, aber mit TLS 1.2. Nach Adresse und Port folgen 12 bis 16 Zeichen einer Einladung, aus ihr entsteht der Schlüssel (PBKDF2, 4096 Runden). Antwort 8 heißt: Die Gegenseite hat sie nicht anerkannt. Lesen, Schreiben und Schließen bleiben gleich. Ältere Firmware antwortet mit 1. Benutzt wird das von [GAME128](../Game128/README.md) für Gäste aus dem Internet.

Stand 27.12.2026: für ESP32-CAM, HW-394 und S3 gebaut, auf keinem Board gelaufen. Zu prüfen sind der freie Speicher auf dem HW-394 (TLS braucht etwa 40 KB, 64 KB gehen an die RAM-Seiten) und die Dauer der Anmeldung bei 80 MHz. Das Protokoll ist mit OpenSSL an Stelle des ESP32 geprüft.

## Netzwerkbefehle von FujiNet (neu in 1.9)

Neben den eigenen Paketen (Gerät $E7) beantwortet der ESP32 die Netzwerkbefehle von FujiNet für eine TCP-Verbindung. Programme mit fujinet-lib brauchen dann kein FujiNet-Gerät, nur eine C128-Fassung der Bibliothek für die Register des KFF2.

| Gerät | Befehl | Inhalt |
|---|---|---|
| $71 | `O` | zwei Bytes (Zugriff, Umwandlung, beide ohne Wirkung), dann `N:TCP://<Name oder IP>:<Port>/`, ohne Port gilt 23 |
| $71 | `S` | Antwort: wartende Bytes (2, höchstens 256), verbunden 0 oder 1, Fehlercode wie bei FujiNet (1 gut, 136 Ende, 165 Adresse, 200 abgelehnt, 203 kein WLAN, 207 nicht offen) |
| $71 | `R` | Anzahl (2), Antwort mit höchstens so vielen Bytes, abgelehnt, wenn nichts wartet |
| $71 | `W` | Anzahl (2), dann höchstens 264 Bytes |
| $71 | `C` | schließen |
| $70 | $FA | WLAN: 3 verbunden, 6 nicht |

Kopf mit sechs Bytes ohne Folgenummer, Antwort 6 (gut) oder 21 (abgelehnt). Vor ein Paket gehört nur ein $C0. Andere Befehle und die Geräte $72 bis $78 werden abgelehnt. Es gibt **eine** Verbindung für beide Befehlssätze, das letzte Öffnen gewinnt. Es fehlen HTTP und andere Protokolle, Umwandlung von Zeilenenden, Annehmen von Verbindungen und mehrere Kanäle. Pakete über 272 Bytes gehen verloren, eine Bibliothek muss längere Daten aufteilen.

Stand 27.12.2026: Hosttests mit dem Paketcode aus fujinet-firmware (`FUJI=...`), für ESP32-CAM, HW-394 und S3 gebaut, auf keinem Board gelaufen.

## Dateimanager auf dem ESP32 (neu in 2.0)

`http://<Adresse des ESP32>/` zeigt die Dateien auf der KFF2-Karte, auch ohne Raspberry Pi: Ordner, Hochladen, Herunterladen, Umbenennen, Kopieren, Verschieben, Löschen. Bildschirm, Tastatur, Debugger, U9, Laufwerk 11 und Programmstart gibt es nur bei [SDWeb](../SDWeb/README.md), das unverändert weiterläuft.

**Voraussetzung:** C128 an, REMOTE128 läuft, KFF2 ab 2.T6 im Modus F6. An REMOTE128.ROM und KFF2-Firmware ändert sich nichts. Während eines Spiels oder Anrufs geht es nicht, der ESP32 hat nur eine Verbindung.

- **Passwort:** Der erste Besucher legt es fest, also gleich nach dem Update selbst öffnen. Gespeichert wird nur eine Prüfsumme (PBKDF2). Nach fünf Fehlversuchen ist eine Minute Pause. Vergessen: `AT+WEBRESET`, danach wird es neu festgelegt. Die Seite ist unverschlüsselt, nimmt nur private Adressen an und gehört nie in eine Portfreigabe.
- **Neben dem Pi:** `esp/include/tap.h` schiebt eigene PEEK und POKE zwischen die Befehle des Pi und behält deren Antworten. Bildschirm, Tasten und Debugger des Pi laufen weiter. An die Karte darf immer nur einer. Überträgt der Pi, meldet die Seite das nach 12 Sekunden. Überträgt der ESP32, wartet der Pi bis 2,5 Sekunden und bekommt dann „C128 hat den Befehl abgelehnt“, der Auftrag dort lässt sich wiederholen.
- **Ohne Pi:** Ist der Dienst nicht erreichbar, antwortet der ESP32 dem C128 selbst, solange jemand die Seite benutzt und bis 90 Sekunden danach. Den Code von REMOTE128 merkt er sich unverschlüsselt im Flash, sobald der Dienst einmal verbunden war. Sonst trägt man ihn auf der Seite ein.
- **Tempo:** höchstens etwa 2,5 KB/s, gerechnet aus den Interrupts im Test. Ein D64 dürfte damit gut anderthalb Minuten brauchen, über den Pi sind es 28 Sekunden. Obergrenze 16 MB.
- **Stand 28.12.2026:** 2.0 läuft auf dem HW-394 (über WLAN aufgespielt, `ACTIVE`, 1.9 liegt im anderen Platz). Am echten C128DCR geprüft: Fernsteuerung und Kartenzugriff über den Pi, ein D64 (174848 Bytes) in 25 s hoch und in 38 s unverändert zurück. Die Seite hat der Nutzer dort ausprobiert: Hochladen, Umbenennen, Herunterladen und Löschen klappen. Nicht gemessen sind freier Speicher und Tempo, nicht geprüft Spiele und Anrufe unter 2.0 und der Betrieb ohne Pi.
- Ganze Ordner hochladen und ZIP gibt es hier nicht. Bricht eine Übertragung ab, bleibt die alte Datei, wie sie war.

Die Seite steht in `web/files.html` und wird beim Bauen gepackt (`tools/page.py`), die Aufrufe beschreibt `esp/include/files.h`.

```sh
KFF=<Quellbaum ab 2.T7, absoluter Pfad> sh ../SDWeb/tests/build.sh /tmp/sdweb-sim
python3 tests/files.py /tmp/sdweb-sim        # mit reu dahinter: REU an, mit 1, 2 oder 3 nur ein Teil
```

Stand 28.12.2026: für HW-394 (978 KB, 48 % des Platzes), S3 und ESP32-CAM gebaut, auf keinem Board gelaufen. Am Mac geprüft mit dem echten Code von REMOTE128 (nachgebildeter 6502), KFF2-Dateidienst, `remote.py` und SDWeb: alle Vorgänge, beide zugleich, Störungen auf J3, Turbomodus, ohne Dienst, REU an und aus. Die Seite lief dabei im Browser. Offen auf dem Gerät: freier Speicher (steht beim Zeigen auf „C128 verbunden“), Tempo, Nebeneinander mit Spielen und TLS.

## Update vom Mac aus

1. Versorgung sicherstellen. Bei wiederholten Brownouts kein Update über J3 versuchen. Die 3,3-V-Versorgung von J3 bleibt bei separater Stromversorgung unverbunden. Den USB-Programmieradapter für den späteren Notfall aufbewahren. 
2. Im T80-Terminal mit ATI die laufende Version und den Slot ablesen. AT+WIFI=1 und AT+JOIN=MeinWLAN eingeben, Passwort nach der Abfrage. Mit AT+IP die Verbindung prüfen. Nur im eigenen vertrauenswürdigen Heimnetz verwenden.
3. AT+OTA startet für fünf Minuten den Update-Modus. Die angezeigte HTTP-Adresse am Mac aufrufen. Das 24-stellige Einmalpasswort eintippen. AT+OTA=0 schließt den Server vorzeitig.
4. Eine vertrauenswürdige Link128-OTA-App für genau dieses Board auswählen und installieren. Die Datei bin/Link128-v1.5-OTA.bin enthält den Stand 1.5, bin/Link128-v1.4-OTA.bin den vorherigen. Sie ist kein vollständiges Flash-Image. Weder Bootloader noch Partitionstabelle noch ein Backup hochladen.
5. Die Stromversorgung bis mindestens 20 Sekunden nach dem Neustart angeschlossen lassen. Mit ATI prüfen, ob der andere Slot und ACTIVE erscheinen. Nach dem Update auf 1.5 das WLAN einmal mit AT+WIFI=1 und AT+JOIN verbinden, mit AT+IP prüfen und mit AT+SAVE speichern. Bei einem Fehler den Slot erneut prüfen, bevor du das Update wiederholst.

## Grenzen

Die App wird in den jeweils anderen Slot geschrieben. Beide Slots haben je 2031616 Byte. Während der ersten zwölf Sekunden eines OTA-Starts läuft die neue App zur Probe. Sie prüft UART-Initialisierung, reservierte PSRAM-Seiten, ein Testbyte und die alternative Partition. Erst danach bestätigt sie den Start. Ein Reset vor der Bestätigung löst beim folgenden Boot den Rückfall aus. Der Test prüft weder die WLAN-Anmeldung noch den C128. Ein späterer Ausfall nach Bestätigung wird nicht automatisch zurückgenommen. Jede künftige Version muss den Prüfmechanismus beibehalten.

Die Webseite nutzt HTTP im lokalen Netz. Das Passwort schützt den Upload, der Transport ist unverschlüsselt. Dateikennung und ESP-Imageprüfung ersetzen keine digitale Signatur. Keine Portweiterleitung einrichten. Für eine USB-Reparatur die Programmieranschlüsse erreichbar lassen. Das frühere SPIFFS-Layout wurde durch den zweiten App-Slot ersetzt.
## Erst am Mac

Im entpackten Ordner Link128 in zwei Terminalfenstern mit Python 3 starten. Im ersten Fenster läuft der Spielserver mit Bot.

```sh
python3 server/duell.py --bot
```

Im zweiten Fenster startet der Spieler.

```sh
python3 server/spieler.py
```

Mit 1, 2 oder 3 und Return spielst du drei Runden. Ohne --bot wartet der Server auf zwei Spieler. Ctrl-C beendet ihn. Für den C128 im selben Netz beim Server die eigene private IPv4-Adresse des Mac angeben, beispielsweise mit `python3 server/duell.py --bind 192.168.1.23 --bot`. Für Mac gegen C128 das --bot weglassen und `python3 server/spieler.py 192.168.1.23` starten. TCP-Port 6400, keine Verschlüsselung oder Anmeldung. Nur im vertrauenswürdigen LAN verwenden. Keine Portfreigabe einrichten.

## Am C128

- Die vorhandene KFF2-Firmware 2.T1 bleibt installiert. REU über F5 ausschalten, speichern und mit F6 in den C128-Modus. SLOW und BANK 15. PRINT PEEK(56840),PEEK(56841) ergibt im Leerlauf 84 und 96.
- Die beiden PRGs von einem für BASIC erreichbaren Laufwerk laden. bin/LINK128.d71 enthält beide Programme für ein 1571-Laufwerk oder einen passenden Emulator. Das Kopieren des Images auf die KFF2-SD allein stellt kein Laufwerk im T80-Modus bereit.
- Zuerst `DLOAD"LINK128",U8` und RUN mit ESP 1.4 und ausgeschaltetem WLAN. Der Test sendet alle 256 Bytewerte und überschreibt die letzte reservierte PSRAM-Seite mit einem Testmuster. Zwei OK-Meldungen und der Offline-Hinweis sind hier richtig.
- Dann `DLOAD"T80",U8` und RUN. AT muss OK liefern. AT+WIFI=1, dann AT+JOIN=MeinWLAN mit dem eigenen 2,4-GHz-Netznamen. Passwort erst bei KEY eingeben. Großschreibung beachten. AT+IP nach einigen Sekunden prüfen. Ohne AT+SAVE werden die Zugangsdaten bei Neustart erneut benötigt. Für ASCII-BBS gibt es ATDThost:port und für rohes TCP ATD=host:port. CTRL-X legt auf.
- Mit RUN/STOP aus T80 zurück zu BASIC. Ohne Reset LINK128 erneut laden und starten. Die IPv4 des Mac eingeben. DEL beginnt die Eingabe neu. 1 Stein, 2 Papier, 3 Schere. RUN/STOP bricht ab. Pro Runde maximal 90 Sekunden.

| Fehler | Bedeutung |
|---|---|
| 1 | Befehl oder Länge ungültig |
| 2 | PSRAM fehlt oder Seitenzahl ungültig |
| 3 | WLAN getrennt |
| 4 | TCP-Verbindung oder Senden fehlgeschlagen. Serveradresse, Port und Firewall prüfen |
| 5 | Gegenstelle hat geschlossen |
| 6 | Empfangsüberlauf, Paket- oder Datenfehler |
| 7 | Zeitüberschreitung. ESP-Version, Resetmeldungen und UART prüfen |
| 8 | Keine T80-Schnittstelle am KFF2 gefunden |

## Eigene Spiele

c128/link.h ist die cc65-Schnittstelle. link_init() liest link_pages und link_wifi. link_data ist ein gemeinsamer Puffer mit 256 Byte. link_put und link_get adressieren Seiten ab 0. Bei Neustart des ESP gehen alle Daten verloren. Die Firmware versucht 3072, 1536, 768 und 384 KiB in dieser Reihenfolge. Der Rest bleibt für System und weitere Funktionen frei. Das ist serieller Seitenspeicher, keine REU.

link_open(ip,port) öffnet eine IPv4-Verbindung. link_write(n) sendet 1 bis 256 Byte. link_read() wartet auf die ESP-Antwort und liefert in link_size die momentan vorliegenden Bytes, auch 0. TCP erhält keine Paketgrenzen. link_close() und link_end() beenden die Sitzung. Rückgabewert 0 bedeutet Erfolg. Das Spiel überträgt pro Runde ein Byte je Richtung mit den Werten 1 bis 3.

Die serielle Übertragung nutzt das Paketformat von [FujiBus](https://github.com/FujiNetWIFI/fujinet-firmware) mit SLIP und eigenen Befehlen auf 0xE7. Kein vollständiges FujiNet-Gerät. Kein UDP, keine Lobby und kein öffentlicher Server.

## Bauen und prüfen

- C128 mit cc65 und VICE über `sh build.sh`. ESP mit PlatformIO über `pio run -d esp`. Die neue App steht danach unter esp/.pio/build/esp32cam/firmware.bin.
- `sh tests/run.sh` benötigt cc65, sim65, C/C++, Python 3 und lokale TCP-Sockets. Optional mit FUJI=/Pfad/zum/fujinet-firmware den Referenzvergleich einschalten. Geprüfter Commit f09ebecd9177a9b88284959e8fde8ac20086e005.
- Automatische Anmeldung, Wiederholung, Brownout-Pause und OTA-Sperre prüft tests/join.cpp ohne Hardware. Mit 1.4 getestet wurden 266 Referenzpakete und 266 beschädigte Varianten, der 6502-Codec, simulierte KFF-Register mit 3 MiB Test-RAM, drei Runden über lokale TCP-Sockets und der Mac-Spieler mit und ohne Bot. Beide PRGs wurden aus dem D71 zurückgelesen und verglichen. VICE zeigt ohne KFF2 die erwartete Fehlermeldung. Am ESP32-CAM über USB waren Echo, sechs verteilte PSRAM-Seiten, WLAN und ein OTA-Upload derselben App über HTTP erfolgreich. Der ESP wechselte von app0 über app1 TRIAL zu app1 ACTIVE und beantwortete das Echo erneut. Der Upload wurde per HTTP-Client geprüft. Bei ungültigen Uploads kann die Verbindung vor der Fehlermeldung schließen. Der automatische Rückfall wurde nicht durch einen Fehlstart getestet. Das Timing am echten KFF2 und die Versorgung im eingebauten Zustand bleiben zu prüfen.

## ESP32 DevKit V1 statt ESP32-CAM

`pio run -d esp -e devkit` baut dieselbe Firmware für ein ESP32 DevKit V1 mit ESP32-WROOM-32 und 4 MB Flash. Am 27.12.2026 auf einem HW-394 installiert: Start, WLAN mit automatischer Anmeldung und REMOTE128 über J3 am echten C128 geprüft (286 Sekunden, 41-mal 8 KB gelesen und 41-mal 1 KB geschrieben, ohne Fehler). OTA auf diesem Board: am selben Abend von 1.7 auf 1.9 gelungen.

| J3 am KFF2 | DevKit V1 |
|---|---|
| Pin 1, GND | GND |
| Pin 7, Aufdruck RX (KFF2 sendet) | D16, auf anderen Platinen RX2 (GPIO16) |
| Pin 2, Aufdruck TX (KFF2 empfängt) | D17, auf anderen Platinen TX2 (GPIO17) |

- Versorgung: geregelte 3,3 V an 3V3 **oder** 5 V an VIN, dazu GND. Nie beide zugleich und nie zusammen mit USB. 5 V an 3V3 zerstören das Board.
- J3 führt laut Schaltplan 3,3 V an Pin 4 und 8. Sie kommen vom selben AMS1117-3.3, der auch STM32 und SD-Karte versorgt. Ob das für die Stromspitzen des ESP32 im WLAN reicht, ist nicht gemessen. Benutzt wird ein USB-Ladegerät am DevKit, die 3,3 V von J3 bleiben ab.
- RX0 und TX0 bleiben frei, weil dort der USB-Baustein des DevKit sendet. Beim Start erscheint ein Bericht über USB, danach läuft die Schnittstelle nur noch über D16 und D17.
- Ohne PSRAM stehen 64 KB statt 3 MB als Seitenspeicher für PUT und GET bereit. REMOTE128, Textmodem, WLAN und OTA brauchen kein PSRAM.
- Die Updates für beide Boards sind getrennt gekennzeichnet, das OTA-Formular lehnt die Datei des anderen Boards ab.
- Ein neues Board braucht die erste Installation per USB: `pio run -d esp -e devkit -t upload --upload-port <Port>`.
- WLAN am Mac eintragen: Board per USB anstecken und `~/.platformio/penv/bin/python wlan.py` starten. Das Programm meldet sich in den ersten zwei Sekunden nach dem Reset mit CR, dann bleiben die Befehle bis zum nächsten Reset auf USB.

## ESP32-S3 N16R8

Die Umgebung `s3` in `esp/platformio.ini` ist für ein ESP32-S3 mit 16 MB Flash und 8 MB PSRAM (44 Pins) vorbereitet und am 27.12.2026 gebaut (`pio run -d esp -e s3`), aber auf keinem Board geprüft.

- J3 Pin 1 an GND, Pin 7 an GPIO16, Pin 2 an GPIO17, wie beim DevKit V1. GPIO26 bis 37 gehören Flash und PSRAM und bleiben frei.
- 7 MB des PSRAM sind als Seitenspeicher vorgesehen. `s3.csv` hat zwei App-Slots zu je 3 MB und einen Bereich `store` für später.
