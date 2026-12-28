# NET128 · BBS-Terminal und Netzlaufwerk für den C128

Zwei native Programme für BASIC 7.0, beide ohne neue Firmware für KFF2 (ab 2.T1, F6, REU aus) und ESP32 (ab 1.4 mit angemeldetem WLAN).

**Teststand 27.12.2026:** im VICE-C128 mit nachgebildetem KFF2 und ESP32 geprüft, TERM128 dabei an echten BBS (Vertrauen, Blackflag, Xibalba, RetroCampus, Level 29). Am echten C128DCR (KFF2 2.T6, ESP 1.6), vom Mac aus gestartet: Testanrufe bei 20 For Beers, Blackflag und Particles, Bildschirm richtig, Fernsteuerung kam jedes Mal von selbst zurück. Mit NETZ128 dort DIRECTORY, RUN, BLOAD (30.000 Bytes in 8,7 s, zurückgelesen und gleich), DSAVE, DVERIFY, SCRATCH, D64 öffnen, Dateien schreiben und lesen. Dort noch nicht geprüft: Tippen während eines Anrufs, Speichern des Telefonbuchs. Beide Programme liegen seit dem 27.12.2026 im Ordner `C128` der KFF2-Karte und starten dort aus START128 (TERM128 im Speicher gleich der Datei). START128 liegt auf dem SD2IEC und startet bei READY mit `RUN"START128",U9`, ohne Mac. Dort heißt die Datei `START128` ohne `.PRG`, sonst findet der Befehl sie nicht. Nach einem neuen Bau mit SDWeb neu auf die Karte kopieren.

Beide Programme benutzen dieselbe serielle Schnittstelle wie [REMOTE128](../Remote128/README.md), der ESP32 hält nur eine Verbindung. Sie nehmen sie sich deshalb nur, solange sie sie brauchen. Danach wählt sich REMOTE128 von selbst wieder ein, nach dem Auflegen in etwa 10 Sekunden, nach einem kurzen Dateizugriff in 4 bis 10. Während eines Anrufs oder solange Dateien auf dem Netzlaufwerk offen sind, ist der C128 vom Mac aus nicht erreichbar.

`sh build.sh` baut beides nach `bin/`, eine andere Laufwerksnummer als 11 mit `DEV=<Nummer>`. Adresse, Port und Code nimmt NETZ128 vom laufenden REMOTE128, sonst aus `C128.TXT` auf der KFF2-Karte, sonst gilt die eingebaute Vorgabe, siehe [Konfig128](../Konfig128/README.md).

## TERM128

`RUN"TERM128"` zeigt das Telefonbuch. RETURN ruft an, W eine andere Adresse. S speichert das Telefonbuch als Datei `TELEFONBUCH` auf Laufwerk 8 oder 9, beim Start sucht TERM128 sie auf dem Startlaufwerk, dann auf 9 und 8. V zeigt den letzten Bildschirm noch einmal, T legt nach 20 Sekunden von selbst auf.

Startet man TERM128 aus dem 40-Zeichen-Bild, steht dort „TERM128 LAEUFT. BITTE AUF DEN 80-ZEICHEN-BILDSCHIRM SCHAUEN.“ Beim Beenden verschwindet der Hinweis wieder, der übrige Text bleibt. Im VICE-C128 und am echten C128 geprüft. NETZ128 schreibt auf den Bildschirm, von dem es gestartet wurde, und braucht keinen Hinweis.

| Anzeige | Wofür |
|---|---|
| ANSI 80 | Mailboxen mit ANSI-Grafik, 80 × 25, eigener CP437-Zeichensatz |
| PETSCII 80 | PETSCII-Boards mit 80 Spalten |
| PETSCII 40 | Boards für den C64, 40 Spalten in der Bildmitte |

Im Anruf:

- Zweimal RUN/STOP kurz nacheinander legt auf. Einmal sendet CTRL-C.
- Nach zehn Minuten ohne Zeichen von beiden Seiten legt TERM128 auf, damit die Fernsteuerung zurückkommt.
- ANSI: Cursortasten, HOME, ESC, TAB, CTRL-Buchstaben, F1 bis F8. DEL sendet Backspace. C= Q, C= W und C= E ergeben `}`, `{` und `~`, SHIFT − ergibt `|`. Umlaute lassen sich nicht senden.
- PETSCII: alle Tasten unverändert.

Telnet erkennt TERM128 selbst. Den Namen löst es über TCP bei 1.1.1.1 auf, sonst bei 8.8.8.8.

**Grenzen:** Der VDC hat nur eine Hintergrundfarbe für den ganzen Bildschirm. Farbiger Hintergrund erscheint als inverse Schrift, dunkles Blau, Rot und Violett dabei heller. Halbe Blöcke mit zwei Farben zeigen nur ihre Vordergrundfarbe. Kein XMODEM, kein ANSI-Ton, kein SSH. Telnet ist unverschlüsselt, dort kein Passwort verwenden, das auch woanders gilt.

## NETZ128

Auf dem Mac `python3 netz.py` starten. Es gibt den Ordner `~/C128-Netz` frei, ein anderer geht als Argument. Auf dem C128 `RUN"NETZ128"`, danach ist der Ordner Laufwerk 11:

```
DIRECTORY U11
DLOAD"NAME",U11       RUN"NAME",U11
DSAVE"NAME",U11       DSAVE"@NAME",U11 ersetzt
SCRATCH"NAME",U11     RENAME"ALT" TO "NEU",U11
OPEN1,11,15,"CD:ORDNER":CLOSE1     CD_ eine Ebene zurück, CD// ganz nach oben
```

- D64, D71 und D81 öffnet `CD:` wie einen Ordner, darin nur lesend. `MD:NAME` legt einen Ordner an.
- `OPEN`, `INPUT#`, `GET#`, `PRINT#` und `DS$` funktionieren, auch mit mehreren Dateien gleichzeitig.
- Gelöschtes und Ersetztes verschiebt der Mac in den Ordner `.geloescht`.
- `SYS2819` schaltet ab. `SYS2816` schaltet wieder ein, das ist auch nach RUN/STOP-RESTORE nötig. Nach Aus- und Einschalten NETZ128 neu starten.

**Grenzen:** Belegt sind $0B00 bis $0BFF und $F000 bis $FEFF in Bank 0. Programme, die das überschreiben oder das Laufwerk an den Kernal-Vektoren vorbei ansprechen (Schnelllader, Direktzugriffe `U1`, `B-P`, `M-R`, `BOOT`), funktionieren damit nicht. Kein REL. Im C64-Modus gibt es das Laufwerk nicht.

**Sicherheit:** Der Dienst nimmt nur Verbindungen von der Adresse des ESP32 mit dem Code aus `C128.TXT` an (ältere Fassungen mit dem aus `.env.token`) und verlässt den freigegebenen Ordner nicht. Die Übertragung ist unverschlüsselt, nur im Heimnetz verwenden. `bin/NETZ128.prg` enthält den Code und bleibt unversioniert.

### Protokoll auf TCP 6432

Der C128 sendet acht Zeichen Code, der Mac antwortet mit 1. Danach Aufträge aus Buchstabe, Kanal, Länge und Daten: `O` öffnen, `C` schließen, `R` lesen (Antwort Anzahl, Ende, Daten), `U` Länge Bytes zurückgeben, `W` schreiben, `L` ganze Datei (Antwort Fehler, drei Bytes Größe ohne Ladeadresse, Datei). Fehlernummern wie bei einem Laufwerk.

## Prüfen

`sh tests/run.sh` führt alle Tests aus, etwa zwei Minuten: `host.c` (ANSI, Telnet, DNS), `link.py` (Registerzugriffe auf einem nachgebildeten 6502), `server.py` (Dienst), `term.py` und `netz.py` (VICE, auch neben REMOTE128), `schirm.py` (VICE, Hinweis auf dem 40-Zeichen-Bild). Benötigt cc65, VICE, einen C- und C++-Compiler und Python 3. Das Zeitverhalten von KFF2 und C128-Bus ist damit nicht geprüft.
