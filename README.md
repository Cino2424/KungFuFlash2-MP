# Kung Fu Flash 2 MP

Bringt einen Commodore 128 mit [Kung Fu Flash 2](https://codeberg.org/KimJorgensen/KungFuFlash2) und einem ESP32 ins WLAN. Damit lässt er sich im Browser bedienen, Dateien landen ohne Umstecken auf der SD-Karte, C128-Programme starten aus dem KFF2-Menü. Dazu kommen BBS-Terminal, Netzlaufwerk und ein Spieleserver für eigene Spiele.

**Inoffizielle, veränderte Fassung.** Nicht von den Autoren von Kung Fu Flash 2, bitte dort keine Fehler melden. Benutzung auf eigene Gefahr.

- **[Anleitung](ANLEITUNG.md)**: alles von der Verkabelung bis zur Fehlersuche
- **[Lizenzen und Dank](LIZENZEN.md)**

## Neu: C128-Programme und DNP direkt aus dem KFF2-Menü

Beides geht mit dem Original und mit „enhanced“ nicht.

- **C128-Programme starten.** Programm im Menü des KFF2 auswählen, RETURN drücken, es startet im C128-Modus. Das geht direkt von der SD-Karte und aus D64, D71, D81 und DNP. Das Programm kann danach weitere Dateien **nachladen und speichern**.
- **DNP-Abbilder öffnen.** Das Menü zeigt sie samt Unterordnern an und startet Programme daraus.

**Grenzen:** DNP geht nur lesend. Als C128-Programm zählt die Startadresse $1C01, alles andere startet wie gewohnt im C64-Modus. Schnelllader und Bootdisketten ohne ein solches Programm gehen nicht. Der Start aus D81 ist noch nicht am echten C128 geprüft.

## So sieht es aus

**Debugger im Browser**, links der Bildschirm des C128, rechts das angehaltene Programm mit Registern, Befehlen und Speicher

![Weboberfläche mit dem Bildschirm des C128 und einem angehaltenen Maschinenprogramm](bilder/debugger.jpg)

**Dateien auf der SD-Karte im KFF2**, ohne sie herauszunehmen

![Dateiliste der SD-Karte in der Weboberfläche](bilder/dateien.jpg)

**TERM128**, das BBS-Terminal für den 80-Zeichen-Bildschirm, während einer Verbindung und mit seinem Telefonbuch

![TERM128 mit einer Mailbox verbunden, Menü in ANSI-Farben](bilder/bbs.png)

![Telefonbuch von TERM128](bilder/term128.png)

**Spielräume**, hier im Beispielspiel aus dem Baukasten

![Raumliste am C128 mit offenen Räumen und einem Raum mit Passwort](bilder/raeume.png)

Die Bilder stammen aus einer Testumgebung mit Emulator und Beispieldateien. Mailbox und Mitspieler darin sind erfunden.

## Vergleich mit der Originalfirmware

Kung Fu Flash 2 MP baut auf der Fassung „enhanced“ von r107sl auf, und die wiederum auf dem Original von Kim Jørgensen. Damit klar bleibt, was von wem stammt, stehen alle drei nebeneinander.

| | [Original](https://codeberg.org/KimJorgensen/KungFuFlash2) 2.07 | [enhanced](https://codeberg.org/r107sl/KungFuFlash2) 2.07+1 | **Kung Fu Flash 2 MP** 1 |
|---|:---:|:---:|:---:|
| **Schon im Original** | | | |
| Module (CRT), Programme, D64, D71, D81, T64 | ✅ | ✅ | ✅ |
| REU mit 1 MB | ✅ | ✅ | ✅ |
| **Von „enhanced“** | | | |
| Weitere Modultypen, etwa GMod2, Magic Desk 16, Magic Formel | – | ✅ | ✅ |
| CRT bis 4 MB, Speicher der Module sichern | – | ✅ | ✅ |
| REU-Abbilder laden und speichern | – | ✅ | ✅ |
| Diskettenwechsel mit der Special-Taste | – | ✅ | ✅ |
| Dateien vom PC auf die SD-Karte | – | über USB, Befehlszeile | dazu über WLAN im Browser |
| **Neu in MP** | | | |
| Verbindung ins WLAN über einen ESP32 | – | – | ✅ |
| Bildschirm und Tastatur des C128 im Browser | – | – | ✅ nur Text |
| Debugger im Browser | – | – | ✅ |
| **C128-Programme (ab $1C01) aus dem KFF2-Menü starten, im C128-Modus** | – | – | ✅ |
| Nachladen und Speichern für so gestartete Programme | – | – | ✅ |
| **DNP-Abbilder im KFF2-Menü** | – | – | ✅ nur lesen |
| Ordner auf dem Rechner als Laufwerk 11 | – | – | ✅ |
| BBS-Terminal mit 80 Zeichen und ANSI-Farben | – | – | ✅ |
| Spieleserver und Baukasten für eigene Mehrspieler-Spiele | – | – | ✅ |
| **Voraussetzungen** | | | |
| Zusätzliche Hardware | keine | keine | ESP32 und drei Kabel |
| Rechner | C64 und C128 | C64 und C128 | C128 |

Die neuen Funktionen von MP brauchen den C128-Modus. Geprüft sind sie an **einem** Gerät, einem C128DCR (PAL). Was genau geprüft ist und was nicht, steht in der [Anleitung](ANLEITUNG.md#was-geprüft-ist). Wer nur C64-Module und Spiele nutzt, ist mit dem Original oder „enhanced“ besser bedient.

## Was im Paket liegt

| Ordner | Inhalt |
|---|---|
| `karte/` | Dateien für die SD-Karte im KFF2, ohne Adresse und Code |
| `kff2/` | Firmware 2.T8 für das KFF2 und die Änderungen als Patches, [selbst bauen](kff2/README.md) |
| `esp32/` | Firmware 2.0 für das ESP32 DevKit V1 |
| `work/` | Dienste für den Rechner und Quelltext |

Nur im eigenen Heimnetz benutzen und keinen Port im Router freigeben. Die Verbindungen sind unverschlüsselt.
