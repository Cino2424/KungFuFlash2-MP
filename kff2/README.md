# KFF2-Firmware 2.T8

`KungFuFlash_v2.T8.upd` ist eine veränderte, inoffizielle Fassung von Kung Fu Flash 2 („enhanced“ von r107sl). Sie gehört nur auf ein Kung Fu Flash **2** und nur zusammen mit der `REMOTE128.ROM` aus `karte/`.

Selbst bauen, mit cc65 und `arm-none-eabi-gcc` (benutzt wurde 12.3):

```sh
git clone https://codeberg.org/r107sl/KungFuFlash2.git
cd KungFuFlash2
git checkout 4bb1d0dfb9875cfa2d6c31e8ccf944b6e495f631
git apply ../1-2T6.patch ../2-nach-2T6.patch ../3-nach-2T7.patch
make -C firmware -B version=2.T8
```

Die Änderungen in Kürze: Verbindung zum ESP32 über J3, Dateidienst für die SD-Karte, `REMOTE128.ROM` beim Einschalten, C128-Programme aus dem Menü mit Nachladen, REU neben dem WLAN.

Geprüft an einem C128DCR mit einem KFF2, andere Platinen nicht. Lizenz: `LICENSE` in diesem Ordner und [LIZENZEN.md](../LIZENZEN.md).
