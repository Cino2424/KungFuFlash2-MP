# Kung Fu Flash 2 MP

Bringt einen Commodore 128 mit [Kung Fu Flash 2](https://codeberg.org/KimJorgensen/KungFuFlash2) und einem ESP32 ins WLAN. Damit lässt er sich im Browser bedienen, Dateien landen ohne Umstecken auf der SD-Karte, C128-Programme starten aus dem KFF2-Menü. Dazu kommen BBS-Terminal, Netzlaufwerk und ein Spieleserver für eigene Spiele.

**Inoffizielle, veränderte Fassung.** Nicht von den Autoren von Kung Fu Flash 2, bitte dort keine Fehler melden. Benutzung auf eigene Gefahr.

- **[Anleitung](ANLEITUNG.md)**: alles von der Verkabelung bis zur Fehlersuche
- **[Lizenzen und Dank](LIZENZEN.md)**

| Ordner | Inhalt |
|---|---|
| `karte/` | Dateien für die SD-Karte im KFF2, ohne Adresse und Code |
| `kff2/` | Firmware 2.T8 für das KFF2 und die Änderungen als Patches, [selbst bauen](kff2/README.md) |
| `esp32/` | Firmware 2.0 für das ESP32 DevKit V1 |
| `work/` | Dienste für den Rechner und Quelltext |

Nur im eigenen Heimnetz benutzen und keinen Port im Router freigeben. Die Verbindungen sind unverschlüsselt.
