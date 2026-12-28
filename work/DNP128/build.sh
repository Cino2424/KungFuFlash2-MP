#!/bin/sh
set -eu
mkdir -p bin
cl65 -t c128 -O -o bin/DNP128.prg src/io.s src/run.s src/browser.c
cl65 -t c128 -O -DLAUNCHER -o bin/START128.prg src/io.s src/run.s src/browser.c
ca65 -t c128 -o bin/auto.o src/auto.s && ld65 -C src/auto.cfg -o bin/auto.bin bin/auto.o && rm bin/auto.o
[ ! -f hwtest/kfftest.c ] || cl65 -t c128 -O -o bin/KFFTEST.prg hwtest/kfftest.c
cl65 -t c128 -O -C src/lab.cfg -DLAB -o bin/DNP-LAB.prg src/start.s src/io.s src/browser.c
cl65 -t c128 -O -C src/lab.cfg -DLAB -DLIVE -o bin/LIVE128.prg src/start.s src/io.s src/browser.c
c1541 -format "dnp128,01" d71 bin/DNP128.d71 -write bin/DNP128.prg dnp128 -list
