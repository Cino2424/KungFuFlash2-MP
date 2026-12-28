#!/bin/sh
# Baut TERM128 und NETZ128. Adresse und Code wie bei ../Remote128/build.sh (HOST=, NEUTRAL=1).
set -eu
cd "$(dirname "$0")"
DEV=${DEV:-11}
mkdir -p bin
. ../Konfig128/bauen.sh
python3 tools/font.py
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cl65 -t c128 -O -o bin/TERM128.prg src/link.s src/vdc.s src/font.s src/term.c
rm -f src/*.o
cat > "$tmp/config.inc" <<INC
.define HOST $HOST_
.define TOKEN $TOKEN_
NPORT = $((BASIS+1))
DEV = $DEV
INC
ca65 -DNETZ -o "$tmp/link.o" src/link.s
ca65 -I "$tmp" -o "$tmp/netz.o" src/netz.s
(cd "$tmp" && ld65 -C "$OLDPWD/src/netz.cfg" -m netz.map netz.o link.o)
ca65 --bin-include-dir "$tmp" -o "$tmp/install.o" src/install.s
ld65 -C src/install.cfg -o bin/NETZ128.prg "$tmp/install.o"
grep -E '^(LOW|CODE|DATA|BSS) ' "$tmp/netz.map"
ls -l bin/*.prg
