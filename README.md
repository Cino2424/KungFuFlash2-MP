# Kung Fu Flash 2 MP

Bringt einen Commodore 128 mit [Kung Fu Flash 2](https://codeberg.org/KimJorgensen/KungFuFlash2) und einem ESP32 ins WLAN. Damit lässt er sich im Browser bedienen, Dateien landen ohne Umstecken auf der SD-Karte, C128-Programme starten aus dem KFF2-Menü. Dazu kommen BBS-Terminal, Netzlaufwerk und ein Spieleserver für eigene Spiele.

**Inoffizielle, veränderte Fassung.** Nicht von den Autoren von Kung Fu Flash 2, bitte dort keine Fehler melden. Benutzung auf eigene Gefahr.

- **[Anleitung](ANLEITUNG.md)**: alles von der Verkabelung bis zur Fehlersuche
- **[Lizenzen und Dank](LIZENZEN.md)**

## So sieht es aus

**Bildschirm und Tastatur des C128 im Browser**, daneben der Debugger

![Weboberfläche mit dem 80-Zeichen-Bildschirm des C128](bilder/bildschirm.jpg)

**Dateien auf der SD-Karte im KFF2**, ohne sie herauszunehmen

![Dateiliste der SD-Karte in der Weboberfläche](bilder/dateien.jpg)

**TERM128**, das BBS-Terminal für den 80-Zeichen-Bildschirm

![Telefonbuch von TERM128](bilder/term128.png)

Die Bilder stammen aus einer Testumgebung mit Emulator und Beispieldateien.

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
| C128-Programme (ab $1C01) aus dem KFF2-Menü starten, im C128-Modus | – | – | ✅ |
| Nachladen und Speichern für so gestartete Programme | – | – | ✅ |
| DNP-Abbilder im Menü | – | – | ✅ nur lesen |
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
