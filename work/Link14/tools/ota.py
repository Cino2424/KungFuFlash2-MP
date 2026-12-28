"""Firmware des ESP32 über WLAN erneuern, ohne am C128 zu tippen. REMOTE128 muss laufen und der C128 bei READY stehen.
  ota.py hex ati|ota        Bytes des Hilfsprogramms für: remote.py poke 2000 BYTES 0
  ota.py zeig < peek        Antwort des ESP32, das Einmalpasswort ausgeblendet
  ota.py lade IP DATEI 1.7 < peek   prüft Antwort, Version und Datei und lädt die Datei hoch
Dazwischen am C128: SYS 8192, 14 Sekunden warten, dann remote.py peek 21FE 514 0"""
import http.client,re,subprocess,sys,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]
MARKER=b'LINK128-DEV-OTA-AB-v1:9a82b0'
def program(commands,vice=False):
    with tempfile.TemporaryDirectory() as t:
        t=Path(t);subprocess.run(['ca65',*(['-DVICE'] if vice else []),'-o',t/'a.o',HERE/'c128/atcmd.s'],check=True)
        subprocess.run(['ld65','-C',HERE/'c128/atcmd.cfg','-o',t/'a.prg',t/'a.o'],check=True)
        b=(t/'a.prg').read_bytes()[2:]+b'\x1d'+b''.join(c.encode()+b'\r' for c in commands)+b'\0'
    if len(b)>0x1c0:raise SystemExit('Befehle zu lang')
    return b
COMMANDS={'ati':['ATI'],'ota':['ATI','AT+OTA']}
def answer(dump):
    """Ausgabe von remote.py peek 21FE 514 0 zu Text"""
    b=bytearray()
    for l in dump.splitlines():
        m=re.match(r'\s*\$?([0-9A-Fa-f]{4}):?\s+((?:[0-9A-Fa-f]{2}\s+)*[0-9A-Fa-f]{2})(?=\s|$)',l)
        if m:
            if int(m[1],16)!=0x21fe+len(b):raise SystemExit('Speicherauszug unvollständig')
            b+=bytes.fromhex(m[2])
    if len(b)!=514:raise SystemExit(f'Speicherauszug unvollständig: {len(b)} Bytes')
    n=int.from_bytes(b[:2],'little');return b[2:2+min(n,512)].decode('ascii','replace').replace('\r','')
def hidden(text):return re.sub(r'(PASSWORD )\S+',r'\1(ausgeblendet)',text)
def check(text,ip,data,version):
    """Einmalpasswort, wenn alles passt"""
    if f'T80 {version} ' not in text:raise SystemExit(f'Auf dem ESP32 läuft nicht {version}')
    if ' ACTIVE' not in text or 'TRIAL' in text:raise SystemExit('Die laufende Firmware ist noch auf Probe')
    code=re.search(r'^PASSWORD ([0-9A-F]{24})$',text,re.M)
    if not code or f'http://{ip}\n' not in text:raise SystemExit('Kein Update-Fenster an dieser Adresse')
    if data[:1]!=b'\xe9' or MARKER not in data or not 4096<=len(data)<=0x1f0000:raise SystemExit('Keine Firmware für dieses Board')
    return code[1]
def upload(ip,data,code,port=80):
    c=http.client.HTTPConnection(ip,port,timeout=90)
    c.request('POST','/install',data,{'X-Link128':code});r=c.getresponse();return r.status,r.read().decode('utf-8','replace')
def main():
    a=sys.argv[1:]
    if len(a)==2 and a[0]=='hex' and a[1] in COMMANDS:print(program(COMMANDS[a[1]]).hex())
    elif a==['zeig']:print(hidden(answer(sys.stdin.read())))
    elif len(a)==4 and a[0]=='lade':
        text=answer(sys.stdin.read());print(hidden(text));data=Path(a[2]).read_bytes()
        status,said=upload(a[1],data,check(text,a[1],data,a[3]));print(status,said)
        if status!=200:raise SystemExit(1)
    else:raise SystemExit(__doc__)
if __name__=='__main__':main()
