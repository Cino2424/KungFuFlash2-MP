#!/bin/sh
set -eu
mkdir -p bin
cl65 -t c128 -O -I esp/include -o bin/LINK128.prg c128/demo.c c128/link.c
cl65 -t c128 -O -o bin/T80.prg c128/term.c
c1541 -format "link128,01" d71 bin/LINK128.d71 -write bin/T80.prg t80 -write bin/LINK128.prg link128 -list
