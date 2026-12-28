"""Schickt den verbundenen C128 zu einem anderen Rechner im Heimnetz, ohne Neustart und ohne Kartenänderung.

    python3 umschalten.py 192.168.0.10     auf dem Rechner ausführen, der gerade verbunden ist
    python3 umschalten.py                   zeigt nur, welche Adresse REMOTE128 gerade anruft

Geändert werden vier Bytes im Speicher des C128, danach verbindet er sich mit SYS4867 und SYS4864 neu.
Das geht nur bei READY. Nach dem Aus- und Einschalten gilt wieder die Adresse aus REMOTE128.ROM."""
import ipaddress,json,socket,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Konfig128'))
import plattform
CONTROL=Path.home()/'.remote128.sock'
START,HOST=0x1306,0x130b         # "R128", Version, dann Adresse, Port und Code, siehe remote.s
HOME=[ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')]
class Problem(Exception):pass
def ask(*items,control=CONTROL):
    try:s=plattform.connect(control,40)
    except OSError:raise Problem('Hier läuft kein remote.py serve')
    with s:
        s.sendall(json.dumps(items).encode()+b'\n');line=s.makefile('rb').readline()
    if not line:raise Problem('Der Dienst wurde beendet')
    out=json.loads(line)
    if not out['ok']:raise Problem(out['text'])
    return out['text']
def peek(a,n,ask):return b''.join(bytes.fromhex(l.split('  ',1)[1]) for l in ask('peek',f'{a:04X}',str(n),'0').splitlines())
def current(ask):
    b=peek(START,11,ask)
    if b[:5]!=b'R128\1':raise Problem('REMOTE128 nicht an der erwarteten Stelle')
    return str(ipaddress.IPv4Address(b[5:9])),b[9]+256*b[10]
def ready(ask):
    s=dict(x.split('=',1) for x in ask('status').split())
    return not s['stopped'] and s['keys']==s['column']=='0' and not peek(0x7f,1,ask)[0]&0xc0      # wie console.py
def reconnect(ask):
    """REMOTE128 beenden und gleich wieder starten. Dabei endet diese Verbindung."""
    ask('type','sys4867:sys4864{return}')
def listening(ip,port):
    try:
        with socket.create_connection((ip,port),3):return True
    except OSError:return False
def switch(ip,ask=ask,listening=listening):
    new=ipaddress.IPv4Address(ip)
    if not any(new in n for n in HOME):raise Problem('Nur Adressen im Heimnetz')
    old,port=current(ask)
    if old==str(new):return old
    if not ready(ask):raise Problem('Am C128 läuft ein Programm oder es wird getippt. Nichts geändert')
    # Sonst wäre der C128 bis zum Aus- und Einschalten nicht mehr erreichbar.
    if not listening(str(new),port):raise Problem(f'Auf {new}:{port} wartet kein Empfänger. Nichts geändert')
    ask('poke',f'{HOST:04X}',new.packed.hex(),'0')
    if current(ask)!=(str(new),port):
        ask('poke',f'{HOST:04X}',ipaddress.IPv4Address(old).packed.hex(),'0');raise Problem('Die Adresse kam nicht richtig an, alte zurückgeschrieben')
    reconnect(ask)
    return old
if __name__=='__main__':
    try:
        if len(sys.argv)<2:print('C128 ruft an: %s:%d'%current(ask))
        else:
            switch(sys.argv[1])
            print(f'Der C128 verbindet sich jetzt mit {sys.argv[1]}.')
    except (Problem,ValueError) as e:sys.exit(str(e))
