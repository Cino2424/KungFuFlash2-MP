#!/bin/sh
# Kung Fu Flash 2 MP: Dienste für den C128. Doppelklick öffnet das Menü.
cd "$(dirname "$0")" || exit 1
for p in python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
 # /usr/bin/python3 ist ohne die Entwicklerwerkzeuge nur ein Platzhalter, der sie installieren will
 w=$(command -v "$p") || continue
 [ "$w" != /usr/bin/python3 ] || xcode-select -p >/dev/null 2>&1 || continue
 "$w" -c 'import sys;sys.exit(sys.version_info<(3,9))' 2>/dev/null || continue
 exec "$w" c128.py "$@"
done
echo "Python 3.9 oder neuer fehlt. Bitte von https://www.python.org/downloads/ installieren und dann noch einmal starten."
exit 1
