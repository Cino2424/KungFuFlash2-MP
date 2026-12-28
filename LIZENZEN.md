# Lizenzen und Dank

**Kung Fu Flash 2 MP** ist eine inoffizielle, veränderte Fassung. Das Projekt gehört nicht zu Kung Fu Flash 2 und wird von dessen Autoren weder betreut noch unterstützt. Fehler bitte nicht dort melden.

**Lizenz des eigenen Codes:** zlib, wie bei Kung Fu Flash 2, Urheber Cihan. Der Text steht in [LICENSE](LICENSE). Er gilt für alles, was unten nicht anders genannt ist, auch für die eigenen Änderungen an der KFF2-Firmware. Entwickelt mit Hilfe von Claude (Anthropic).

Die Texte liegen im Ordner [lizenzen](lizenzen/).

## Was im Paket steckt

| Teil | Woher | Lizenz | Text |
|---|---|---|---|
| KFF2-Firmware (UPD) und Patches | [Kung Fu Flash 2](https://codeberg.org/KimJorgensen/KungFuFlash2) von Kim Jørgensen, Zweig „enhanced“ von [r107sl](https://codeberg.org/r107sl/KungFuFlash2) bei `4bb1d0df`, mit Code von Holger Gryska, Lroby74, Natas, Sandor Vass, Vladan Nikolic, Lord Kopromaster, Christian Graefe, Sven Oliver Moll und Thomas Giesel (EasyFlash 3) | zlib | `KungFuFlash2-zlib.txt` |
| darin: FatFs R0.16 | [ChaN](http://elm-chan.org/fsw/ff/) | BSD-artig, 1 Absatz | `FatFs.txt` |
| darin: libusb_stm32 | [Dmitry Filimonchuk](https://github.com/dmitrystu/libusb_stm32) | Apache 2.0 | `Apache-2.0.txt` |
| darin: CMSIS, Startcode | Arm Limited, STMicroelectronics | Apache 2.0, einzelne Dateien von ST unter BSD-3 | `Apache-2.0.txt` |
| darin: kleine C-Funktionen | nolibc aus Linux | MIT (gewählt aus LGPL 2.1 oder MIT) | in `runtime.c` |
| darin: newlib, libgcc | GNU Arm Toolchain | BSD-artig, GPL 3 mit Runtime Exception | `newlib.txt`, `GCC-Runtime-Exception.txt` |
| ESP32-Firmware: Arduino-Kern 2.0.17 | [Espressif](https://github.com/espressif/arduino-esp32) | LGPL 2.1 | `LGPL-2.1.txt` |
| darin: ESP-IDF, WLAN-Bibliotheken, Mbed TLS | [Espressif](https://docs.espressif.com/projects/esp-idf/en/v4.4/esp32/COPYRIGHT.html), Arm | Apache 2.0 | `Apache-2.0.txt` |
| darin: FreeRTOS, lwIP, wpa_supplicant (BSD gewählt), nghttp2, http_parser, cJSON, protobuf-c, Xtensa | siehe Text | MIT und BSD | `ESP32-Bibliotheken.txt` |
| darin: newlib, libgcc, libstdc++ | Xtensa-Toolchain | BSD-artig, GPL 3 mit Runtime Exception | wie oben |
| C128-Programme | Laufzeitbibliothek von [cc65](https://cc65.github.io/) | zlib | keine Pflicht für Programme |

**Arduino-Kern (LGPL 2.1):** Der Quelltext der ESP32-Firmware liegt vollständig in `work/Link14`. Damit lässt sie sich mit einer eigenen Fassung des Arduino-Kerns neu bauen: PlatformIO, `espressif32@6.10.0`, `pio run -d esp -e devkit`. Den Kern selbst haben wir nicht verändert.

## Vorbild, aber kein Code übernommen

- **[FujiNet](https://github.com/FujiNetWIFI/fujinet-firmware)** (GPL 3): Der ESP32 und die Spielebibliothek sprechen das Paketformat und die Netzwerkbefehle von FujiNet, damit Programme zu beiden passen. Selbst geschrieben, das Verhalten ist am Quelltext von `f09ebecd` abgeglichen. FujiNet gehört nicht zu diesem Projekt.
- **[Meatloaf](https://github.com/idolpx/meatloaf)** (GPL 3): angesehen, nichts daraus steckt im Paket.
- Ebenfalls nur angesehen: WiC64, Sidekick64 und SKTP-Client.

## Werkzeuge

cc65, VICE, PlatformIO, esptool und die GNU-Compiler wurden zum Bauen und Prüfen benutzt und liegen nicht bei. Kernal, BASIC, fremde Modul-ROMs und Spiele sind nicht enthalten.

## Marken

Commodore, C64 und C128 sowie die Namen der genannten Projekte gehören ihren Inhabern.
