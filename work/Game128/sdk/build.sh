#!/bin/sh
# sh build.sh <spiel>.c <NAME>        baut <NAME>.prg für den C128, benötigt cc65
# sh build.sh <spiel>.c <NAME> c64    für den C64 mit einem FujiNet am seriellen Bus, ohne titel.h
set -eu
if [ "${3:-c128}" = c64 ];then cl65 -t c64 -O -o "$2.prg" iec.s net.c "$1"
else cl65 -t c128 -O -o "$2.prg" link.s iec.s konfc.s net.c titel.c "$1";fi
ls -l "$2.prg"
