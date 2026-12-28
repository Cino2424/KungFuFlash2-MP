"""Legt die Routinen aus src/turbo.s hintereinander ab, je mit Länge und auf gleiche Größe gefüllt."""
import sys
from pathlib import Path
parts=[Path(n).read_bytes() for n in sys.argv[1:]]
size=max(map(len,parts))
for p in parts:sys.stdout.buffer.write(len(p).to_bytes(2,'little')+p.ljust(size,b'\0'))
