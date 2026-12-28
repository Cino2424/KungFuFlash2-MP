# DIENSTE · Windows, macOS und Raspberry Pi

Fernsteuerung, Webseite, Netzlaufwerk 11 und Spielserver mit einem Programm einrichten, starten, beenden und entfernen. Es bringt nichts weiter mit als Python und lädt nichts nach.

## Voraussetzungen

| | nötig |
|---|---|
| alle | KFF2 und ESP32 fertig eingerichtet, der Rechner im selben Heimnetz, Adresse des ESP32 |
| Windows 10/11 | [Python](https://www.python.org/downloads/) ab 3.9 |
| macOS | Python ab 3.9 von python.org oder Homebrew, oder das aus den Xcode-Befehlszeilenwerkzeugen |
| Raspberry Pi | Raspberry Pi OS oder Debian mit systemd, Python ist dabei, `sudo` |

Das Paket vorher an einen festen Platz entpacken, etwa direkt in den Benutzerordner. Auf dem Mac nicht in Schreibtisch, Dokumente oder Downloads, sonst geht der Autostart nicht.

## Einrichten und starten

1. **Windows:** `Windows.bat` doppelt anklicken. Warnt Windows vor dem unbekannten Programm: Weitere Informationen, Trotzdem ausführen.
   **macOS:** `Mac.command` doppelt anklicken. Blockiert macOS die Datei, im Terminal `sh ` tippen, die Datei ins Fenster ziehen und RETURN drücken.
   **Raspberry Pi:** `sh RaspberryPi.sh`
2. Beim ersten Mal fragt das Programm nach der Adresse des ESP32, dem Ordner für Laufwerk 11 und ob der Spielserver mitlaufen soll. Es würfelt einen eigenen Code und legt `C128.TXT` an.
3. **`C128.TXT` in den Hauptordner der KFF2-Karte kopieren**, den Ort zeigt das Programm an. C128 aus- und einschalten.
4. Auf Windows die Frage der Firewall für **private** Netzwerke erlauben, für öffentliche nicht. Das WLAN muss in Windows als privates Netzwerk eingestellt sein. Auf dem Mac eingehende Verbindungen für Python erlauben, falls macOS fragt.

Auf Windows und macOS öffnet sich danach http://127.0.0.1:8087/, erreichbar nur an diesem Rechner. Auf dem Raspberry Pi legt man am Ende ein Passwort fest und ruft `http://<Adresse des Pi>:8087/` im Heimnetz auf.

## Bedienen

Derselbe Doppelklick öffnet das Menü. Alles geht auch als Befehl: `Windows.bat start`, `sh Mac.command stop`, `sh RaspberryPi.sh status`.

| Befehl | Wirkung |
|---|---|
| `start`, `stop`, `status` | Dienste starten, beenden, Zustand und Verbindung zum C128 zeigen |
| `web` | Webseite öffnen |
| `einrichten` | Adresse, Ordner oder Spielserver ändern. Der Code bleibt |
| `autostart an`, `autostart aus` | ab der nächsten Anmeldung von selbst starten (Windows, macOS). Auf dem Pi immer an |
| `spiel <Regeln.py>` | Regeldatei eines eigenen Spiels prüfen und einlegen |
| `oeffentlich an`, `oeffentlich aus` | Spielserver für das Internet, TCP 6434 |
| `entfernen` | beenden, Autostart oder Systemdienste entfernen. Danach den Programmordner löschen |

- Das Fenster darf zu, die Dienste laufen weiter bis `stop`, zum Abmelden oder Ausschalten. Schläft der Rechner, ist auch der C128 getrennt.
- Stürzt ein Dienst ab, startet er nach fünf Sekunden neu. Den Grund zeigt `status`, Protokolle liegen in `Dienste/protokolle`.
- Bekommt der Rechner eine andere Adresse, sagt `status` das. Dann neu einrichten und `C128.TXT` auf der Karte ersetzen. Eine feste Adresse im Router erspart das.
- `entfernen` löscht weder `C128.TXT` noch die Dateien von Laufwerk 11.

## Eigene Spiele

Der Spielserver hält Räume, Namen, Chat und Wiederverbindung bereit. Für ein Spiel, bei dem der Server mischt oder Züge prüft, gehört eine Regeldatei dazu, siehe [Baukasten](../Game128/sdk/ANLEITUNG.md). `spiel <Regeln.py>` prüft sie, kopiert sie nach `Game128/server/spiele` und startet den Spielserver neu. Nur Regeldateien einlegen, denen man vertraut, sie laufen als Programm auf diesem Rechner.

Der öffentliche Spielserver ist ausgeschaltet. Er nimmt nur Spiele mit Regeldatei an und braucht im Router eine Freigabe für **TCP 6434 und sonst nichts**. Er ist unverschlüsselt und hat keine Anmeldung. Auf dem Raspberry Pi läuft er abgeschottet als eigener Benutzer, auf Windows und macOS mit den Rechten des angemeldeten Benutzers. Deshalb gehört er besser auf einen Pi.

## Technik

- `c128.py lauf` ist die Aufsicht im Hintergrund, sie startet `remote.py`, `netz.py`, `spiel.py` und `sdweb.py`. Auf dem Pi übernimmt das systemd über [install.sh](../Pi128/README.md).
- Python hat unter Windows keine Unix-Sockets. Befehle gehen dort über einen Port auf 127.0.0.1 mit zufälligem Kennwort aus einer Datei im Benutzerordner (`Konfig128/plattform.py`).
- Autostart: Registrierung `HKCU\…\Run` auf Windows, `~/Library/LaunchAgents/kff2mp.dienste.plist` auf dem Mac. Beides ohne Administratorrechte.
- Die KFF2-Karte per USB geht nur am Mac, über WLAN auf allen.

## Teststand (28.12.2026)

- **macOS:** mit Python 3.15 und 3.9 geprüft: einrichten, starten, beenden, Absturz, belegter Port, Spielserver mit eigener Regeldatei, entfernen. Alles auf 127.0.0.1, ohne C128. Die Autostart-Datei ist geprüft, eine echte Anmeldung nicht.
- **Windows: noch auf keinem PC gelaufen.** Am Mac ist nachgestellt, was Python dort fehlt, damit laufen alle vier Dienste. Ungeprüft: `Windows.bat`, Firewall, Autostart, Beenden mit `taskkill`, Tempo zum C128.
- **Raspberry Pi:** Die Einrichtung ist mit nachgemachtem systemd geprüft. Diese Fassung lief noch auf keinem Pi, die vorige läuft auf einem Pi 4.
- **C128:** Mit dieser Fassung noch nicht am echten C128 geprüft, nur im Emulator VICE.

`sh tests/run.sh` führt die Tests aus.
