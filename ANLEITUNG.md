# Kung Fu Flash 2 MP · Anleitung

> **Stand 28.12.2026.** Was noch nicht am Gerät geprüft ist, steht unter [Was geprüft ist](#was-geprüft-ist).

Kung Fu Flash 2 MP verbindet einen Commodore 128 über ein Kung Fu Flash 2 und einen kleinen ESP32 mit dem Heimnetz. Danach kannst du

- Dateien im Browser auf die SD-Karte im KFF2 legen, ohne sie herauszunehmen,
- den Textbildschirm des C128 im Browser sehen und dort tippen,
- C128-Programme direkt aus dem KFF2-Menü oder von der Webseite starten,
- Programme anhalten, schrittweise ausführen und den Speicher ansehen,
- einen Ordner deines Rechners als Laufwerk 11 benutzen,
- Mailboxen (BBS) mit 80 Zeichen und ANSI-Farben anrufen,
- **eigene Spiele mehrspielerfähig machen** und über den mitgelieferten Spielserver spielen. Fertige Spiele sind nicht enthalten.

**Das ist eine inoffizielle Erweiterung und kein Teil von Kung Fu Flash 2.** Fragen dazu gehören nicht an die Entwickler des Originals. Worauf das Projekt aufbaut, steht [am Ende](#worauf-das-projekt-aufbaut).

**Alles auf eigene Gefahr.** Du änderst die Firmware deines Moduls und verbindest eigene Elektronik damit. Aufgebaut wurde das bisher an genau **einem** Gerät: C128DCR (PAL), ein KFF2, ein ESP32 DevKit. Was dort geprüft ist und was nicht, steht unter [Was geprüft ist](#was-geprüft-ist).

## Inhalt

1. [So hängt alles zusammen](#1-so-hängt-alles-zusammen)
2. [Was du brauchst](#2-was-du-brauchst)
3. [KFF2 vorbereiten](#3-kff2-vorbereiten)
4. [ESP32 vorbereiten](#4-esp32-vorbereiten)
5. [Dienste einrichten](#5-dienste-einrichten)
6. [Einstellungen: C128.TXT](#6-einstellungen-c128txt)
7. [Verkabeln](#7-verkabeln)
8. [Erster Start](#8-erster-start)
9. [Webseite](#9-webseite)
10. [Dateimanager auf dem ESP32](#10-dateimanager-auf-dem-esp32)
11. [Programme starten](#11-programme-starten)
12. [Fernsteuerung aus der Befehlszeile](#12-fernsteuerung-aus-der-befehlszeile)
13. [Netzlaufwerk 11](#13-netzlaufwerk-11)
14. [BBS-Terminal](#14-bbs-terminal)
15. [Spielserver](#15-spielserver)
16. [Eigenes Spiel auf Mehrspieler umbauen](#16-eigenes-spiel-auf-mehrspieler-umbauen)
17. [Fehlersuche](#17-fehlersuche)
18. [Aktualisieren und zurückbauen](#18-aktualisieren-und-zurückbauen)
19. [Sicherheit](#19-sicherheit)

## 1. So hängt alles zusammen

```
Browser  ──  Rechner mit den Diensten  ──  WLAN  ──  ESP32  ──  J3 am KFF2  ──  C128
             (Mac, Raspberry Pi, Windows)                       SD-Karte
```

| Teil | Aufgabe |
|---|---|
| KFF2 mit geänderter Firmware | Verbindet C128, SD-Karte und ESP32 |
| ESP32 | Bringt das KFF2 ins WLAN, hat einen eigenen kleinen Dateimanager |
| REMOTE128 | Kleines Programm im C128. Startet beim Einschalten von der SD-Karte und läuft neben BASIC |
| Dienste | Programme auf deinem Rechner: Fernsteuerung, Webseite, Netzlaufwerk, Spielserver |

Der C128 ruft deinen Rechner an, nicht umgekehrt. Dessen Adresse steht in einer Textdatei auf der SD-Karte.

## 2. Was du brauchst

- **C128 oder C128D/DCR.** Ein 80-Zeichen-Bildschirm (RGBI) ist sehr zu empfehlen, Terminal und Dateibrowser erscheinen nur dort.
- **Kung Fu Flash 2** mit microSD-Karte. Das erste Kung Fu Flash geht nicht.
- **ESP32 DevKit V1** mit ESP32-WROOM-32 und 4 MB Flash (Aufdruck zum Beispiel HW-394). Für ein ESP32-S3 N16R8 ist die Firmware vorbereitet, sie lief aber noch auf keinem Board.
- **USB-Netzteil** für den ESP32, 5 V, stabil. Dazu drei kurze Leitungen.
- **WLAN mit 2,4 GHz.** 5 GHz kann der ESP32 nicht.
- **Einen Rechner für die Dienste:** im selben Heimnetz wie der ESP32.

| Rechner | nötig |
|---|---|
| Raspberry Pi, kann immer laufen | Raspberry Pi OS oder Debian mit systemd, Python ist dabei |
| Mac | Python ab 3.9 von [python.org](https://www.python.org/downloads/), Homebrew oder aus den Xcode-Befehlszeilenwerkzeugen |
| Windows 10 oder 11 | [Python](https://www.python.org/downloads/) ab 3.9. **Noch auf keinem echten PC geprüft** |

**Was im Paket liegt**

| Ordner | Inhalt |
|---|---|
| `karte/` | Dateien für die SD-Karte |
| `kff2/` | Firmware 2.T8 für das KFF2 und die Änderungen als Patches |
| `esp32/` | Firmware 2.0 für das DevKit |
| `work/` | Dienste und Quelltext, in `work/Game128/sdk/` der Baukasten für eigene Spiele |

Befehle in dieser Anleitung gibst du im Terminal ein, ausgehend vom ausgepackten Paket. Unter Windows schreibst du `py -3` statt `python3`.

**Entpacke das Paket an einen festen Platz,** am besten direkt in deinen Benutzerordner. Auf dem Mac nicht in Schreibtisch, Dokumente oder Downloads, sonst geht der Autostart nicht.

## 3. KFF2 vorbereiten

1. **Sichern.** Kopiere die ganze SD-Karte auf deinen Rechner. Lege die Firmware-Datei deiner jetzigen KFF2-Version bereit, damit du zurückkannst.
2. **Kopieren.** Den Inhalt von `karte/` in den Hauptordner der SD-Karte, dazu `kff2/KungFuFlash_v2.T8.upd`. Im Hauptordner liegen danach `REMOTE128.ROM` und `START128.prg`, die übrigen Programme im Ordner `C128`.
3. **Einspielen.** Karte ins KFF2, C128 einschalten, das KFF2-Menü mit der Menütaste öffnen, `KungFuFlash_v2.T8.upd` auswählen und bestätigen. **Nicht ausschalten**, bis das Menü wieder da ist.

Firmware 2.T8 und die mitgelieferte `REMOTE128.ROM` gehören zusammen. Mit nur einer davon startet der C128 zwar, C128-Programme aber nicht aus dem Menü.

**Wenn das Menü danach nicht mehr kommt:** Die Anleitung von Kung Fu Flash 2 beschreibt einen Notweg über USB mit einem Jumper an J1. Er wurde hier nie gebraucht und nicht ausprobiert.

## 4. ESP32 vorbereiten

Der ESP32 hängt dabei nur per USB am Rechner, **noch nicht am KFF2**.

1. Werkzeuge installieren:

```sh
python3 -m pip install esptool pyserial
```

2. Im Ordner `esp32` die Firmware aufspielen.

```sh
python3 -m esptool --chip esp32 --baud 460800 write_flash 0x1000 bootloader.bin 0x8000 partitions.bin 0xe000 boot_app0.bin 0x10000 Link128-v2.0-HW394-OTA.bin
```

3. Im Ordner `work/Link14` das WLAN eintragen:

```sh
python3 wlan.py
```

Das Programm fragt nach Name und Passwort, meldet den ESP32 an und zeigt am Ende seine Adresse, zum Beispiel `192.168.0.20`. **Schreib sie auf.** Name und Passwort dürfen keine Umlaute enthalten. Findet es das Board nicht, hilft `--port <Anschluss>`.

4. **Feste Adressen vergeben.** Stell im Router ein, dass der ESP32 und der Rechner mit den Diensten immer dieselbe Adresse bekommen. Sonst findet der C128 nach einiger Zeit niemanden mehr.

Das WLAN-Passwort liegt danach unverschlüsselt im ESP32. Lösche das Board, bevor du es weitergibst.

## 5. Dienste einrichten

Ein Programm richtet Fernsteuerung, Webseite, Netzlaufwerk 11 und Spielserver ein. Es liegt in `work/Dienste/`. Du brauchst dafür die Adresse des ESP32 aus Schritt 4. Es darf immer nur **ein** Rechner die Dienste für einen C128 übernehmen.

### 1. Starten

- **Windows:** `Windows.bat` doppelt anklicken. Warnt Windows vor dem unbekannten Programm: **Weitere Informationen**, dann **Trotzdem ausführen**.
- **Mac:** `Mac.command` doppelt anklicken. Blockiert macOS die Datei, im Terminal `sh ` tippen (mit Leerzeichen), die Datei ins Fenster ziehen und RETURN drücken.
- **Raspberry Pi:** im Ordner `work/Dienste`

```sh
sh RaspberryPi.sh
```

### 2. Fragen beantworten

Beim ersten Mal fragt das Programm nach

1. der Adresse des ESP32,
2. dem Ordner für Laufwerk 11, Vorschlag ist `C128-Netz` im Benutzerordner,
3. dem Spielserver, ja oder nein.

Es würfelt einen eigenen Code und legt die Datei `C128.TXT` an. Auf dem Raspberry Pi legst du am Ende noch das Passwort der Webseite fest.

### 3. C128.TXT auf die Karte

**Kopiere `C128.TXT` in den Hauptordner der SD-Karte**, neben `REMOTE128.ROM`. Wo die Datei liegt, zeigt das Programm an.

### 4. Firewall

- **Windows:** Die Frage der Firewall für **private** Netzwerke erlauben, für öffentliche nicht. Dein WLAN muss in Windows als privates Netzwerk eingestellt sein.
- **Mac:** Eingehende Verbindungen für Python erlauben, falls macOS fragt.

Ohne diese Erlaubnis erreicht der C128 den Rechner nicht.

### Webseite

| Rechner | Adresse |
|---|---|
| Windows und Mac | http://127.0.0.1:8087/, nur an diesem Rechner |
| Raspberry Pi | `http://<Adresse des Pi>:8087/`, im ganzen Heimnetz, mit Passwort |

### Später bedienen

Dieselbe Datei öffnet ein Menü. Alles geht auch als Befehl, zum Beispiel `Windows.bat status`, `sh Mac.command stop` oder `sh RaspberryPi.sh start`.

| Befehl | Wirkung |
|---|---|
| `start`, `stop`, `status` | starten, beenden, Zustand und Verbindung zum C128 zeigen |
| `web` | Webseite öffnen, auf dem Pi nur die Adresse anzeigen |
| `einrichten` | Adresse, Ordner oder Spielserver ändern, der Code bleibt |
| `autostart an`, `autostart aus` | ab der nächsten Anmeldung von selbst starten. Auf dem Pi immer an |
| `spiel <Regeln.py>` | Regeldatei eines Spiels prüfen und einlegen, siehe [Abschnitt 16](#16-eigenes-spiel-auf-mehrspieler-umbauen) |
| `oeffentlich an`, `oeffentlich aus` | Spielserver für das Internet, siehe [Abschnitt 15](#mitspieler-aus-dem-internet) |
| `entfernen` | beenden und austragen. `C128.TXT` und die Dateien von Laufwerk 11 bleiben |

- Das Fenster darf zu, die Dienste laufen weiter. Schläft der Rechner, ist auch der C128 getrennt.
- Protokolle liegen unter Windows und macOS in `work/Dienste/protokolle`, auf dem Pi zeigt sie `journalctl -u c128-remote`.

Mehr dazu in [Dienste](work/Dienste/README.md).

## 6. Einstellungen: C128.TXT

Diese Textdatei sagt dem C128, wen er anruft und mit welchem Code. Das Programm aus Schritt 5 legt sie als `work/C128.TXT` an, normalerweise musst du nichts daran ändern:

```
SERVER=192.168.0.10       # Rechner mit den Diensten
PORT=6431                 # Fernsteuerung, +1 Netzlaufwerk, +2 Spielserver
CODE=12345678             # acht Ziffern, für jeden C128 eigene
ESP=192.168.0.20          # Adresse des ESP32
```

- Die Datei in `work/` und die auf der SD-Karte müssen gleich sein. Nach jeder Änderung neu auf die Karte kopieren und den C128 aus- und einschalten.
- Ziehen die Dienste auf einen anderen Rechner um, nimm die `C128.TXT` in dessen Ordner `work` mit und richte dort neu ein. So bleibt der Code gleich.
- Bei `SERVER` und `ESP` stehen Zahlen, keine Rechnernamen.
- Groß- und Kleinschreibung, Leerzeichen und Reihenfolge sind egal. Hinter `#` steht ein Kommentar.
- Gib die Datei nicht weiter, der Code steht lesbar darin.

## 7. Verkabeln

**C128 aus, Netzteil des ESP32 abgezogen, USB vom Rechner getrennt.**

| J3 am KFF2 | ESP32 DevKit V1 |
|---|---|
| Pin 1, GND | GND |
| Pin 7, Aufdruck RX (hier sendet das KFF2) | D16 oder RX2 (GPIO16) |
| Pin 2, Aufdruck TX (hier empfängt das KFF2) | D17 oder TX2 (GPIO17) |

- Der Aufdruck auf dem KFF2 ist aus Sicht des Funkmoduls gemeint. Richte dich nach den **Pinnummern**, Pin 1 hat die eckige Lötfläche.
- Vergleiche die Belegung mit deiner eigenen Platine. Sieht J3 anders aus, nicht anschließen.
- Nur Signale mit 3,3 V. **5 V an einem Signal oder am Anschluss 3V3 zerstören die Bauteile.**
- Der ESP32 bekommt seinen Strom vom eigenen USB-Netzteil. Die 3,3 V an J3 (Pin 4 und 8) bleiben frei. Ob sie für den ESP32 reichen, ist nicht gemessen.

Schalte danach zuerst den ESP32 ein, dann den C128.

## 8. Erster Start

Schalte den C128 ein. Mit `REMOTE128.ROM` auf der Karte startet das KFF2 von selbst im richtigen Modus (F6). Auf dem Bildschirm erscheinen `SERVER` mit der Adresse und `REMOTE128 AKTIV`, danach das normale BASIC 7.0. Wenige Sekunden später zeigt die Webseite den Bildschirm des C128.

Die Speichererweiterung (REU) im KFF2 darf eingeschaltet sein.

| Anzeige | Bedeutung |
|---|---|
| keine Meldung von REMOTE128 | KFF2 nicht im F6-Modus, `REMOTE128.ROM` fehlt, oder eine Datei `KEIN-F6.TXT` liegt auf der Karte |
| `SERVER UND CODE FEHLEN` | `C128.TXT` fehlt oder liegt nicht im Hauptordner |
| `C128.TXT: FEHLERHAFTE ZEILE` | Tippfehler in der Datei |
| `REMOTE128 AKTIV`, Webseite bleibt leer | siehe [Fehlersuche](#17-fehlersuche) |

**Von selbst startet nur die Fernsteuerung.** Soll auch das unterbleiben, lege eine leere Datei `KEIN-F6.TXT` in den Hauptordner der Karte.

## 9. Webseite

Links stehen Bildschirm und Laufwerke, rechts die Dateien.

### Bildschirm und Tastatur

- Klick auf den Bildschirm, dann gehen deine Tasten an den C128. Ein Klick daneben beendet das.
- Ctrl+C ist RUN/STOP, Umschalt+Pos1 löscht den Bildschirm. Einfügen aus der Zwischenablage geht mit bis zu 2000 Zeichen.
- Gezeigt wird Text mit 40 oder 80 Zeichen, **keine Grafik**.
- Spiele und Programme, die die Tastatur oder den Joystick direkt abfragen, bemerken diese Tasten nicht.

### Dateien

| Laufwerk | Voraussetzung |
|---|---|
| SD-Karte im KFF2 | C128 an, REMOTE128 läuft |
| SD2IEC als Laufwerk 9 | dazu muss BASIC mit READY warten |
| Netzlaufwerk 11 | keine, der C128 darf aus sein |

- Dateien und Ordner ziehst du in die Liste. Rechtsklick öffnet das Menü zum Umbenennen, Kopieren, Löschen und Herunterladen.
- **Gelöscht ist gelöscht**, einen Papierkorb gibt es nur auf Laufwerk 11 (Ordner `.geloescht`).
- Jede hochgeladene Datei wird zurückgelesen und verglichen. Bricht die Übertragung ab, bleibt die alte Datei erhalten.
- Eine D64 dauert hin rund eine halbe Minute, wenn am C128 READY steht, sonst länger. Obergrenze sind 16 MB je Datei.
- Währenddessen weder das KFF2-Menü öffnen noch den C128 ausschalten.

### Debugger

Anhalten, Weiter, Einzelschritt, Haltepunkte, Register und Speicher in Bank 0, 1 und 15. Haltepunkte gehen nur im RAM. **Zurück zu BASIC** bricht ein Programm ab, auch viele Endlosschleifen, der Speicher bleibt erhalten.

## 10. Dateimanager auf dem ESP32

Der ESP32 hat eine eigene kleine Seite nur für die SD-Karte im KFF2: `http://<Adresse des ESP32>/`

- **Der erste Besucher legt das Passwort fest.** Öffne die Seite also gleich nach dem Einrichten selbst.
- Hochladen, Herunterladen, Umbenennen, Kopieren, Verschieben, Löschen und neue Ordner. Ganze Ordner auf einmal gehen nur auf der großen Webseite.
- Der C128 muss an sein und REMOTE128 laufen. Während eines Anrufs mit dem Terminal geht es nicht.
- Sie ist langsamer als die große Webseite. Greifen beide gleichzeitig auf die Karte zu, muss eine warten.
- **Ohne Rechner:** Die Seite ist dafür gebaut, auch ohne laufende Dienste zu arbeiten. Falls sie nach dem Code fragt, steht er in `C128.TXT`. Am echten C128 ist dieser Betrieb noch nicht geprüft.
- Passwort vergessen: im Textmodem des ESP32 `AT+WEBRESET` eingeben, danach wird es neu festgelegt.

## 11. Programme starten

**Aus dem KFF2-Menü:** Programm auswählen, RETURN. C128-Programme mit der Startadresse $1C01 starten im C128-Modus, auch aus D64, D71, D81 und DNP. Alles andere startet wie gewohnt im C64-Modus.

**Von der Webseite:** Rechtsklick auf die Datei, **Starten**. Am C128 muss READY stehen. DNP geht hier nicht.

- Ein so gestartetes C128-Programm kann weitere Dateien nachladen und speichern. Das KFF2 meldet sich dafür als Laufwerk, normalerweise 8. Ein echtes Laufwerk 8 ist so lange verdeckt. DNP bleibt schreibgeschützt.
- Schnelllader und Programme mit eigenen Laufwerksroutinen finden dieses Laufwerk nicht.
- Nach dem Start eines C64-Programms ist die Fernsteuerung weg, bis du den C128 aus- und einschaltest.

**START128** ist eine Startseite für den 80-Zeichen-Bildschirm. Sie zeigt die Programme aus dem Ordner `C128`. RETURN startet, D öffnet den Dateibrowser, L den für Laufwerk 9, Q führt zurück zu BASIC. Auf der Webseite öffnet sie der Knopf **Startseite öffnen**.

**DNP128** ist der Dateibrowser dahinter. Er zeigt auch den Inhalt von DNP-Abbildern und ändert nichts auf der Karte. RETURN öffnet Ordner oder zeigt eine Vorschau, S startet ein Programm, DEL geht zurück.

## 12. Fernsteuerung aus der Befehlszeile

Für eigene Programme gibt es alles auch ohne Browser. Auf dem Rechner mit den Diensten, im Ordner `work/Remote128`:

```sh
python3 remote.py run spiel.prg
```

```sh
python3 remote.py wait "score" 20
```

```sh
python3 remote.py screen
```

`run` überträgt und startet ein Programm, `wait` wartet auf einen Text, `screen` zeigt den Bildschirm. `python3 remote.py help` listet alle Befehle: Tippen, Speicher lesen und schreiben, Register, Haltepunkte, Einzelschritte.

REMOTE128 belegt im C128 $1300 bis $1BFF, $0C00 bis $0DFF und $03E4 bis $03EE. Überschreibt ein Programm diese Bereiche, endet die Fernsteuerung. `SYS4867` schaltet sie aus, `SYS4864` wieder ein.

## 13. Netzlaufwerk 11

Ein Ordner auf dem Rechner wird am C128 zu Laufwerk 11. Ohne andere Angabe ist es `C128-Netz` im Benutzerordner.

1. Der Dienst läuft mit den anderen. Einen anderen Ordner wählst du mit `einrichten` in [Schritt 5](#5-dienste-einrichten).
2. Am C128 `NETZ128` aus dem Ordner `C128` starten.

```
DIRECTORY U11
RUN"NAME",U11
DLOAD"NAME",U11       DSAVE"NAME",U11
SCRATCH"NAME",U11     RENAME"ALT" TO "NEU",U11
OPEN1,11,15,"CD:ORDNER":CLOSE1
```

- `CD:` öffnet auch D64, D71 und D81, darin nur lesend. `CD_` geht eine Ebene zurück, `CD//` ganz nach oben.
- Nach STOP/RESTORE schaltet `SYS2816` das Laufwerk wieder ein. Nach dem Aus- und Einschalten NETZ128 neu starten.
- Schnelllader und direkte Diskettenzugriffe funktionieren nicht, im C64-Modus gibt es das Laufwerk nicht.
- NETZ128 ersetzt das Laufwerk, das das KFF2 beim Programmstart einrichtet.

## 14. BBS-Terminal

`TERM128` aus dem Ordner `C128` starten, es erscheint auf dem 80-Zeichen-Bildschirm. RETURN ruft den gewählten Eintrag im Telefonbuch an, W eine andere Adresse. S speichert das Telefonbuch auf Laufwerk 8 oder 9.

| Anzeige | Wofür |
|---|---|
| ANSI 80 | Mailboxen mit ANSI-Grafik |
| PETSCII 80 | Commodore-Boards mit 80 Spalten |
| PETSCII 40 | Boards für den C64 |

- **Zweimal kurz RUN/STOP legt auf.**
- Während des Anrufs ist die Fernsteuerung getrennt. Sie kommt nach dem Auflegen in etwa zehn Sekunden zurück.
- Dateiübertragung (XMODEM) und SSH gibt es nicht.
- Telnet ist unverschlüsselt. Nimm dort kein Passwort, das du auch woanders benutzt.

## 15. Spielserver

Auf dem Spielserver treffen sich C128-Rechner und Browser zum Spielen. Er verwaltet Räume, Namen und Chat und holt nach einem Verbindungsabbruch Versäumtes nach. **Fertige Spiele liegen nicht bei.** Wie du ein eigenes anschließt, steht im [nächsten Abschnitt](#16-eigenes-spiel-auf-mehrspieler-umbauen).

**Schon vorbereitet** ist der Server für Vier gewinnt, Okey, Batak und Wortrad: Ihre Regeldateien liegen bei, damit Räume für diese Spiele funktionieren. Die C128-Programme dazu erscheinen getrennt.

- **Raspberry Pi:** Ebenso. Im Browser zeigt `http://<Adresse des Pi>:8090/` nach der Anmeldung Räume und Verbundene.
- **Windows und Mac:** Läuft mit, wenn du ihn beim Einrichten gewählt hast. Übersicht unter http://127.0.0.1:8088/.
- Während eines Spiels ist die Fernsteuerung getrennt, danach kommt sie von selbst zurück.

### Was ein Raum ist

Ein Raum ist eine Partie, der andere beitreten können. **Du musst Räume nicht einrichten.** Sie entstehen im Spiel:

1. Der Gastgeber startet das Spiel am C128, wählt Mehrspieler und Host und vergibt, wenn er möchte, ein Passwort. Der Server legt den Raum an.
2. Der Mitspieler startet dasselbe Spiel, wählt Client und sieht die offenen Räume **dieses Spiels**. Räume anderer Spiele erscheinen nicht.
3. Sind alle Plätze besetzt, geht es los. Sind alle gegangen, verschwindet der Raum.

Zusammen gehören Räume und Spiele über eine kurze **Kennung**, zum Beispiel `WURF`. Sie steht im C128-Programm und, falls vorhanden, in der Regeldatei. Beide müssen gleich sein.

### Mitspieler aus dem Internet

Zunächst ist der Server nur im Heimnetz erreichbar, der Zugang aus dem Internet ist **ausgeschaltet**. Er läuft als zweiter Spielserver mit eigenem Port 6434 und lässt nur Spiele zu, für die eine Regeldatei in `server/spiele/` liegt.

1. Einschalten, im Menü oder mit dem Befehl `oeffentlich an`.
2. Im Router **TCP 6434 und sonst nichts** auf diesen Rechner freigeben.
3. Wieder schließen: `oeffentlich aus` und die Freigabe im Router löschen.

> **Achtung unter Windows und macOS:** Dort läuft dieser Server mit allen Rechten deines Benutzers. Findet jemand von außen eine Lücke darin, kommt er an alles, was du auch darfst. Auf dem Raspberry Pi läuft er abgeschottet als eigener Benutzer. **Gib den Port deshalb möglichst nur auf einem Pi frei**, nicht auf deinem Arbeitsrechner.

Die Verbindung ist unverschlüsselt und hat keine Anmeldung. Wer die Adresse kennt, kann mitspielen, ein Raumpasswort hält Fremde nur aus deinem Raum fern. Mehr in [Pi128](work/Pi128/README.md).

## 16. Eigenes Spiel auf Mehrspieler umbauen

Du brauchst dafür kein Netzwerkwissen. Dein Spiel ruft ein paar Funktionen auf, den Rest erledigen Bibliothek, ESP32 und Server.

**Es eignet sich,** wenn dein Spiel

- in **C für cc65** geschrieben ist oder du es dorthin überträgst. Für BASIC gibt es keine Anbindung. Assembler geht nur, wenn er sich mit ca65 einbinden lässt.
- im C128-Modus läuft und etwa 15 KB für Bibliothek und Titelbild frei hat,
- in Zügen gespielt wird. Eine Bestätigung kann gut eine halbe Sekunde dauern, für schnelle Action ist das zu langsam.

2 bis 8 Spieler je Raum sind möglich.

### Der Baukasten

Alles liegt in `work/Game128/sdk/`:

| Datei | Wofür |
|---|---|
| `muster.c` | **Hier anfangen.** Kleines vollständiges Würfelspiel mit Titelbild, Einzelspieler, Host und Client |
| `mini.c` | nur das Netzwerk, in rund 30 Zeilen |
| `titel.h`, `net.h` | alle Funktionen mit Erklärung |
| `regeln_beispiel.py` | Beispiel einer Regeldatei, ein Kartenspiel mit verdeckten Karten |
| `pruefen.py` | testet deine Regeldatei |
| `ANLEITUNG.md` | alle Einzelheiten zum Nachschlagen |
| `GAME128-SDK.txt`, `KI-AUFTRAG.md` | der Baukasten in einer Datei und ein fertiger Auftrag, falls du dir von einer KI helfen lässt |

### Schritt 1: Beispiel bauen und ausprobieren

Installiere [cc65](https://cc65.github.io/), dann im Ordner `work/Game128/sdk`:

```sh
sh build.sh muster.c WURF
```

`WURF.prg` kommt in den Ordner `C128` der SD-Karte und startet wie jedes C128-Programm, der Spielserver muss laufen. Adresse und Port nimmt es aus `C128.TXT`. Zum Zusammenspielen braucht dieses Beispiel einen zweiten C128, denn es hat keine Regeldatei und damit keinen Computergegner auf dem Server. Der Einzelspieler geht ohne Netz.

### Schritt 2: Regeldatei, ja oder nein?

| | Ohne Regeldatei | Mit Regeldatei |
|---|---|---|
| Wer kennt die Regeln? | nur dein C128-Programm | der Server |
| Was macht der Server? | reicht Züge an die anderen weiter | mischt, verteilt, prüft Züge, zählt Punkte |
| Verdeckte Karten oder Steine | nicht sicher, alle bekommen alles | ja, jeder bekommt nur seine |
| Computer auf freien Plätzen | nein | ja |
| Mitspielen über den Internet-Port | nein | ja |
| Aufwand | klein | zusätzlich eine Python-Datei |
| Passt zu | Brettspielen für zwei, bei denen alles offen liegt | Karten, Steine, geheime Wörter, mehr als zwei Spieler |

Du kannst ohne anfangen und die Regeldatei später ergänzen. Das Programm am C128 musst du dann anpassen, weil die Nachrichten vom Server kommen und nicht mehr vom Gegner.

### Schritt 3: Das C128-Programm umbauen

Teile dein Spiel gedanklich in Anzeige, Einzelspieler und Mehrspieler. Der Einzelspieler bleibt, wie er ist. Das Titelbild mit Host, Client, Namen und Passwort ist fertig:

```c
#include "titel.h"
int main(void){
    byte m;
    titel_an();
    while((m=titel("MEIN SPIEL","MEINS",2))!=TITEL_ENDE){   /* Anzeige, Kennung, Plätze */
        if(m==TITEL_ALLEIN)allein();    /* dein bisheriges Spiel */
        else online();                  /* neu, schon im Raum */
    }
    titel_aus();
    return 0;
}
```

In `online()` ersetzt du den Computergegner durch das Netz. Statt auf eine Taste zu warten, fragst du ständig zwei Dinge ab, Tastatur und Netz:

```c
static void online(void){
    byte taste,zug[2],dran=0;
    for(;;){
        taste=cbm_k_getin();                    /* nie cgetc(), das hält das Netz an */
        if(taste==3)return;                     /* STOP */
        if(dran&&taste>='1'&&taste<='9'){
            zug[0]=1;zug[1]=taste-'0';          /* 1 bis 48 Bytes, Bedeutung legst du fest */
            if(net_send(zug,2))dran=0;          /* 0 heißt: gleich noch einmal versuchen */
        }
        switch(net_poll()){                     /* ein Ereignis je Aufruf */
        case NET_START: dran=net_first==net_seat;break;  /* neue Runde, wer beginnt? */
        case NET_DATA:  /* Zug des Gegners steht in net_data: prüfen und zeichnen */
                        dran=1;break;
        case NET_AWAY: case NET_OFFLINE:  /* nur anzeigen und warten */ break;
        case NET_BACK: case NET_ONLINE:   /* weiter, Versäumtes kommt von selbst */ break;
        case NET_LEFT: case NET_REFUSED: case NET_ENDED:
                        titel_meldung="Die Partie ist zu Ende.";return;
        }
    }
}
```

Ist eine Runde vorbei, meldet `net_again()` dich für die nächste bereit. Mit `net_chat("Text")` und dem Ereignis `NET_CHAT` hast du einen Chat.

**Prüfe jeden empfangenen Zug,** als käme er von jemandem, der schummelt. Ohne Regeldatei tut das sonst niemand.

### Schritt 4: Die Regeldatei schreiben

Eine Python-Datei je Spiel mit einer Klasse `Tisch`. Kopiere `regeln_beispiel.py` und ersetze Stück für Stück:

| Teil | Aufgabe |
|---|---|
| `spiel`, `plaetze` | Kennung wie im C128-Programm, erlaubte Spielerzahlen |
| `start()` | neue Runde, mischen und verteilen |
| `zug()` | einen Zug prüfen und ausführen, unerlaubte mit `raise Falsch(grund)` ablehnen |
| `computer()` | einen Zug für den Computergegner aussuchen |
| `stand()` | alles, was ein Spieler zum Neuaufbau seines Bildes braucht |
| `fertig`, `punkte` | Ist die Runde vorbei, und wie steht es? |

`start()` und `zug()` geben eine Liste von Nachrichten zurück. Jede geht an einen Platz oder mit `None` an alle:

```python
return [(None, bytes([3, platz, karte])),      # alle sehen die gelegte Karte
        (platz, bytes([2, *neue_hand]))]       # nur dieser Spieler sieht seine Hand
```

Am C128 kommen sie als `NET_DATA` an, `net_from` ist dabei 255. Beginnt eine Nachricht selbst mit 255, war der letzte Zug nicht erlaubt. Zeichne den eigenen Zug deshalb erst, wenn der Server ihn bestätigt hat. Wartet ein Raum noch auf Mitspieler, füllt `net_again()` die freien Plätze mit Computern.

Danach prüfen:

```sh
python3 pruefen.py meinspiel.py
```

Das spielt viele Partien, schickt dazwischen unsinnige Züge und zeigt, was jeder Platz zu sehen bekommt. **Lies diese Ausgabe:** Ob ein Geheimnis verraten wird, kannst nur du beurteilen.

### Schritt 5: Auf den Server legen und spielen

1. Regeldatei einlegen, falls du eine hast. Im Menü der Dienste **Eigenes Spiel in den Spielserver legen** wählen und die Datei ins Fenster ziehen, oder als Befehl im Ordner `work/Dienste`:

```sh
sh RaspberryPi.sh spiel meinspiel.py
```

   Auf dem Mac `sh Mac.command spiel …`, unter Windows `Windows.bat spiel …`. Das Programm prüft die Datei, kopiert sie nach `work/Game128/server/spiele/` und startet den Spielserver neu. **Laufende Partien enden dabei.** Besteht sie die Prüfung nicht, bleibt alles, wie es war.
2. Das PRG auf die SD-Karte legen, starten, als Host einen Raum eröffnen.

Räume musst du auf dem Server nicht anlegen, die Kennung genügt. Legst du `meinspiel.html` selbst nach `work/Game128/server/spiele/` und startest den Spielserver neu, können andere im Heimnetz auch im Browser mitspielen. Wie diese Seite mit dem Server spricht, steht in der [Anleitung des Baukastens](work/Game128/sdk/ANLEITUNG.md).

**Beim Weitergeben** brauchen deine Mitspieler nur das PRG. Die Regeldatei braucht, wer den Server betreibt. Regeldateien sind normale Python-Programme mit allen Rechten des Servers, lege also nur welche ein, die du gelesen hast.

### Häufige Stolpersteine

- **Speicher:** $1300 bis $1BFF, $0C00 bis $0DFF und $FA bis $FE gehören Fernsteuerung und Bibliothek. Lädt dein Spiel Dateien nach, bleiben auch $0B00 bis $0BFF und $FB00 bis $FEFF in Bank 0 frei.
- **Feste Adressen:** Nie eine Serveradresse einbauen. Das Titelbild holt sie aus `C128.TXT` und lässt sie den Spieler ändern.
- **Lange Pausen:** Ruf `net_poll()` spätestens alle paar Sekunden auf, auch während Animationen.
- **Eigene Interrupts:** erst nach `titel()` einhängen, an die alte Routine weiterreichen und vor dem nächsten `titel()` wieder entfernen.
- **REU:** darf dein Spiel benutzen, aber nicht jeder Mitspieler hat eine.

## 17. Fehlersuche

| Problem | Was hilft |
|---|---|
| `REMOTE128 AKTIV`, aber keine Verbindung | Was zeigt `status` auf dem Rechner aus `SERVER`? Stimmen Adresse und Code in beiden `C128.TXT` überein? Lässt die Firewall Python im privaten Netzwerk zu? |
| Verbindung ging gestern noch | Meist hat der Router neue Adressen vergeben. Feste Adressen einstellen, die Dienste neu `einrichten`, `C128.TXT` auf der Karte ersetzen, C128 aus- und einschalten |
| ESP32 ist im Netz nicht zu finden | 2,4 GHz eingeschaltet? Netzteil stabil? Nach einem Spannungseinbruch wartet der ESP32 absichtlich 60 Sekunden. Sonst `wlan.py` noch einmal per USB |
| ESP32 im Netz, C128 meldet sich nicht | Pin 2 und Pin 7 an J3 vertauscht? GND verbunden? |
| `KFF2 NICHT IM T80-MODUS` | Im KFF2-Menü F6 drücken |
| Nach einem C64-Spiel keine Fernsteuerung | Normal. C128 aus- und einschalten |
| Nach einem Anruf oder Dateizugriff kurz getrennt | Normal, der ESP32 hält nur eine Verbindung. Etwa zehn Sekunden warten |
| Terminal oder Startseite nicht zu sehen | Auf den 80-Zeichen-Bildschirm umschalten |
| Hochladen sehr langsam | BASIC mit READY warten lassen, laufendes Programm beenden |
| Webseite meldet, die Karte sei belegt | Der Dateimanager des ESP32 überträgt gerade. Kurz warten und wiederholen |
| Eigenes Spiel: Raum des anderen erscheint nicht | Läuft bei beiden dasselbe Spiel mit derselben Kennung am selben Server und Port? |
| Eigenes Spiel: keine Computergegner | Die gibt es nur mit Regeldatei. Hast du sie mit `spiel` eingelegt? |
| Programm startet, findet aber seine Dateien nicht | Es benutzt vermutlich einen Schnelllader oder eine feste Laufwerksnummer |
| Text auf 80 Zeichen nach einem Grafikprogramm unlesbar | C128 aus- und einschalten |
| Falsche Werte beim Lesen des ROMs aus BASIC | Vorher `SLOW` eingeben |

Bei Fragen im Forum helfen diese Angaben: C128-Modell, PAL oder NTSC, KFF2-Firmware, ESP32-Board, Meldung auf dem Bildschirm. **Den Code aus `C128.TXT` und dein WLAN-Passwort vorher entfernen.**

## 18. Aktualisieren und zurückbauen

- **Neue `REMOTE128.ROM` oder Programme:** Datei auf der Karte ersetzen, C128 aus- und einschalten.
- **Neue KFF2-Firmware:** `.upd` über die Webseite auf die Karte legen, dann am C128 im KFF2-Menü auswählen.
- **Neue ESP32-Firmware:** Nur für ein schon eingerichtetes Board. Im Textmodem des ESP32 öffnet `AT+OTA` für fünf Minuten eine Update-Seite mit Einmalpasswort. Nur die Datei mit `OTA` im Namen und nur für das eigene Board verwenden. Alternativ wie in [Schritt 4](#4-esp32-vorbereiten) per USB. Einzelheiten in [Link14](work/Link14/README.md).
- **Neue Dienste:** Dienste beenden, Ordner `work` ersetzen und dabei die eigene `C128.TXT` und deine Dateien in `Game128/server/spiele/` behalten, dann neu `einrichten`.

**Zurück zum Original:** `REMOTE128.ROM` von der Karte nehmen, dann startet der C128 wie früher. Deine gesicherte KFF2-Firmware spielst du über das KFF2-Menü wieder ein. Den ESP32 kannst du spannungsfrei abziehen.

## 19. Sicherheit

**Nur im eigenen Heimnetz benutzen. Fernsteuerung, Netzlaufwerk und Webseiten (6431 bis 6433, 8087, 8088, 8090) nie im Router freigeben.** Einzige Ausnahme ist der eigene Internet-Port des Spielservers, falls du ihn bewusst einrichtest.

- Alle Verbindungen sind unverschlüsselt, auch das Passwort der Webseiten geht offen durchs Heimnetz.
- Der achtstellige Code verhindert Verwechslungen. Er ist kein echter Schutz gegen jemanden, der schon in deinem Netz ist. Wer ihn kennt und sich als dein Rechner ausgibt, kann den C128 steuern.
- Nimm für Webseite und ESP32 eigene Passwörter, die du sonst nirgends benutzt.

## Was geprüft ist

Geprüft an einem C128DCR (PAL) mit KFF2-Firmware 2.T8. Teile davon liefen mit den direkten Vorgängern 2.T6 und 2.T7 und mit älterer ESP32-Firmware.

| Funktion | Am echten C128 |
|---|---|
| Start von REMOTE128 nach dem Einschalten, Verbindung über `C128.TXT` | ja |
| Bildschirm mit 40 und 80 Zeichen, Tippen, RUN/STOP | ja |
| Dateien auf der KFF2-Karte über die Webseite | ja |
| SD2IEC über die Webseite | ja, Dateien bis 20 KB |
| C128-Programme aus dem KFF2-Menü, Nachladen und Speichern | ja, auch 22 Minuten Dauertest. Auch ein Spiel aus einem D81 gestartet und gespielt |
| Start von der Webseite, C128 und C64 | ja |
| REU neben der Netzverbindung | ja |
| Debugger | ja, die Knöpfe im Browser nur mit einem Emulator |
| Dateimanager auf dem ESP32 | Hochladen, Umbenennen, Herunterladen, Löschen |
| Dateimanager des ESP32 ohne laufende Dienste | **nein** |
| Netzlaufwerk 11: laden, speichern, löschen, D64 | ja |
| Terminal: Anrufe bei drei Mailboxen | ja |
| Terminal: Tippen im Anruf, Telefonbuch speichern, PETSCII mit 80 Zeichen | **nein** |
| Spielserver: Räume mit Passwort, Züge, Wiederverbindung, Chat | ja, mit Spielen, die nicht beiliegen |
| Spielserver: zwei echte C128 gegeneinander, auch über das Internet | **nein** |
| `muster.c` und die Beispiel-Regeldatei aus dem Baukasten | **nein**, das Muster lässt sich bauen, die Regeldatei besteht `pruefen.py` |
| Dienste auf einem Raspberry Pi 4 und auf dem Mac | ja, in der vorigen Fassung |
| Neues Einrichtungsprogramm auf dem Mac | **nein**, nur ohne C128 geprüft. Der Autostart nach einer echten Anmeldung ist offen |
| Neues Einrichtungsprogramm auf dem Raspberry Pi | **nein**, nur mit nachgemachtem System geprüft |
| Dienste unter Windows | **nein**, noch auf keinem echten PC gelaufen, nur am Mac nachgestellt |
| Betrieb über viele Stunden, Ausfall des WLANs | **nein** |
| C128 ohne D, NTSC, andere KFF2-Platinen, ESP32-S3 | **nein** |
| ESP32-Firmware 2.0 genau als Datei aus diesem Paket | ja, über WLAN aufgespielt, danach Fernsteuerung und Lesen von der KFF2-Karte. Über USB auf ein leeres Board **nein** |
| Rückkehr des ESP32 zur alten Firmware nach einem Fehlstart | **nein** |

Gemessene Geschwindigkeit zwischen Rechner und Speicher des C128: schreiben rund 11 KB/s, lesen rund 6,4 KB/s (KFF2 2.T7, ESP32-Firmware 1.7).

## Worauf das Projekt aufbaut

- **[Kung Fu Flash 2](https://codeberg.org/KimJorgensen/KungFuFlash2)** von Kim Jørgensen. Hardware und ursprüngliche Firmware.
- **[KungFuFlash2 „enhanced“](https://codeberg.org/r107sl/KungFuFlash2)** von r107sl. Direkte Grundlage der geänderten Firmware 2.T8.
- **[FujiNet](https://github.com/FujiNetWIFI/fujinet-firmware)**. Paketformat und Netzwerkbefehle, damit Programme für beide Systeme möglich sind. Der Code dafür ist selbst geschrieben, ein Zeilenvergleich fand nichts Übernommenes. Das hier ist kein FujiNet-Gerät.
- **[FatFs](http://elm-chan.org/fsw/ff/)** von ChaN. Steckt in der KFF2-Firmware.
- **[Arduino für ESP32](https://github.com/espressif/arduino-esp32)** und **ESP-IDF** von Espressif. Grundlage der ESP32-Firmware.
- **[cc65](https://cc65.github.io/)**, **[VICE](https://vice-emu.sourceforge.io/)** und **[PlatformIO](https://platformio.org/)**. Werkzeuge zum Bauen und Testen.

[Meatloaf](https://github.com/idolpx/meatloaf), WiC64, Sidekick64 und SKTP-Client haben wir uns angesehen, sie sind nicht Teil des Pakets.

Alle Beteiligten, Lizenzen und Lizenztexte stehen in [LIZENZEN.md](LIZENZEN.md). Der eigene Code steht unter der zlib-Lizenz, Text in [LICENSE](LICENSE): Jeder darf ihn nutzen, ändern und weitergeben, der Urhebervermerk bleibt erhalten.

## Mehr im Einzelnen

[Dienste](work/Dienste/README.md) · [REMOTE128](work/Remote128/README.md) · [Webseite](work/SDWeb/README.md) · [C128.TXT](work/Konfig128/README.md) · [Terminal und Netzlaufwerk](work/Net128/README.md) · [Dateibrowser](work/DNP128/README.md) · [KFF2-Firmware](kff2/README.md) · [ESP32-Firmware](work/Link14/README.md) · [Raspberry Pi](work/Pi128/README.md) · [Spielserver](work/Game128/README.md)
