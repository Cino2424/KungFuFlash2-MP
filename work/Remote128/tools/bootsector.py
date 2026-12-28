"""Schreibt einen C128-Bootsektor in ein D64, der REMOTE128 lädt und startet."""
import sys
def sector():
    # CBM, Ladeadresse/Bank/Blockzahl 0, Meldung, Dateiname, danach Code.
    # Der Kernal lädt RESIDENT128 nach $1300 und springt danach den Code hinter dem Namen an.
    b=b'CBM\0\0\0\0REMOTE128\0RESIDENT128\0'+bytes([0x4c,0x00,0x13])
    return b.ljust(256,b'\0')
def install(path):
    d=bytearray(open(path,'rb').read())
    if len(d)!=174848:raise SystemExit('Nur D64 mit 35 Spuren')
    bam=17*21*256            # Spur 18, Sektor 0
    entry=bam+4              # Spur 1: freie Blöcke, 3 Byte Bitfeld
    if not d[entry+1]&1:raise SystemExit('Spur 1 Sektor 0 ist belegt')
    d[:256]=sector();d[entry]-=1;d[entry+1]&=0xfe
    open(path,'wb').write(d)
if __name__=='__main__':install(sys.argv[1])
