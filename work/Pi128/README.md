# PI128 · Die Dienste für den C128 auf dem Raspberry Pi

Fernsteuerung, Webseite, Netzlaufwerk 11 und Spielserver laufen dauerhaft auf dem Pi, der Mac oder PC kann aus sein.

**Teststand (27.12.2026):** Auf dem Pi 4 (Debian 13, Python 3.13) installiert, alle fünf Dienste laufen und brauchen zusammen rund 60 MB. Am echten C128 ohne Kartenänderung zum Pi, zurück zum Mac und wieder zum Pi umgeschaltet. Fernsteuerung und Dateiliste der KFF2-Karte laufen über den Pi, Lesen aus dem Speicher mit 5,5 KB/s wie am Mac. Anmeldung als Hosttest und ohne festgelegtes Passwort am Pi geprüft. Die drei Dateien auf der KFF2-Karte rufen den Pi an, nach dem Aus- und Einschalten meldet sich der C128 dort von selbst. Von Hand geprüft: TERM128, eine Runde Vier gewinnt gegen den Computer, Start von D64 und CRT über die Webseite. Laufwerk 11 mit eigenen Testdateien: DIRECTORY, DSAVE, DVERIFY, RUN, BLOAD (30.000 Bytes, zurückgelesen und gleich) und SCRATCH. Danach zog Laufwerk 11 auf die externe Platte um: Datei über die Webseite hochgeladen, am C128 gestartet, dort gespeichert und auf der Webseite wiedergefunden. Neustart des Pi: Platte und alle fünf Dienste kamen von selbst wieder, der C128 meldete sich ohne Aus- und Einschalten. Laufwerk 11 brauchte drei Anläufe, bis die Platte eingehängt war. Offen: Verhalten bei abgezogener Platte (nur als Hosttest geprüft), Spiel gegen einen Menschen auf der Webseite, Notweg bei ausgefallenem Pi.

## Aufbau

| Dienst | Port | erreichbar für |
|---|---|---|
| `c128-remote` (remote.py) | 6431 | ESP32 |
| `c128-netz` (netz.py) | 6432 | ESP32 |
| `c128-spiel` (spiel.py) | 6433 | ESP32 |
| `c128-web` (sdweb.py) und Spielseite | 8087, 8090 | nur den Pi selbst |
| `c128-tor` (tor.py) | 8087, 8090 | Heimnetz, mit Passwort |

Die Programme sind unverändert. `tor.py` nimmt Aufrufe aus dem eigenen /24-Netz an, verlangt ein Passwort und reicht sie an die Seiten auf 127.0.0.1 weiter. Nach fünf Fehlversuchen pausiert ein Gerät eine Minute. Die Verbindung ist unverschlüsselt, die Ports deshalb nie im Router freigeben. Die Spielseite liegt auf 8090, weil 8088 auf einem Pi oft schon belegt ist.

## Einrichten

1. In `work/C128.TXT` als `SERVER` die Adresse des Pi und als `ESP` die des ESP32 eintragen, siehe [Konfig128](../Konfig128/README.md). Einfacher geht beides mit [Dienste](../Dienste/README.md), die folgenden Schritte sind der Weg von Hand.
2. Den Ordner `work` als `~/c128` auf den Pi kopieren, dann dort in `~/c128/Pi128`: `sh install.sh pruefen` ändert nichts, `sh install.sh` richtet die Dienste ein, `sh install.sh weg` entfernt sie wieder.
3. Laufwerk 11 liegt ohne Angabe in `~/C128-Netz`. Mit `NETZ=/media/Platte/C128 sh install.sh` kommt der Ordner auf eine externe Platte, die Einstellung bleibt bei späteren Aufrufen erhalten. Ist die Platte nicht eingehängt, startet `c128-netz` nicht und versucht es alle fünf Sekunden wieder, die Webseite meldet dann, dass sie fehlt.
4. `python3 tor.py passwort` auf dem Pi legt das Passwort der Webseite fest.

Eine neue Fassung kommt genauso auf den Pi. `RESTART="c128-web" sh install.sh` startet nur den genannten Dienst neu. Protokolle: `journalctl -u c128-remote`.

## Öffentlicher Spielserver

**Freiwillig.** `sh install.sh offen` richtet zusätzlich `c128-offen` ein, `sh install.sh offen-weg` entfernt ihn. Ohne diese Angabe passiert nichts davon. Eine neue Fassung kommt ebenfalls mit `offen` darauf.

- Port 6434 für Mitspieler, ohne Einladung und unverschlüsselt, siehe [Game128](../Game128/README.md). Die Statusseite kommt mit demselben Passwort auf 8091 dazu, dafür startet `c128-tor` neu. 6435 bleibt auf dem Pi.
- Eigener Prozess mit eigenem Benutzer ohne Rechte. Er läuft aus einer Kopie unter `/opt/c128-offen` ohne Kopplungscodes, sieht weder Home-Ordner noch Platten und erreicht im Heimnetz nur den ESP32, auch nicht die anderen Dienste auf dem Pi. Seine Statusseite kommt deshalb über die Socket-Datei `/run/c128-offen/web`.
- Von außen geht erst etwas, wenn im Router **nur TCP 6434** auf den Pi zeigt. Das macht das Skript nicht. 6431 bis 6433, 8087, 8090 und 8091 nie freigeben.
- Abschottung am Pi mit einem Probelauf unter denselben Grenzen geprüft: Router, Mac, Fernsteuerung, Netzlaufwerk, SSH und die Webseiten auf 127.0.0.1 sind gesperrt, ebenso Home-Ordner, Platten und fremde Ports. Die Rechenzeit bleibt bei der Hälfte eines Kerns. Ins Internet kommt der Dienst, das lässt sich für Mitspieler nicht sperren. `MemoryMax` wirkt auf diesem Kernel nicht, der Dienst braucht rund 26 MB.
- Selbsttest von VIER128 am echten C128 auf Port 6434: zwei Runden, kein Abbruch, langsamste Antwort 0,57 s. Der Ping auf der Statusseite stieg dabei von 35 auf rund 190 ms. Er enthält vermutlich die Wartezeit, mit der der ESP32 Empfangenes bestätigt.
- Ein Probelauf mit `systemd-run` und denselben Angaben braucht einen anderen Namen bei `RuntimeDirectory`. Sonst löscht sein Ende `/run/c128-offen`, und die Statusseite ist bis zum Neustart des Dienstes weg.
- Im Heimnetz darf deshalb nur der ESP32 auf 6434, ein anderer Rechner dort kommt nicht an.

## Umschalten

Der C128 ruft genau eine Adresse an. Mac und Pi können sich deshalb nicht um ihn streiten. Sie steht in `C128.TXT` auf der KFF2-Karte, nicht im ESP32. Fehlt die Datei, gilt die Vorgabe in `REMOTE128.ROM`. `NETZ128` und `VIER128` nehmen die Adresse vom laufenden REMOTE128.

- **Auf Probe:** `python3 umschalten.py <Adresse>` auf dem verbundenen Rechner, bei READY am C128. Das ändert vier Bytes im Speicher des C128 und verbindet ihn mit `SYS4867:SYS4864` neu. Der alte Dienst darf weiterlaufen. Nach dem Aus- und Einschalten gilt wieder die Karte. Wartet am Ziel kein Empfänger, ändert es nichts.
- **Entwickeln am Mac:** Dort `python3 remote.py serve` starten, auf dem Pi `python3 ~/c128/Pi128/umschalten.py <Mac-Adresse>` ausführen. Danach arbeiten alle Werkzeuge am Mac wie gewohnt. Zurück mit `umschalten.py <Pi-Adresse>` am Mac.
- **Dauerhaft:** `SERVER` in `C128.TXT` auf der Karte ändern, C128 aus- und einschalten. Auf dem Pi nach einer neuen Adresse `sh install.sh` erneut ausführen. Solange auf der Karte noch Fassungen ohne `C128.TXT` liegen, die Dateien aus `bin/karten/` kopieren, die bisherigen vorher sichern.
- **Pi ausgefallen, Karte schon umgestellt:** Den Pi ausschalten, dann übernimmt der Mac dessen Adresse mit `sudo ifconfig en0 alias 192.168.0.10 255.255.255.255` und `python3 remote.py serve --mac 192.168.0.10`. Rückgängig mit `sudo ifconfig en0 -alias 192.168.0.10`. Nicht geprüft.

## Grenzen

- `KFF2-Karte (USB)` geht nur am Mac.
- `remote.py` sorgt nur auf dem Mac für sofortige TCP-Bestätigungen. Beim Lesen aus dem C128 war der Pi trotzdem gleich schnell, Schreiben ist nicht gemessen.
- Die Speichergrenze `MemoryMax` wirkt auf diesem Pi nicht, sein Kernel verwaltet Speicher nicht je Dienst.
- Netzlaufwerk und Spielserver zeigt die Webseite nur an, beendet werden sie mit `systemctl`.
- Meldungen der Programme sprechen weiter vom Mac.

## Tests

`sh tests/run.sh`, benötigt cc65, VICE und einen C++-Compiler.
