#!/bin/sh
# Kung Fu Flash 2 MP: Dienste für den C128. Aufruf: sh RaspberryPi.sh
cd "$(dirname "$0")" || exit 1
command -v python3 >/dev/null || { echo "Python fehlt: sudo apt install python3"; exit 1; }
exec python3 c128.py "$@"
