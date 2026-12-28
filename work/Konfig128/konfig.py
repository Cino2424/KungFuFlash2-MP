#!/usr/bin/env python3
"""Einstellungen für alle C128-Programme, eine Textdatei C128.TXT.

    python3 konfig.py neu [SERVER=<Adresse>] [ESP=<Adresse>]   legt sie an, mit eigenem zufälligem Code
    python3 konfig.py setzen SERVER=<Adresse> ...              ändert einzelne Werte
    python3 konfig.py zeigen                                   zeigt sie, den Code nur mit --code

Dieselbe Datei gehört in den Hauptordner der KFF2-Karte. Dieses Programm fasst die Karte nicht an."""
import ipaddress,os,re,secrets,socket,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
FILE=Path(os.environ.get('C128_TXT') or HERE.parent/'C128.TXT')     # neben den Modulen, unversioniert
PORT=6431                               # REMOTE128, das Netzlaufwerk nimmt den nächsten, Spiele den übernächsten
HOME=[ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')]
MOST=1024
class Problem(Exception):pass
def value(key,v):
    """Geprüfter Wert oder None. Dieselben Regeln wie src/konfig.s."""
    if key in('SERVER','ESP'):
        if not re.fullmatch(r'\d+(\.\d+){3}',v) or len(key)+1+len(v)>=30:return None
        p=[int(x) for x in v.split('.')]
        return '.'.join(map(str,p)) if max(p)<256 and 0<p[0]<224 else None
    if key=='PORT':return int(v) if re.fullmatch(r'\d{1,24}',v) and 1024<=int(v)<65280 else None
    if key=='CODE':return v if re.fullmatch(r'\d{8}',v) else None
def parse(data):
    """Bytes -> (Werte mit kleingeschriebenen Namen, fehlerhafte Zeilen)"""
    cut=len(data)>MOST;lines=re.split(rb'[\r\n]',data[:MOST]);out={};bad=[]
    if cut:lines.pop()                          # eine halbe Zeile könnte noch gültig aussehen
    for raw in lines:
        line=re.split(rb'[#;]',raw)[0]
        s=bytes(c for c in line if 33<=c<127).decode().upper()
        if not s:continue
        key,_,v=s.partition('=');v=value(key,v) if _ else None
        if v is None:bad.append(s)
        else:out[key.lower()]=v
    return out,bad
def load(path=None):
    try:data=(path or FILE).read_bytes()
    except OSError:return {}
    out,bad=parse(data)
    for s in bad:print('C128.TXT, Zeile nicht verstanden:',s.split('=')[0]+('=...' if '=' in s else ''),file=sys.stderr)
    return out
def own(peer=None):
    """Adresse dieses Rechners im Heimnetz, gesendet wird dafür nichts"""
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        try:s.connect((peer or '192.168.0.1',9));ip=s.getsockname()[0]
        except OSError:return None
    return ip if any(ipaddress.ip_address(ip) in n for n in HOME) else None
def need(c,*keys):
    """Werte oder eine verständliche Meldung"""
    for k in keys:
        if k not in c:raise Problem(f'{k.upper()} fehlt in {FILE}. Anlegen mit: python3 {HERE/"konfig.py"} neu')
    return [c[k] for k in keys]
def service(args,*tokens,port=PORT):
    """Fehlende Angaben eines Dienstes ergänzen: mac, esp, port, code, codes"""
    c=load();old=[]
    for t in tokens:                            # .env.token aus der Zeit vor C128.TXT
        try:old.append(value('CODE',t.read_text().strip()))
        except OSError:pass
    args.codes=list(dict.fromkeys(x for x in [c.get('code'),*old] if x))
    if not args.codes:need(c,'code')
    args.code=args.codes[0]
    args.esp=args.esp or need(c,'esp')[0]
    args.port=getattr(args,'port',None) or c.get('port',PORT)+port-PORT
    if not args.mac:
        args.mac=own(args.esp)
        if not args.mac:raise Problem('Dieser Rechner ist nicht im Heimnetz, eigene Adresse mit --mac angeben')
        if c.get('server',args.mac)!=args.mac:print(f'Hinweis: Der C128 ruft laut C128.TXT {c["server"]} an, dieser Rechner ist {args.mac}.',file=sys.stderr,flush=True)
    return args
def text(c):
    head=['# Einstellungen für den C128. Gehört in den Hauptordner der KFF2-Karte',
          '# und auf den Rechner mit den Diensten. Der Code ist geheim.']
    note=dict(server='Rechner mit den Diensten',port='und die nächsten zwei',code='acht Ziffern, für jeden C128 eigene',esp='Adresse des ESP32')
    return '\r\n'.join(head+[f'{k.upper()}={c[k]}'.ljust(26)+'# '+note[k] for k in note if k in c])+'\r\n'
def save(c,path=None):
    path=path or FILE;data=text(c).encode()
    assert parse(data)==(c,[])
    tmp=path.with_name(path.name+'.neu')
    tmp.unlink(missing_ok=True)
    with os.fdopen(os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:f.write(data)
    tmp.replace(path)
def old_code():
    """Wer schon einen Code hat, behält ihn"""
    try:return value('CODE',(HERE.parent/'Remote128/.env.token').read_text().strip())
    except OSError:return None
def new_code():return f'{secrets.randbelow(10**8):08d}'
def change(c,items):
    for i in items:
        k,_,v=i.partition('=');k=k.strip().upper();v=value(k,v.strip())
        if v is None:raise Problem(f'Nicht verstanden: {k}')
        if k in('SERVER','ESP') and not any(ipaddress.ip_address(v) in n for n in HOME):raise Problem(f'{k}: nur Adressen im Heimnetz')
        c[k.lower()]=v
    return c
def main(a):
    if a and a[0]=='neu':
        if FILE.exists():raise Problem(f'{FILE} gibt es schon, ändern mit setzen')
        c=change({},a[1:]);c.setdefault('port',PORT);c.setdefault('code',old_code() or new_code())
        if 'server' not in c:
            c['server']=own(c.get('esp'))
            if not c['server']:raise Problem('Eigene Adresse nicht gefunden, mit SERVER=<Adresse> angeben')
        save(c);print(f'{FILE} angelegt, SERVER={c["server"]}.'+('' if 'esp' in c else ' Noch eintragen: setzen ESP=<Adresse des ESP32>'))
    elif a and a[0]=='setzen' and len(a)>1:
        if not FILE.exists():raise Problem('Erst anlegen mit: konfig.py neu')
        save(change(load(),a[1:]));print('Gespeichert. Die Datei auf der KFF2-Karte ebenso ändern, dann C128 aus- und einschalten.')
    elif a and a[0]=='zeigen':
        c=load();print('\n'.join(f'{k.upper()}={"********" if k=="code" and "--code" not in a else v}' for k,v in c.items()) or f'{FILE} fehlt oder ist leer')
    elif len(a)==2 and a[0]=='wert':print(load().get(a[1],''))        # für Skripte
    else:print(__doc__)
if __name__=='__main__':
    try:main(sys.argv[1:])
    except Problem as e:sys.exit(str(e))
