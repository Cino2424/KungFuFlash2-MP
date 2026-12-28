# DNP128 · Dateibrowser für den C128 im 80-Zeichen-Modus

## Start und Bedienung

Das normale Programm ist bin/DNP128.prg für BASIC 7.0. Das Diskettenimage bin/DNP128.d71 enthält dieselbe Datei unter dem Namen DNP128. Zum Beispiel von Gerät 8 mit DLOAD"DNP128",U8 laden und RUN eingeben. Die Anzeige verwendet den VDC-Ausgang. Der Browser fragt zuerst Gerät 9 ab. Das ESP-Modul ist für den normalen Betrieb nicht erforderlich.

Startet man DNP128 oder START128 aus dem 40-Zeichen-Bild, steht dort „DNP128 (START128) LAEUFT. BITTE AUF DEN 80-ZEICHEN-BILDSCHIRM SCHAUEN.“ Beim Beenden verschwindet der Hinweis wieder, der übrige Text bleibt. Im VICE-C128 geprüft, START128 auch am echten C128. Den Test dazu enthält `../Net128/tests/schirm.py`.

| Taste | Funktion |
|---|---|
| Hoch / runter | Eintrag auswählen |
| Links / rechts | Seite wechseln |
| HOME | Erster Eintrag |
| RETURN | Ordner oder Image öffnen, bei Dateien Vorschau anzeigen |
| DEL oder Pfeil links neben der 1 | Eine Ebene zurück |
| R | Neu einlesen |
| 8 / 9 | IEC-Gerät wechseln |
| K | Experimenteller Zugriff auf die KFF2-SD mit 2.T2 |
| S | Programm von der KFF2-Karte starten, siehe unten |
| Q oder RUN/STOP | Browser verlassen |

In der Vorschau blättern links und rechts durch bis zu 512 Bytes. RETURN oder DEL schließt die Vorschau. Die PRG-Ladeadresse wird aus den ersten beiden Bytes angezeigt. Vor einem Quellenwechsel das DNP mit DEL verlassen.

**Nur lesend.** Der Browser ändert keine Dateien. Programme startet er nur auf die Taste S. Er wechselt das Arbeitsverzeichnis des Laufwerks. Der Ordner bleibt nach dem Beenden gegebenenfalls gewechselt. Im SD2IEC-Modus muss das Laufwerk CD und U1 unterstützen. Der Browser öffnet das Image über CD und liest per U1 den Header auf Spur 1, Sektor 1, die Verzeichnisketten und die Dateisektoren. Die Struktur wertet der C128 selbst aus. D64, D71 und D81 werden im IEC-Modus an das Laufwerk weitergereicht. Normale IEC-PRGs haben eine Lesevorschau.

Pro Ordner maximal 350 sichtbare Einträge, 48 Verzeichnissektoren und elf Unterordnerebenen innerhalb eines DNP. FAT-Namen werden auf dem Bildschirm auf 16 Zeichen gekürzt. Im KFF-Modus entscheidet der Eintragsindex über das Öffnen. Keine vollständige REL- oder GEOS-Auswertung. Bei ungewöhnlichen oder beschädigten Images kann ein Lesefehler erscheinen.

## Programme starten

Stand 27.12.2026: am echten C128 mit 2.T6 geprüft, im C64-Modus nur, dass der Start ausgelöst wird. S braucht für Dateien direkt auf der Karte eine Firmware mit `kff/start.patch`, für Programme in einem DNP genügt 2.T5.

| Eintrag | Was S macht |
|---|---|
| BASIC-7-Programm (Ladeadresse $1C01), auf der Karte oder in einem DNP | lädt es im C128-Modus und startet es mit RUN |
| Anderes PRG, D64, D71, D81, CRT auf der Karte | fragt nach, dann startet das KFF2 neu und öffnet die Datei wie sein eigenes Menü, in der Regel im C64-Modus |

Im C64-Modus endet die Fernsteuerung, bis der C128 wieder mit F6 oder durch Aus- und Einschalten im T80-Modus läuft. Das Programm darf höchstens bis $FEFF reichen. Der Lader (`src/run.s`) liegt ab $0E00 im Bereich für Sprites. Sprite-Definitionen gehen dabei verloren.

Mit dieser Firmware zeigt K alle Dateien der Karte, nicht nur Ordner und DNP. RETURN zeigt dort die ersten 512 Bytes.

## START128, die Startseite

Stand 27.12.2026: am echten C128 geprüft, ohne Autostart. Braucht KFF2 2.T6 im F6-Modus ohne REU, ab 2.T7 auch mit REU.

`bin/START128.prg` ist DNP128 mit einer Startseite davor. Sie zeigt aus dem Ordner `C128` im Hauptordner der KFF2-Karte bis zu 17 PRG, D64, D71, D81 und CRT mit bis zu 38 Zeichen langen Namen. Den Ordner legt man selbst an, zum Beispiel mit SDWeb.

| Taste | Funktion |
|---|---|
| Hoch / runter, RETURN | Auswählen und starten |
| 1 bis 9 | Direkt starten |
| D | Dateibrowser auf der KFF2-Karte |
| L | Dateibrowser auf Laufwerk 9, dort mit 8 und 9 wechseln |
| R | Neu einlesen |
| Q oder RUN/STOP | Zu BASIC |

Q im Dateibrowser führt zur Startseite zurück. Gestartet wird wie mit S im Dateibrowser: BASIC-7-Programme bleiben im C128-Modus, alles andere fragt nach und startet das KFF2 neu.

**Autostart, vorbereitet und noch nicht eingebaut.** `bin/auto.bin` sucht `START128.PRG` im Hauptordner der Karte, lädt es und startet es mit RUN. Aufrufen soll es das Funktions-ROM von REMOTE128 nach dem BASIC-Kaltstart, die Zeilen dafür stehen in `src/autorom.inc`. Ohne die Datei auf der Karte, mit älterer Firmware oder mit gedrückter SHIFT-Taste (auch SHIFT LOCK) passiert nichts. Die Commodore-Taste taugt dafür nicht, sie schaltet beim Einschalten in den C64-Modus.

Solange die Startseite offen ist, steht BASIC nicht mit READY da. SDWeb kann dann Laufwerk 9 und den schnellen Weg zur Karte nicht benutzen, bis Q gedrückt ist.

## LAB128

bin/DNP-LAB.prg wird über den Mac-Befehl load und dann run 36000 an LAB128 übergeben. bin/LIVE128.prg öffnet beim Start zusätzlich das erste DNP in der aktuellen Liste. Beide sind für $6000 gelinkt und nicht als BASIC-Programm gedacht. Q kehrt zu LAB128 zurück. Die Sitzung hat ein Zeitlimit von 36000 IRQ-Ticks. Bei einem Abbruch nach Zeitlimit gegebenenfalls manuell mit dem SD2IEC in den übergeordneten Ordner wechseln.

## Optionale KFF2-Erweiterung

2.T1 bietet im C128-Modus nur den seriellen T80-Zugriff. Das separate Paket DNP128-KFF2-Test.zip enthält den experimentellen Stand 2.T2. Er ergänzt in F6 bei ausgeschalteter REU eine lesende Schnittstelle für Ordner und DNP-Dateien auf der KFF2-SD. Die Auswertung des DNP erfolgt in DNP128. Der normale KFF2-Launcher erhält dadurch keinen DNP-Menüpunkt. Es gibt keine vollständige CMD-Laufwerksemulation. Für Laufwerk 9 ist kein Update nötig.

## Prüfung

Am realen C128 mit LAB128 über SD2IEC 9 wurden die folgenden Directory-Einträge gezählt und aus der ersten PRG- oder SEQ-Datei die angegebenen Vorschaugrößen gelesen.

| Image | Titel | Einträge | Vorschau in Bytes |
|---|---|---:|---:|
| erstes Image | mit vielen Dateien | 316 | 512 |
| zweites Image | mit vielen Dateien | 208 | 512 |
| drittes Image | mit wenigen Dateien | 3 | 436 |
| viertes Image | mit wenigen Dateien | 13 | 512 |

Die Live-Version meldete am echten C128 den DNP-Bildschirm mit 316 Einträgen. Der eigenständige Start wurde mit einem 1571-Image unter VICE geprüft. Der KFF2-SD-Pfad lief am 27.12.2026 mit 2.T2 am echten C128 (316 Einträge, Vorschau), Einzelheiten in hwtest/README.md. Der Hosttest mit FAT im Arbeitsspeicher deckt die T80-Registerlogik, eine Unterordnerstruktur, einen Spurwechsel und einen ungültigen Sektor ab. Er prüft keine Buszeiten am STM32.

Mit cc65 und c1541 baut sh build.sh die C128-Programme. python3 tests/run.py prüft den Lader auf einem nachgebildeten 6502, python3 tests/launch.py die Übergabe an BASIC im VICE. KFF=<Quellbaum mit 2T6.patch und start.patch> sh tests/start.sh prüft die Firmware-Befehle und die Auflistung. sh tests/test.sh führt den FAT-Test mit dem C-Compiler aus. Dasselbe start.sh spielt START128 mit Tastenfolgen gegen den Firmware-Code durch. python3 tests/auto.py prüft den Autostart auf dem nachgebildeten 6502, python3 tests/home.py Startseite und Aufruf aus dem Funktions-ROM im VICE, dort mit nachgebildeten KFF2-Registern. Der Test aktiviert FF_USE_MKFS nur für das virtuelle FAT-Laufwerk im Prozessspeicher. Die vier privaten DNP-Images sind nicht im Paket enthalten.
