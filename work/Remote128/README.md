# REMOTE128 · Dauerhafte Fernsteuerung für den C128DCR

REMOTE128 bleibt neben BASIC 7.0 im Speicher und läuft im System-Interrupt. Der Mac kann damit den Bildschirm sehen, tippen, Programme laden und starten, sie mit RUN/STOP abbrechen, Speicher lesen und schreiben, Register anzeigen, Haltepunkte setzen und nach vielen Abstürzen zu BASIC zurückkehren. Benötigt werden KFF2 mit 2.T1 und ESP-Firmware 1.4, geflasht wird nichts.

**Teststand am echten C128DCR (27.12.2026):** Verbindung über KFF2 2.T1 mit ESP 1.4 und 1.5, 80-Zeichen-Bildschirm, Tippen (im Mittel etwa 0,1 s bis zum Bild), 3000 Bytes schreiben (1,8 KB/s) und fehlerfrei zurücklesen, BASIC- und Maschinenprogramm laden und starten, RUN/STOP, Haltepunkt, Einzelschritte, Rückkehr aus Endlosschleife und BRK-Absturz, Neuverbindung nach Neustart des Mac-Dienstes. Mit ESP 1.5 zusätzlich: Start mit RUN nach Aus- und Einschalten ohne T80, FAST, 40 Zeichen und der Warmstart über $0A00 (per SYS ausgelöst, nicht mit den Tasten STOP/RESTORE). Haltepunkte, Einzelschritte und Rückkehr nach Abstürzen liefen mit der vorherigen Fassung. Nur im Emulator geprüft ist der Autostart von Diskette.

## Einrichten

1. Adresse und Code in `work/C128.TXT` festlegen, siehe [Konfig128](../Konfig128/README.md), und die Datei in den Hauptordner der KFF2-Karte kopieren. Dann in work/Remote128 `sh build.sh`. Dieselben Werte stecken danach als Vorgabe in den Dateien unter bin/, deshalb werden sie nicht versioniert. Sie gelten, wenn `C128.TXT` fehlt oder fehlerhaft ist. `NEUTRAL=1 sh build.sh` baut ohne Vorgabe.
2. Auf dem Mac `python3 remote.py serve` starten. Adresse des ESP, Port und Code kommen aus `work/C128.TXT`, `--mac` und `--esp` gehen vor. Der Dienst nimmt auf TCP 6431 nur Verbindungen vom ESP an.
3. C128 wie gewohnt vorbereiten: KFF2 ohne REU (ab 2.T7 auch mit), F6, 80 Zeichen, SLOW, WLAN mit T80 verbinden, T80 beenden.
4. `bin/REMOTE128.prg` laden und starten, zum Beispiel vom SD2IEC mit `RUN"REMOTE128",U9`. Findet das SD2IEC die Datei so nicht, `RUN"REMOTE128.PRG",U9` verwenden. Ein BASIC-Programm im Speicher wird dabei ersetzt. Der C128 wählt den Mac selbst an und versucht es nach einem Abbruch alle paar Sekunden erneut.

`bin/REMOTE128.d64` enthält einen Bootsektor. Auf eine Diskette in Laufwerk 8 geschrieben startet REMOTE128 beim Einschalten von selbst. Die ESP-Firmware 1.4 hält das WLAN-Passwort nur im RAM, nach einem ESP-Neustart ist wieder T80 nötig. Ab 1.5 speichert AT+SAVE den Zugang dauerhaft.

Erscheint `KFF2 NICHT IM T80-MODUS, F6 DRUECKEN` statt `REMOTE128 AKTIV`, fehlen die T80-Register an $DE08. Das passiert zum Beispiel, wenn zuletzt ein C64-Spiel über das KFF2 gestartet wurde. Dann im KFF2-Menü F6 drücken (REU aus) und REMOTE128 erneut starten. Es wird in diesem Fall nichts eingehängt.

`SYS4867` beendet REMOTE128, `SYS4864` startet es wieder, solange es noch im Speicher steht. Ohne vorheriges Laden führt `SYS4864` in den Monitor. **Vor T80, VDC128, LAB128, DEBUG128 und den Link128-Programmen immer `SYS4867` eingeben**, denn sie benutzen dieselbe Schnittstelle.

`bin/REMOTE128.rom` ist dieselbe Fassung als Funktions-ROM für die vorbereitete KFF2-Firmware 2.T4. Damit startet REMOTE128 beim Einschalten von selbst, siehe [kff/README.md](../../kff2/README.md). Auf echter Hardware ist das noch nicht geprüft.

## Reaktionszeit

`python3 remote.py tempo` misst sie, tippt dabei Zeichen am Cursor und löscht sie wieder. Am echten C128DCR (27.12.2026, KFF2 2.T6, ESP 1.6):

| | vorher | jetzt |
|---|---|---|
| Befehl und Antwort, 40 Zeichen | 45 ms | 33 ms |
| Taste bis Bild, 40 Zeichen, fast leerer Bildschirm | 88 ms | 53 bis 56 ms |
| Ganzes Bild, 40 Zeichen, fast leer | 1,5 s | 1,0 bis 1,1 s |
| Taste bis Bild, 80 Zeichen, voll beschrieben | nicht gemessen | 110 ms |
| Ganzes Bild, 80 Zeichen, voll beschrieben | nicht gemessen | 1,7 s |

Die Baudrate ändert daran fast nichts, gewartet wird auf den 50-Hz-Takt. REMOTE128 sendet eine Bildzeile jetzt schon im Takt, in dem es sie liest, fragt erst nach zwei Zeilen wieder nach Befehlen, nimmt nach einer Taste zuerst die Cursorzeile und wartet eine Sekunde lang im selben Takt auf die Antwort. Ändert sich viel auf dem Bildschirm, bekommt ein laufendes Programm dafür weniger Rechenzeit: im nachgebildeten C128 belegt REMOTE128 beim Aufbau eines 80-Zeichen-Bildes bis zu 60 statt 40 Prozent.

`bin/REMOTE128.d64` liest `C128.TXT` beim Start über den Bootsektor nicht, dort gilt die Vorgabe.

`python3 remote.py update` tauscht das laufende REMOTE128 bei READY gegen die gebaute Fassung, behält Adresse, Port und Code, ohne Neustart und ohne die Verbindung zu lösen. Nach dem Aus- und Einschalten läuft wieder die Fassung aus der `REMOTE128.ROM` auf der Karte. Dort liegt seit dem 27.12.2026 diese Fassung, zurückgelesen und verglichen. Die vorherige heißt auf der Karte `REMOTE128.ALT`. Nach dem Aus- und Einschalten am echten C128 lief diese Fassung, Code byteweise verglichen (27.12.2026).

Kommt REMOTE128 nach dem Einschalten nicht von selbst, startet `BANK13:SYS32768` bei READY es aus dem ROM (im Emulator geprüft). Das KFF2 muss dafür im F6-Modus sein.

## Schnelle Übertragung

`peek`, `poke`, `load`, `save` und `restore` nehmen ab 2 KB am Stück für RAM in Bank 0 von selbst den schnellen Weg, der Aufruf bleibt gleich. Gemessen am echten C128DCR (27.12.2026, KFF2 2.T5, ESP 1.5, 115200 Baud): 16 KB schreiben 7,3 bis 7,9 KB/s, lesen 4,9 bis 5,1 KB/s, 28 Durchgänge mit Rücklesen ohne Fehler. Vorher waren es beim Schreiben 1,8 KB/s.

- Der Mac legt dafür eine Routine (`src/turbo.s`) in die Puffer von REMOTE128 ab `$0C00` und lenkt Befehl 9 kurz auf sie um. Das ROM auf der Karte bleibt, wie es ist. Adressen sucht er im laufenden Programm, passt es nicht, bleibt es beim alten Weg.
- Je 16 KB stehen die Interrupts etwa zwei Sekunden still, laufende Programme also auch.
- `$D000` bis `$DFFF`, `$0C00` bis `$0DFF`, `$FF00` bis `$FF04`, beim Schreiben auch alles unter `$0400` und `$1300` bis `$1BFF`, Bank 1 und kleine Mengen laufen wie bisher.
- Bei einem beschädigten Paket oder einem hängenden Mac bricht der C128 ab und verbindet sich neu.
- **Höhere Baudrate:** Einmal je Verbindung versucht der Mac 460800, dann 230400 Baud. Dazu braucht es KFF2 ab 2.T6 und ESP ab 1.6, sonst bleibt es bei 115200. Nach Abbruch oder Reset fallen beide Seiten von selbst zurück, der ESP nach drei Sekunden ohne gültiges Paket. Gemessen am echten C128DCR (KFF2 2.T6, ESP 1.6, 460800 Baud): 16 KB schreiben 10,1 bis 11,6 KB/s, lesen 5,1 bis 5,5 KB/s, 46 Durchgänge mit Rücklesen ohne Fehler. Die Ausweichstufen und der Rückfall sind nur im nachgebildeten C128 geprüft. ESP 1.7 liest ganze Pakete statt einzelner Zeichen. Gemessen am echten C128DCR (27.12.2026, KFF2 2.T7, ESP 1.7, 460800 Baud, Dienst auf dem Pi): 16 KB lesen 6,4 bis 6,5 KB/s, schreiben 11,0 bis 11,8 KB/s, 13 Durchgänge mit Rücklesen ohne Fehler. Mit 1.6 las der Pi 5,5 KB/s.

## Befehle

`python3 remote.py help` zeigt alle Befehle. Beispiel für einen Testlauf:

```sh
python3 remote.py run spiel.prg
python3 remote.py kff /C128/OKEY.D64   # von der KFF2-Karte, C128 oder C64 wird erkannt, braucht ../SDWeb
python3 remote.py wait "score" 20
python3 remote.py type "{down}{return}"
python3 remote.py screen
```

- `run` startet BASIC-Programme ab $1C01 mit RUN. Andere startet es mit SYS, ab $4000 in Bank 0, weil dort in Bank 15 das ROM liegt. In Bank 0 sind Kernal und I/O nicht eingeblendet.
- `type` schreibt Kleinbuchstaben wie ungeshiftete Tasten. Sondertasten stehen in geschweiften Klammern. Die Zeichen gehen in den Tastaturpuffer. Programme, die die Tastaturmatrix oder den Joystick direkt abfragen, sehen sie nicht.
- `pause`, `break`, `step`, `go`, `until` und `regs` bilden den Debugger. Haltepunkte sind BRK-Befehle und nur im RAM möglich. JSR ins ROM zählt als ein Schritt.
- `basic` bricht auch eine Endlosschleife ab. Der Speicherinhalt bleibt erhalten.
- `save` und `restore` sichern Speicherbereiche als PRG.
- `peek` und `save` lesen mit `u32` als Bank das interne ROM ab $8000. $FF00 bis $FF04 zeigen dabei MMU-Register.
- `quiet` schaltet die Bildschirmabfrage ab, `refresh` wieder ein.

## Grenzen

- Belegt sind $1300 bis $1BFF, $0C00 bis $0DFF (RS-232-Puffer) und $03E4 bis $03EE, jeweils in Bank 0 oder im gemeinsamen RAM. Programme, die diese Bereiche oder die Vektoren $0314, $0316, $0328 und $0A00 überschreiben, beenden die Fernsteuerung.
- Vor jeder Anwahl sendet REMOTE128 ein Auflegen an das Textmodem im ESP. Das entfernt Störzeichen vom Einschalten und beendet eine dort noch offene Verbindung.
- Nach Reset, gesperrten Interrupts, einem CPU-Stillstand oder dem Wechsel in den C64-Modus ist der C128 nicht mehr erreichbar. STOP/RESTORE übersteht REMOTE128.
- Der Bildschirmabgleich kostet Rechenzeit, zeitkritische Programme laufen langsamer. Übertragen werden Text und Attribute, keine Grafik.
- REMOTE128 lässt den VDC in Ruhe, wenn der unterbrochene Code gerade ein VDC-Register anspricht. Erkannt wird das an den nächsten neun Programmbytes. Eigene VDC-Routinen mit anderem Aufbau können gestört werden, dann `quiet` verwenden.
- Im 40-Zeichen-Modus wird der Textbildschirm ab $0400 gelesen.
- Die Verbindung ist unverschlüsselt. Der Kopplungscode schützt nicht gegen Mithören oder Manipulation. Wer sie kontrolliert, kann beliebigen Code auf dem C128 ausführen. Nur im eigenen Heimnetz verwenden, keine Portweiterleitung. Anders als LAB128 fragt REMOTE128 nicht vor jeder Sitzung nach. Es überträgt alles, was auf dem Textbildschirm steht.
- Befehle nimmt der Mac nur über einen Socket im Benutzerordner an, auf den kein anderer Benutzer zugreifen darf.

## Protokoll auf TCP 6431

Der Mac sendet zuerst den Code, der C128 antwortet mit `INFO`. Danach gilt in beide Richtungen: Befehl, Länge, Daten. Der Mac wartet jede Antwort ab.

| Nr. | Befehl | Daten | Antwort |
|---|---|---|---|
| 1 | INFO | | Version, Halt, Modus, Zeile, Spalte, Tasten im Puffer |
| 2 | PEEK | Adresse, MMU, Anzahl bis 231 | Bytes |
| 3 | POKE | Adresse, MMU, Bytes | Summe der zurückgelesenen Bytes |
| 4 | KEYS | PETSCII | Zahl der angenommenen Zeichen |
| 5 | STOP | | |
| 6 | REGS | | Halt, Stackzeiger, MMU, Y, X, A, P, PC |
| 7 | SCAN | 0 aus, 1 ein und Vollbild | |
| 8 | GO | | |
| 9 | PAUSE | | |
| 16 | Bildzeile, ungefragt | Zeile, Breite, gepackte Zeichen und Attribute | |
| 127 | Ablehnung | | |

## Prüfen

`sh tests/run.sh` führt die Hosttests aus und startet danach viermal VICE, einmal davon mit REU. `tests/kffrom.sh` prüft den ROM-Teil der KFF2-Firmware 2.T3 und braucht den gepatchten Quellbaum. `tests/regs.py` rechnet das residente Programm auf einem nachgebildeten 6502 mit den KFF2-Registern $DE08 bis $DE0A durch und prüft Speicherzugriffe, Stack und Laufzeit. Benötigt werden cc65, VICE, ein C++-Compiler und Python 3. `src/remote.s` wird dafür mit `VICE` übersetzt. Eine emulierte serielle Karte ersetzt dann die KFF2-Register, `tests/bridge.cpp` den ESP. Geprüft werden Autostart, Tippen, Speicher in allen Bänken, BASIC- und Maschinenprogramme, STOP, Haltepunkte, Einzelschritte, Rückkehr aus Endlosschleife und Absturz, Warmstart, FAST, 40 Zeichen, vollständiges Bild, beschädigte Antwort und Verbindungsabbruch. Das Zeitverhalten von KFF2 und C128-Bus ist damit nicht geprüft.
