#!/bin/sh
# Auf dem Raspberry Pi, als normaler Benutzer in ~/c128/Pi128. Braucht sudo nur für die fünf systemd-Dienste.
#   sh install.sh          prüfen, einrichten, starten
#   NETZ=/media/Platte/C128 sh install.sh   Ordner für Laufwerk 11, bleibt beim nächsten Mal eingestellt
#   sh install.sh pruefen  nur prüfen, ändert nichts
#   sh install.sh offen    zusätzlich den öffentlichen Spielserver einrichten oder erneuern, siehe README
#   sh install.sh offen-weg  nur diesen wieder entfernen
#   sh install.sh weg      Dienste beenden und entfernen, Dateien bleiben
set -eu
BASE=$(cd "$(dirname "$0")/.." && pwd)
wert(){ python3 -B "$BASE/Konfig128/konfig.py" wert "$1"; }
ALL="c128-remote c128-netz c128-spiel c128-web c128-tor"
OFFEN=/opt/c128-offen; OU=/etc/systemd/system/c128-offen.service
case "${1:-}" in ''|pruefen|weg|offen|offen-weg) ;; *) echo "Unbekannt: $1"; exit 1;; esac
offen_weg(){ sudo systemctl disable --now c128-offen 2>/dev/null || true; sudo rm -f "$OU"; sudo rm -rf /opt/c128-offen; }
SPIELE=${SPIELE-1}; [ -f "$BASE/Game128/server/spiel.py" ] || SPIELE=      # der Spielserver darf fehlen, SPIELE= lässt ihn weg
if [ "${1:-}" = weg ]; then
 [ ! -f "$OU" ] || offen_weg
 for u in $ALL; do sudo systemctl disable --now "$u" 2>/dev/null || true; sudo rm -f "/etc/systemd/system/${u:?}.service"; done
 sudo systemctl daemon-reload; echo "Dienste entfernt, $BASE bleibt liegen."; exit
fi
[ -n "$SPIELE" ] || { ALL=$(echo "$ALL" | sed "s/ c128-spiel//"); [ "${1:-}" != offen ] || { echo "In diesem Paket ist kein Spielserver"; exit 1; }; }
[ "$(id -u)" != 0 ] || { echo "Bitte ohne sudo starten"; exit 1; }
python3 -c 'import sys;sys.exit(sys.version_info<(3,9))' || { echo "Python 3.9 oder neuer fehlt"; exit 1; }
ESP=${ESP:-$(wert esp)}; PORT=$(wert port); PORT=${PORT:-6431}
[ -n "$ESP" ] || { echo "ESP fehlt in $BASE/C128.TXT"; exit 1; }
IP=${IP:-$(python3 -c 'import socket,sys;s=socket.socket(2,2);s.connect((sys.argv[1],9));print(s.getsockname()[0])' "$ESP")}
case "$IP" in 192.168.*|10.*|172.1[6-9].*|172.2[0-9].*|172.3[01].*) ;; *) echo "Keine Heimnetz-Adresse: $IP"; exit 1;; esac
if ! systemctl is-active --quiet c128-remote; then
 used=$(ss -tlnH | awk '{print $4}' | grep -E ":($PORT|$((PORT+1))|$((PORT+2))|8087|8090)\$" || true)
 [ -z "$used" ] || { echo "Schon belegt, nichts geändert:"; echo "$used"; exit 1; }
fi
# Ordner für Laufwerk 11: neu angegeben, sonst der bisherige, sonst im Home-Ordner
NETZ=${NETZ:-$(systemctl show c128-web -p Environment --value | tr ' ' '\n' | sed -n 's/^C128_NETZ=//p')}
NETZ=${NETZ:-$HOME/C128-Netz}
case "$NETZ" in /*) ;; *) echo "Bitte den ganzen Pfad angeben: $NETZ"; exit 1;; esac
case "$NETZ" in *[!A-Za-z0-9/._-]*) echo "Leer- und Sonderzeichen gehen im Pfad nicht: $NETZ"; exit 1;; esac
UP=$(dirname "$NETZ"); MOUNT=$(findmnt -no TARGET --target "$UP") || { echo "$UP gibt es nicht"; exit 1; }
case "$NETZ" in /media/*|/mnt/*) [ "$MOUNT" != / ] || { echo "Die Platte für $NETZ ist nicht eingehängt"; exit 1; };; esac
echo "Laufwerk 11: $NETZ auf $MOUNT"
# Der öffentliche Server lässt nur Spiele mit Regeldatei zu, ohne eine käme niemand hinein.
if [ "${1:-}" = offen ] && [ ! -f "$BASE/Game128/server/vier.py" ] && ! ls "$BASE/Game128/server/spiele/"*.py >/dev/null 2>&1; then
 echo "Noch kein Spiel eingerichtet. Erst eine Regeldatei in $BASE/Game128/server/spiele legen"; exit 1
fi
if [ "${1:-}" = offen ] && [ ! -f "$OU" ]; then
 used=$(ss -tlnH | awk '{print $4}' | grep -E ":(6434|6435|8091)\$" || true)
 [ -z "$used" ] || { echo "Schon belegt, nichts geändert:"; echo "$used"; exit 1; }
fi
echo "Pi $IP, C128 über $ESP, Python $(python3 -c 'import platform;print(platform.python_version())'), Ordner $BASE"
[ "${1:-}" != pruefen ] || exit 0
tor_unit(){ unit c128-tor "Anmeldung für die Webseite" Pi128 "tor.py --bind $IP$([ ! -f "$OU" ] || echo ' --offen')"; }
# Ohne die Platte startet das Netzlaufwerk nicht, systemd versucht es alle fünf Sekunden wieder.
CHECK=; [ "$MOUNT" = / ] || CHECK="ExecStartPre=/usr/bin/mountpoint -q $MOUNT"
unit(){ # Name, Beschreibung, Ordner, Aufruf, weitere Zeile
 sudo tee "/etc/systemd/system/$1.service" > /dev/null <<U
[Unit]
Description=C128: $2
Wants=network-online.target
After=network-online.target
StartLimitIntervalSec=0

[Service]
User=$(id -un)
WorkingDirectory=$BASE/$3
ExecStart=/usr/bin/python3 -u $4
# /tmp liegt im knappen Arbeitsspeicher
Environment=TMPDIR=/var/tmp
${5:-}
Restart=always
RestartSec=5
MemoryMax=150M
NoNewPrivileges=yes
ProtectSystem=full
IPAddressDeny=any
IPAddressAllow=localhost ${IP%.*}.0/24

[Install]
WantedBy=multi-user.target
U
}
# Öffentlicher Spielserver: eigener Prozess mit eigenem Benutzer, sieht keine Dateien und kein Heimnetz außer dem ESP32.
# Er läuft aus einer Kopie, die nur root ändern kann. Von außen erreichbar erst mit einer Freigabe im Router, nur TCP 6434.
offen(){
 sudo rm -rf /opt/c128-offen; sudo mkdir -p "$OFFEN"
 (cd "$BASE/Game128/server" && tar -cf - --exclude=__pycache__ .) | sudo tar -xf - -C "$OFFEN" --no-same-owner
 sudo chmod -R u=rwX,go=rX "$OFFEN"
 sudo tee "$OU" > /dev/null <<U
[Unit]
Description=C128: öffentlicher Spielserver
Wants=network-online.target
After=network-online.target
StartLimitIntervalSec=0

[Service]
DynamicUser=yes
RuntimeDirectory=c128-offen
RuntimeDirectoryMode=0755
WorkingDirectory=$OFFEN
ExecStart=/usr/bin/python3 -B -u spiel.py --port 6435 --web-datei /run/c128-offen/web --gast 6434 --gast-bind $IP --gaeste 32 --gast-spiele eigene
Restart=always
RestartSec=5
Nice=10
CPUQuota=50%
MemoryMax=150M
TasksMax=16
LimitNOFILE=256
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictAddressFamilies=AF_INET AF_UNIX
RestrictNamespaces=yes
LockPersonality=yes
MemoryDenyWriteExecute=yes
CapabilityBoundingSet=
SystemCallFilter=@system-service
InaccessiblePaths=-/media -/mnt -/srv
IPAddressAllow=$ESP
IPAddressDeny=127.0.0.0/8 10.0.0.0/8 172.16.0.0/12 192.168.0.0/16 169.254.0.0/16 100.64.0.0/10
SocketBindDeny=any
SocketBindAllow=ipv4:tcp:6434
SocketBindAllow=ipv4:tcp:6435

[Install]
WantedBy=multi-user.target
U
}
case "${1:-}" in offen|offen-weg)
 if [ "$1" = offen ]; then offen; else offen_weg; fi
 tor_unit; sudo systemctl daemon-reload
 if [ "$1" = offen ]; then sudo systemctl enable c128-offen; sudo systemctl restart c128-offen; fi
 sudo systemctl restart c128-tor; sleep 3
 systemctl --no-pager --plain list-units 'c128-*'
 [ "$1" != offen ] || echo "Spielserver für alle auf $IP:6434, Statusseite http://$IP:8091/status. Im Router ist nichts freigegeben."
 exit;;
esac
[ -d "$NETZ" ] || mkdir "$NETZ"
[ -n "$SPIELE" ] || [ ! -f /etc/systemd/system/c128-spiel.service ] || { sudo systemctl disable --now c128-spiel; sudo rm -f /etc/systemd/system/c128-spiel.service; }
unit c128-remote "Fernsteuerung" Remote128 "remote.py serve --mac $IP --esp $ESP"
unit c128-netz "Netzlaufwerk 11" Net128 "netz.py $NETZ --mac $IP --esp $ESP" "$CHECK"
[ -z "$SPIELE" ] || unit c128-spiel "Spielserver" Game128/server "spiel.py --bind $IP --c128 $ESP --port $((PORT+2)) --web 8090"
unit c128-web "Webseite, nur auf diesem Gerät" SDWeb "sdweb.py" "Environment=C128_NETZ=$NETZ"
tor_unit
sudo systemctl daemon-reload
# shellcheck disable=SC2086
sudo systemctl enable $ALL
sudo systemctl restart ${RESTART:-$ALL}     # RESTART="c128-web" startet nur diesen neu
sleep 3
systemctl --no-pager --plain list-units 'c128-*'
[ -s "$HOME/.c128-tor.json" ] || echo "Noch kein Passwort. Festlegen mit: python3 $BASE/Pi128/tor.py passwort"
