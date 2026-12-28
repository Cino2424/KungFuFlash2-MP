#!/bin/sh
# Hilfsprogramme im C128, braucht cc65
set -eu
cd "$(dirname "$0")"
t=$(mktemp -d);trap 'rm -rf "$t"' EXIT
ca65 -o "$t/iec.o" iec.s
ld65 -C iec.cfg -o iec.prg "$t/iec.o"
# Start eines C128-Programms von der KFF2-Karte, mit dem Lader aus DNP128
ca65 -t c128 -o "$t/start.o" start.s
ld65 -C start.cfg -o start.prg "$t/start.o"
# Dasselbe ab KFF2 2.T8, mit dem KFF2 als Laufwerk
ca65 -DFERN -o "$t/fern.o" ../../Remote128/src/kffstart.s
ld65 -t none -o fern.prg "$t/fern.o"
