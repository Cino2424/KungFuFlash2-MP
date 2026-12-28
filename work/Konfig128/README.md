# KONFIG128 · Eine Textdatei für alle Einstellungen

`C128.TXT` im Hauptordner der KFF2-Karte sagt dem C128, welchen Rechner er anruft und mit welchem Code. Zum Ändern reicht ein Texteditor, neu gebaut oder geflasht wird nichts.

```
SERVER=192.168.0.10       # Rechner mit den Diensten, Mac oder Raspberry Pi
PORT=6431                 # und die nächsten zwei
CODE=12345678             # acht Ziffern, für jeden C128 eigene
ESP=192.168.0.20          # Adresse des ESP32
```

**Teststand (28.12.2026):** Mit dem echten Registercode der KFF2-Firmware auf dem Mac und im VICE-C128 geprüft. Am echten C128DCR (2.T8) startet das ROM aus v1.0 ohne eingebaute Adresse nach dem Aus- und Einschalten, nimmt `SERVER`, `PORT` und `CODE` aus `C128.TXT` und verbindet sich. Fehlende und kaputte Dateien sind dort nicht geprüft.

## Einrichten

1. `python3 konfig.py neu ESP=<Adresse des ESP32>` legt `work/C128.TXT` an, mit der Adresse dieses Rechners und einem zufälligen Code. Laufen die Dienste woanders, `SERVER=<Adresse>` dazuschreiben. Gibt es schon einen Code in `work/Remote128/.env.token`, wird er übernommen.
2. Die Datei auf die KFF2-Karte kopieren, neben `REMOTE128.ROM`.
3. Die Dienste am Mac oder Pi lesen dieselbe Datei neben den Modulen (`work/C128.TXT`, auf dem Pi `~/c128/C128.TXT`). Aufrufe mit `--mac` und `--esp` gehen vor.

**Adresse ändern:** `python3 konfig.py setzen SERVER=<Adresse>`, dieselbe Zeile in der Datei auf der Karte ändern, C128 aus- und einschalten. Auf dem Pi danach `sh install.sh` erneut ausführen. Am besten bekommen der Rechner und der ESP32 im Router feste Adressen, dann ändert sich nichts von selbst.

## Regeln

- Groß- und Kleinschreibung, Leerzeichen, Reihenfolge und Zeilenenden (Mac, Windows) sind egal. Hinter `#` oder `;` steht ein Kommentar. Bei doppelten Zeilen gilt die letzte.
- `SERVER` und `ESP` sind Adressen aus vier Zahlen, keine Namen. `PORT` liegt zwischen 1024 und 65279. REMOTE128 nimmt diesen Port, das Netzlaufwerk den nächsten, Spiele den übernächsten.
- Der C128 liest die ersten 1024 Zeichen.
- **Eine fehlende oder kaputte Datei hält den C128 nicht auf.** Falsche Zeilen gelten nicht, dafür die eingebaute Vorgabe. Auf dem Bildschirm steht dann `C128.TXT: FEHLERHAFTE ZEILE`. Ohne Vorgabe und ohne Datei steht dort `SERVER UND CODE FEHLEN`, REMOTE128 startet nicht und BASIC läuft normal. Antwortet die SD-Karte gar nicht, geht es nach etwa vier Sekunden weiter.
- Eine lesbare, aber falsche Adresse kann der C128 nicht erkennen. Er versucht sie dann weiter, BASIC läuft daneben.

## Wer was liest

| Programm | Reihenfolge |
|---|---|
| REMOTE128 (ROM und PRG) | C128.TXT, dann Vorgabe |
| NETZ128, VIER128, MINI128 | REMOTE128 im Speicher, dann C128.TXT, dann Vorgabe |
| `remote.py`, `netz.py`, SDWeb, `install.sh` | C128.TXT neben den Modulen, dann `.env.token` für den Code |

`umschalten.py` aus Pi128 ändert weiter nur das laufende REMOTE128. NETZ128 und VIER128 gehen beim nächsten Start mit.

Nötig ist KFF2-Firmware ab 2.T6. Mit älterer gilt die Vorgabe.

**WLAN:** Name und Passwort stehen nicht in dieser Datei, sondern im ESP32, damit das Passwort nicht lesbar auf der Karte liegt. Eintragen mit `python3 ../Link14/wlan.py` über USB (DevKit, S3) oder am C128 mit T80: `AT+WIFI=1`, `AT+JOIN=<Name>`, `AT+SAVE`.

## Der Code

Er steht lesbar in `C128.TXT`, also hat ihn jeder, der die Karte oder eine Kopie davon in die Hand bekommt. Auch über das Heimnetz geht er unverschlüsselt.

- Wer ihn kennt **und** im selben Netz den Rechner aus `SERVER` ersetzt, etwa über dessen Adresse, steuert den C128: Bildschirm mitlesen, tippen, Speicher ändern, Programme starten, Dateien auf der KFF2-Karte ändern.
- Wer ihn kennt und die Adresse des ESP32 übernimmt, liest und ändert den freigegebenen Ordner des Netzlaufwerks.
- `remote.py` schickt den Code als Erstes an die Adresse des ESP32. Wer diese Adresse im Heimnetz übernimmt, bekommt ihn also zugeschickt.
- Aus dem Internet geht das nicht, solange im Router kein Port freigegeben ist. **Nie freigeben.**

Deshalb für jeden C128 einen eigenen Code, `konfig.py neu` würfelt ihn. `C128.TXT` nicht weitergeben und nicht in Git aufnehmen. Nach einem Verlust `konfig.py setzen CODE=<acht neue Ziffern>`, die Datei auf der Karte ersetzen und die Dienste neu starten.

## Bauen und prüfen

Die `build.sh` von Remote128 und Net128 bauen Adresse und Code aus `work/C128.TXT` oder `HOST=<Adresse>` als Vorgabe ein. **Mit `NEUTRAL=1` ist nichts Persönliches enthalten, nur so veröffentlichen.** VIER128 und MINI128 sind ohne `HOST=` immer neutral.

`KFF=<Quellbaum mit 2T6.patch> sh tests/run.sh` braucht cc65, VICE und einen C-Compiler. `tests/konfig.py` prüft das Lesen von der Karte auf einem nachgebildeten 6502, auch mit kaputten, zu langen und zufälligen Dateien, und vergleicht jedes Ergebnis mit `konfig.py`. `tests/vice.py` startet die Programme im Emulator, dort steckt die Datei im Programm.

## Für später

- `C128.TXT` auf der Webseite ausfüllen.
- Braucht neue ESP-Firmware: `SERVER` als Name (`c128.local`) oder automatisches Finden, WLAN-Einrichtung mit dem Handy.
- Braucht neue Fassungen von REMOTE128, NETZ128 und Diensten: Anmeldung mit Zufallszahl **und** langem Schlüssel, damit nichts Brauchbares mehr offen über das Netz geht. Mit acht Ziffern brächte sie nichts, die sind in Sekunden durchprobiert.
