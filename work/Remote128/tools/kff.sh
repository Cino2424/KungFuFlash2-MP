#!/bin/sh
# Teile für den Start aus dem KFF2-Menü, für rom.s und die Tests. sh tools/kff.sh <Ordner>
set -eu
src=$(cd "$(dirname "$0")/../src" && pwd)
cd "$1"
ca65 -o kffstart.o "$src/kffstart.s"
ld65 -t none -o kffstart.bin kffstart.o
ca65 -o kffdrive.o "$src/kffdrive.s"
ld65 -C "$src/kffdrive.cfg" -m kffdrive.map kffdrive.o
