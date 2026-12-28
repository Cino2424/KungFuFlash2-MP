# SDWeb · Weboberfläche für den C128

Eine Webseite auf dem Mac zeigt den Bildschirm des C128, nimmt Tasten an, hält Programme an und verwaltet die Karte im KFF2 und die Laufwerke am seriellen Bus, zuerst das SD2IEC (U9). Die Karten bleiben im Gerät.

**Stand 27.12.2026:** 2.T6 ist installiert, alle Funktionen der Seite sind damit freigeschaltet. Mit 2.T5 gehen auf der KFF2-Karte nur Auflisten, Hochladen und neue Ordner.

| Laufwerk | Voraussetzung | Zustand am C128 |
|---|---|---|
| KFF2-Karte | 2.T5, für alle Funktionen 2.T6, dazu `remote.py serve` aus Remote128 | F6, REMOTE128 läuft. REU aus, ab 2.T7 auch an |
| SD2IEC (U9) | `remote.py serve` | REMOTE128 läuft, BASIC steht mit READY da |
| Laufwerk 11 (Netz) | der Ordner von `netz.py`, `~/C128-Netz` oder `C128_NETZ=<Pfad>` beim Start | egal, der C128 darf aus sein |
| KFF2-Karte (USB) | Firmware ab 2.T1, Kabel vom KFF2 zum Mac | KFF2-Menü geöffnet |

Was wo geprüft ist:

| | Host oder VICE | echter C128 |
|---|---|---|
| KFF2-Karte: Auflisten, Hochladen | ja | ja, bis 171 KB |
| KFF2-Karte: Löschen, Umbenennen, Verschieben, Kopieren, Herunterladen (auch als ZIP), Datum, freier Platz | ja | ja, bis 171 KB |
| Startseite START128 öffnen, C128-Programm aus einem Ordner der KFF2-Karte ohne Neustart starten | ja, mit nachgebildetem KFF2 | ja, START128 und TERM128 |
| Netzlaufwerk starten, stoppen, am C128 einschalten, Verzeichnis lesen | Start und Stopp mit Ersatzdienst | ja |
| Laufwerk 11: alle Vorgänge des Dateimanagers | ja | Hochladen und Starten, Gespeichertes ansehen, Löschen |
| Spielserver starten und stoppen | Start und Stopp mit Ersatzdienst | nein, lief schon aus dem Terminal. Anzeige und Start von VIER128 geprüft |
| C128-Programm oder Diskette starten, mit Laufwerk und Nachladen (2.T8) | ja, Firmware, ROM und BASIC auf nachgebildetem Prozessor | ja, Testdiskette mit Nachladen und Speichern, dazu OKEY über die Aufrufe der Webseite (28.12.2026) |
| KFF2-Karte: C64-Programm mit Neustart über das KFF2 per Klick | nur mit nachgebildetem Menü | ein C64-Programm, Bild nicht gesehen; D64 und CRT offen |
| Bildschirm mit 40 und 80 Zeichen, Tasten, RUN/STOP, Anhalten und Weiter, Speicher lesen | ja | ja |
| Haltepunkte, Einzelschritt, Speicher schreiben, Zurück zu BASIC | ja | ja, über die Schnittstelle der Seite (`/c128`) auf dem Pi. Alle Knöpfe im Browser angeklickt, dabei war der C128 VICE |
| U9: Auflisten, Herunterladen, Hochladen, Ersetzen, Umbenennen, Ordner, Löschen | ja, siehe Prüfen | ja, bis 20 KB |

## Benutzen

```sh
cd work/SDWeb
python3 sdweb.py
```

Dann http://127.0.0.1:8087/ öffnen. Der Dienst benutzt den laufenden `remote.py serve` mit. Läuft keiner, erscheint links „Fernsteuerung starten“. Beendet wird er von hier nie, sein Protokoll steht in `remote.log`.

- Links Laufwerke und Ordnerbaum, rechts Liste oder Symbole mit Sortierung und Suche. Mehrere Einträge mit ⌘ oder ⇧ wählen, Rechtsklick öffnet das Menü.
- Ziehen verschiebt im selben Laufwerk, mit ⌥ oder auf ein anderes Laufwerk wird kopiert. ⌘C, ⌘X und ⌘V gehen auch. F2 benennt um, Entf löscht nach Rückfrage. Einen Papierkorb gibt es nicht, nur bei Laufwerk 11 landen gelöschte und ersetzte Dateien im versteckten Ordner `.geloescht`.
- Dateien und ganze Ordner vom Mac lassen sich hineinziehen. Gibt es den Namen schon, fragt die Seite nach. Mehrere Dateien oder Ordner kommen als ZIP herunter.
- Was die Firmware oder das Laufwerk nicht kann, ist ausgegraut.
- „Im C128-Modus starten“ (2.T6) lädt ein BASIC-7-Programm (Ladeadresse $1C01) von der KFF2-Karte und startet es mit RUN. Der C128 startet dabei nicht neu, die Fernsteuerung bleibt an. BASIC muss mit READY warten, siehe „C128-Programme starten“.
- „Starten“ (2.T6) nimmt PRG, P00, D64, D71, D81 und CRT und sieht vorher auf der Karte nach. Hat das PRG oder das erste Programm der Diskette die Ladeadresse $1C01, startet es ohne Neustart im C128-Modus, siehe „C128-Programme starten“. Alles andere startet nach Rückfrage wie im KFF2-Menü mit einem Neustart im C64-Modus. REMOTE128 und damit diese Seite sind danach weg, bis der C128 neu eingeschaltet wird.
- Jede Datei wird von der Karte zurückgelesen und verglichen, bevor sie als fertig gilt.
- Über WLAN bleibt eine vorhandene Datei unverändert, bis die neue vollständig geprüft ist. Sie entsteht als `KFFWEB.TMP` im selben Ordner und wird am Ende umbenannt.
- Über USB überschreibt die Firmware direkt. SDWeb kopiert die alte Fassung deshalb vorher nach `backup/` und spielt sie bei einem Fehler zurück.
- Tempo über WLAN: etwa 5 KB/s, auf dem langsamen Weg 1,7 KB/s (ein D64 in 102 s). Obergrenze 16 MB, über USB 256 MB.
- Ab 4 KB geht es schneller, wenn am C128 BASIC mit READY steht und unter $5000 endet: Der Mac legt 72 fertige Blöcke in den Speicher ab $5000, und das Hilfsprogramm `c128/iec.s` reicht sie an das KFF2 weiter, beim Herunterladen umgekehrt. Sonst oder bei einer Störung geht es auf dem bisherigen Weg weiter. Am echten C128 brauchte ein D64 (174848 Bytes) so mit ESP-Firmware 1.6 (460800 Baud) 28 s zum Schreiben samt Rücklesen und 44 s zum Herunterladen, vorher 34 s und 47 s. Beim Herunterladen bremst das Lesen des C128-Speichers mit 5,3 KB/s.
- Ist am C128 ein DNP der KFF2-Karte geöffnet, schließen es der Abschluss eines Uploads sowie Löschen und Umbenennen. Das Programm am C128 muss es danach neu öffnen.
- Einen Ordner, den ein Programm am C128 zuletzt geöffnet hat, löscht das KFF2 nicht.
- Die beiden letzten Punkte behebt `../DNP128/kff/nach-2T6.patch`. Der Patch ist für das nächste KFF2-Update vorbereitet und nicht installiert.
- Während einer WLAN-Übertragung nicht das KFF2-Menü öffnen und den C128 nicht ausschalten. Bricht sie ab, bleibt höchstens `KFFWEB.TMP` zurück. Der nächste Auftrag im selben Ordner ersetzt sie.
- Fällt nur der ESP oder das WLAN aus, wartet der Auftrag bis zu 10 Minuten und macht an derselben Stelle weiter. Der C128 muss dafür eingeschaltet bleiben.
- Künftige `.upd`-Dateien lassen sich so auf die Karte bringen. Ausgewählt und bestätigt werden sie weiter im KFF2-Menü am C128.

## Bildschirm und Tastatur

Der Eintrag oben links zeigt den C128 live, mit 40 oder 80 Zeichen. Nach einem Klick auf den Bildschirm gehen die Tasten an den C128, auch ⌘V mit bis zu 2000 Zeichen. Ein Klick daneben oder Tab beendet das. Ctrl+C ist RUN/STOP, ⇧Home löscht den Bildschirm. Am C128 selbst lässt sich weiter tippen.

- Tasten landen im Tastaturpuffer. Programme, die Tastatur oder Joystick direkt abfragen, sehen sie nicht. Umlaute und { } gibt es auf dem C128 nicht.
- Gezeigt wird Text, keine Grafik. Einige Grafikzeichen sind nur angenähert. Bei 40 Zeichen erscheint immer der Satz mit Großbuchstaben.
- Der Bildschirm kommt mit dem Befehl `live` aus dem Speicher von `remote.py`, der C128 wird dafür nicht gefragt. Drei Zuschauer bremsten das Lesen am echten C128 nicht (5,4 KB/s mit und ohne). Bei einem älteren `remote.py` ohne `live` gibt es nur Großbuchstaben, Ziffern und keine Farben.
- **Dateiübertragungen:** Solange das Hilfsprogramm im C128 läuft, sind Tasten und Debugger gesperrt, das Bild läuft weiter. Auf dem langsamen Weg geht beides nebeneinander. Steht eine angefangene Zeile da, nimmt eine Übertragung zur KFF2-Karte den langsamen Weg, und U9 bittet um Return.
- **Debugger:** Anhalten, Weiter, Einzelschritt, Haltepunkte, Register, die nächsten Befehle und Speicher in Bank 0, 1 und 15. Haltepunkte und Schritte gehen nur im RAM. $DC00 bis $DFFF in Bank 15 ist gesperrt, weil schon Lesen dort stört. Nicht beschreibbar sind außerdem $0000 bis $03FF, $0C00 bis $0DFF, $1300 bis $1BFF, $FF00 bis $FF04 und in Bank 15 alles ab $4000.
- „Zurück zu BASIC“ bricht das laufende Programm ab, der Speicher bleibt erhalten.

## C128-Programme starten

„Startseite öffnen“ über dem Bildschirm lädt `START128.PRG` aus dem Hauptordner der KFF2-Karte. Der Knopf ist nur aktiv, wenn am C128 READY steht, die Anzeige folgt nach höchstens etwa vier Sekunden. Zurück zu BASIC geht es dort mit Q. Andere Programme startet man in der Dateiliste mit „Im C128-Modus starten“, auch per Rechtsklick.

**Ab KFF2 2.T8 mit Nachladen (seit 28.12.2026 auf dem Pi):** Die Seite schaltet das KFF2 beim Start als Laufwerk ein, mit der Nummer aus dem KFF2-Menü, und öffnet den Ordner oder die Diskette. Das Programm kann dann weitere Teile laden und Spielstände speichern wie nach einem Start aus dem KFF2-Menü. Dafür muss die `REMOTE128.ROM` zu 2.T8 auf der Karte liegen. Der Startteil `c128/fern.prg` entsteht aus `../Remote128/src/kffstart.s`.

- Bei älterer Firmware oder ROM startet ein PRG wie bisher ohne Laufwerk (`c128/start.s`). Eine Diskette meldet dann, was fehlt.
- Das Laufwerk findet nur Namen aus Buchstaben ohne Umlaute, Ziffern und einfachen Zeichen, und es unterscheidet nur die ersten 16 Zeichen. Ist der Name nicht eindeutig, startet ein PRG ohne Laufwerk.
- DNP startet die Seite nicht, das geht im KFF2-Menü.
- Aus der Befehlszeile: `python3 ../Remote128/remote.py kff /C128/OKEY.D64`. Nicht gleichzeitig mit einer Übertragung der Seite benutzen.

`c128/start.s` sucht die Datei auf dem C128 über die Befehle ab $DE0B und übergibt an den Lader `run.s` aus DNP128. Es belegt $0E00 bis $0FFF (Sprite-Definitionen gehen verloren) und den Platz ab $1C01, den das Programm ohnehin ersetzt. Schlägt der Start fehl, stellt der Mac das BASIC-Programm ab $1C01 wieder her. Programme dürfen etwa 58 KB groß sein. Gebaut wird mit `sh c128/build.sh`. Ändert sich `run.s`, muss neu gebaut werden.

## Netzlaufwerk und Spielserver

Links unter „Dienste auf dem Mac“ stehen das Netzlaufwerk 11 (`../Net128/netz.py`, Ordner `~/C128-Netz`) und der Spielserver (`../Game128/server/spiel.py`) mit Zustand, Starten und Stoppen. Beide starten nur auf Klick. Sie laufen weiter, wenn `sdweb.py` endet, und lassen sich danach noch von der Seite stoppen. Einen Dienst aus dem Terminal zeigt die Seite nur an. Die Protokolle stehen in `netz.log` und `spiel.log`.

- Jeder Dienst öffnet einen Port im Heimnetz (6432 und 6433), gebunden an die Adresse des Mac in diesem Netz und nur für die Adresse des ESP32 (`ESP` in `work/C128.TXT`). Die Adresse des Mac wird bei jedem Start ermittelt.
- In den Programmen am C128 steht die Adresse des Mac dagegen fest. Ändert sie sich, NETZ128 neu bauen, in VIER128 geht es mit A.
- „Am C128 einschalten“ startet NETZ128, „Am C128 spielen“ startet VIER128, beide aus dem Ordner `C128` der KFF2-Karte und nur bei READY.
- Der ESP32 hält nur eine Verbindung. Während einer Partie und einige Sekunden nach jedem Zugriff auf Laufwerk 11 ist die Fernsteuerung getrennt, sie kommt von selbst wieder.

## SD2IEC (U9)

`iec.py` legt für jeden Vorgang ein kleines Hilfsprogramm (`c128/iec.s`, gebaut mit `sh c128/build.sh`) nach $B000 und startet es mit SYS 4080. Es benutzt die KERNAL-Aufrufe und gibt danach BASIC wieder frei. Benutzt werden $9000 bis $9FFF, $B000 bis $B717 und kurz $0FF0 bis $0FFB. Ein BASIC-Programm bis $9000 bleibt erhalten, Variablen in Bank 1 ebenso.

- Namen haben höchstens 16 Zeichen, die Seite schlägt Kürzungen vor. Die Endung `.prg` lässt sie beim Hochladen weg, sonst fände `RUN"NAME",U9` das Programm nicht. Längere vorhandene Namen zeigt das SD2IEC in der Form `langer~1.d64`.
- Hochladen vergleicht die Datei anschließend auf dem C128 per CRC-16. Beim Ersetzen heißt die alte Fassung so lange `KFFWEB.OLD` und kommt bei einem Fehler zurück.
- Tempo am echten C128: Ordner 3 bis 4 s, Lesen etwa 1 KB/s, Schreiben mit Vergleich etwa 0,6 KB/s. Ein D64 braucht damit rund 3 Minuten zum Lesen und 5 Minuten zum Schreiben.
- Verschieben zwischen Ordnern kann das SD2IEC nicht. Die Seite kopiert dann und löscht danach die Quelle.
- Der aktuelle Ordner auf U9 ist danach der zuletzt gezeigte.

## Firmware 2.T6

Basis ist der saubere Upstream-Stand 4bb1d0dfb9875cfa2d6c31e8ccf944b6e495f631. `kff/2T6.patch` enthält alles: 2.T5 mit Schreibkorrektur, Autostart von REMOTE128 und Dateidienst, dazu die neuen Befehle unten, das Lesen und Starten vom C128 aus (siehe DNP128) und die umschaltbare Baudrate in $DE09.

```sh
git apply 2T6.patch
make -C firmware -B version=2.T6
```

SHA-256 `042e4451455733dd99ec860b5f2669155a39cd6005387838710d988887e4f436`, aus sauberem Quellbaum byte-identisch nachgebaut. Am echten C128 geprüft, auch KFFTEST während eines Webauftrags, siehe `DNP128/hwtest/README.md`.

2.T5 (`kff/2T5.patch`) hat SHA-256 `f78163b366f7ba405a5ae8df9271cd867dd4da8560c209d71e7881c6b152614e`.

Für den Dateidienst gibt es das Fenster $DF00 bis $DFFF (IO2) im Modus F6 ohne REU. Ab 2.T7 geht es auch mit REU, dann stehen die Antworten ab $DF20 statt ab $DF00, siehe [DNP128](../../kff2/README.md). $DE08 bis $DE0F bleiben gleich. Der C128 braucht kein neues Programm: Der Mac benutzt die vorhandenen Befehle PEEK und POKE von REMOTE128.

Neu ist außerdem der Start nach dem Einschalten: Liegt `REMOTE128.ROM` auf der Karte und ist die REU aus, startet das KFF2 immer im F6-Modus, auch wenn zuletzt ein Spiel lief. Spiele startet man wie bisher über die Menütaste, ein Reset im Spiel bleibt im Spiel. Eine leere Datei `KEIN-F6.TXT` im Hauptverzeichnis schaltet das ab, ohne neues Flashen.

Anfrage, aufsteigend geschrieben und am Ende ausgerichtet. Der Zugriff auf $DFFF startet sie:

| Adresse | Inhalt |
|---|---|
| bis $DFF7 | n Datenbytes, höchstens 213 |
| $DFF8, $DFF9, $DFFA | Befehl, laufende Nummer, n |
| $DFFB bis $DFFE | CRC-32 über Befehl, Nummer, n und Daten |
| $DFFF | beliebig |

Antwort ab $DF00: `KW81`, Nummer, Status, n, CRC-32 über Nummer, Status, n und Daten, dann die Daten. `KW81` steht dort schon vor der ersten Anfrage. Ohne diese Kennung schreibt der Mac nichts nach $DF00, dort könnte eine REU liegen.

| Nr. | Befehl | Daten | Antwort |
|---|---|---|---|
| 1 | HELLO | | Zustand, Position (4), ab 2.T6 Kennung der Funktionen |
| 2, 3 | LIST, NEXT | Pfad, keine | Einträge: Typ, Größe (4), Namenslänge, Name |
| 4 | MKDIR | Pfad | |
| 5 | BEGIN | Bit 0 ersetzen, Bit 1 aus SOURCE kopieren, Größe (4), CRC-32 (4), Pfad | |
| 6 | WRITE | Position (4), Daten | nächste Position (4) |
| 7 | VERIFY | | geprüft bis (4), fertig |
| 8 | COMMIT | | |
| 9 | ABORT | | |
| 10 | DELETE | Typ, Größe (4), Pfad | |
| 11 | SOURCE | Typ, Größe (4), Pfad | |
| 12 | RENAME | Zielpfad, Quelle aus SOURCE | |
| 13 | COPY | nach BEGIN mit Bit 1, bis alles kopiert ist | Position (4) |
| 14 | STAMP | Zeit (2), Datum (2), nach BEGIN und vor COMMIT | |
| 15 | OPEN | Pfad | Größe (4) |
| 16 | READ | Position (4) | Position (4), Daten. Wer bis $DFDF liest, bekommt den nächsten Block ohne neue Anfrage |
| 17 | SPACE | | freier und gesamter Platz |
| 18, 19 | START, GO | Pfad prüfen, dann starten | GO antwortet nur bei Fehlern |

RENAME lehnt ein Ziel im eigenen Ordner anhand der Namen ab. Ein Ziel unter dem 8.3-Kurznamen erkennt es nicht. Die Seite verwendet deshalb nur Namen aus LIST.

Status: 1 ok, 2 CRC falsch, 3 ungültig, 4 falscher Zustand, 5 vorhanden, 6 nicht gefunden, 7 verweigert, 8 voll, 9 Kartenfehler, 10 falsche Position, 11 Rücklesen weicht ab, 12 `KFFWEB.OLD` liegt noch dort. Zahlen sind Little Endian. Eine Anfrage mit falscher CRC ändert nichts, eine wiederholte wird nicht doppelt ausgeführt. Jeder Block nennt seine Position, ein verlorener Block fällt dadurch auf. Fällt der Strom genau beim Umbenennen aus, kann die alte Fassung als `KFFWEB.OLD` übrig bleiben.

## Prüfen

```sh
python3 tests/run.py
python3 tests/console.py     # Bildschirm, Tasten, Debugger und Programmstart, ohne VICE
python3 tests/ordner.py      # Laufwerk 11 im Dateimanager, zusammen mit netz.py
python3 tests/services.py    # Dienste, mit Ersatzdienst
sh tests/build.sh /tmp/sdweb-sim   # braucht den Quellbaum von 2.T7
python3 tests/run.py /tmp/sdweb-sim        # mit reu dahinter: REU eingeschaltet
python3 tests/c128.py /tmp/sdweb-sim       # ebenso
python3 tests/u9.py          # startet VICE, einzeln mit disk, folder oder idle
```

Benötigt wird der gepatchte Quellbaum in `../kffsd` oder unter `KFF=<Pfad>`. `run.py` prüft den echten Firmwarecode für USB und WLAN mit einer FAT-Karte im Speicher: Größen an den Blockgrenzen, Umlaute, 60 lange Namen, Ersetzen, Abbruch, volle Karte, Schreibfehler, gekippte Bits, verlorene und doppelte Pakete, Zugriffsschutz der Webseite. `c128.py` nimmt zusätzlich die Befehle aus `remote.py` und das echte `remote.s` auf einem nachgebildeten 6502 dazu.

`u9.py` prüft U9 in VICE, mit einem Ordner und mit einer nachgebildeten 1571. Der Teil `disk` ist dort unzuverlässig: In den meisten Läufen riss die Verbindung beim Schreiben ab, die Ursache ist nicht sicher geklärt. Vermutet wird die serielle Karte des Testaufbaus, die per NMI in den Busverkehr platzt. Das KFF2 löst keinen NMI aus, und am echten C128 lief dieselbe Folge mit dem SD2IEC durch.

Auch der ROM-Teil und die Regel für den F6-Start laufen darin mit.

Diese Tests ersetzen keine Hardware. Was am echten C128 geprüft ist, steht oben unter Stand.

## Sicherheit

Die Seite ist nur auf dem Mac selbst erreichbar (127.0.0.1) und prüft Host, Herkunft und ein Sitzungskennwort. Dateien mit Punkt am Anfang, versteckte und schreibgeschützte Dateien werden nicht angefasst, also auch nicht die Einstellungen des KFF2. Der WLAN-Weg läuft unverschlüsselt über REMOTE128, siehe dort.
