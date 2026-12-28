#!/bin/sh
# sh build.sh                 Adresse und Code aus ../C128.TXT, siehe ../Konfig128/README.md
# HOST=<Adresse> sh build.sh   andere Adresse
# NEUTRAL=1 sh build.sh        ohne beides, für die Veröffentlichung
set -eu
cd "$(dirname "$0")"
mkdir -p bin
. ../Konfig128/bauen.sh
cat > src/config.inc <<INC
.define HOST $HOST_
.define PORT $BASIS
.define TOKEN $TOKEN_
INC
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
ca65 -o "$tmp/remote.o" src/remote.s
ld65 -C src/remote.cfg -m bin/remote.map -o "$tmp/resident.bin" "$tmp/remote.o"
cp "$tmp/resident.bin" bin/resident.bin
ca65 --bin-include-dir "$tmp" -o "$tmp/loader.o" src/loader.s
ld65 -C src/loader.cfg -o bin/REMOTE128.prg "$tmp/loader.o"
sh tools/kff.sh "$tmp"
ca65 --bin-include-dir "$tmp" -o "$tmp/rom.o" src/rom.s
ld65 -C src/rom.cfg -o bin/REMOTE128.rom "$tmp/rom.o"
for m in PUT GET BAUD; do
 ca65 -D$m=1 -o "$tmp/$m.o" src/turbo.s
 ld65 -t none -o "$tmp/$m.bin" "$tmp/$m.o"
done
python3 tools/pack.py "$tmp/PUT.bin" "$tmp/GET.bin" "$tmp/BAUD.bin" > bin/turbo.bin
c1541 -format "remote128,r1" d64 bin/REMOTE128.d64 -write bin/REMOTE128.prg remote128 -write "$tmp/resident.bin" resident128 > /dev/null
python3 -B tools/bootsector.py bin/REMOTE128.d64
c1541 bin/REMOTE128.d64 -list
grep -E '^(CODE|BSS) ' bin/remote.map
