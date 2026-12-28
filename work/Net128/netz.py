"""Netzlaufwerk für den C128: gibt einen Ordner dieses Rechners als Laufwerk 11 frei (NETZ128).

    python3 netz.py [Ordner]        Vorgabe ~/C128-Netz

D64, D71 und D81 lassen sich wie Ordner öffnen und sind dann nur lesbar.
Gelöschtes und Überschriebenes landet im Ordner .geloescht."""
import argparse,hmac,re,socket,sys,threading,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'Konfig128'))
import plattform
PORT=6432
TYPES=('del','seq','prg','usr','rel')
IMAGES=('.d64','.d71','.d81')
MESSAGE={0:'OK',1:'FILES SCRATCHED',2:'DIRECTORY',26:'WRITE PROTECT ON',30:'SYNTAX ERROR',31:'UNKNOWN COMMAND',33:'NO FILENAME',
    39:'DIRECTORY NOT FOUND',61:'FILE NOT OPEN',62:'FILE NOT FOUND',63:'FILE EXISTS',64:'FILE TYPE MISMATCH',72:'DISK FULL',73:'NETZ128 1.0',74:'DRIVE NOT READY'}
class Problem(Exception):
    def __init__(self,code,track=0):self.code=code;self.track=track

def show(name):
    """Dateiname des Mac in PETSCII, Kleinbuchstaben wie ohne SHIFT getippt"""
    out=bytearray()
    for ch in name:
        c=ord(ch)
        if 97<=c<=122 or 65<=c<=90:c&=0xdf
        elif c<32 or c>126 or ch in '",*?:=':c=0x2d
        elif ch=='_':c=0xa4
        out.append(c)
    return bytes(out)
def plain(b):
    """PETSCII in das, was der Mac als Namen bekommt"""
    return ''.join(chr(c+32) if 65<=c<=90 else chr(c-96) if 0xc1<=c<=0xda else '_' if c==0xa4 else chr(c) if 32<=c<127 else '-' for c in b)
def fold(b):return bytes(c-128 if 0xc1<=c<=0xda else c for c in b)
def matches(name,pattern):
    name,pattern=fold(name)[:16],fold(pattern)
    for i,p in enumerate(pattern):
        if p==42:return True
        if i>=len(name) or p!=63 and p!=name[i]:return False
    return len(name)==len(pattern) or len(pattern)>16 and len(name)==16

class Entry:
    def __init__(self,name,kind,size,open_,blocks=None):
        self.name,self.kind,self.size,self.read=name,kind,size,open_
        self.blocks=(size+253)//254 if blocks is None else blocks

class Folder:
    readonly=False
    def __init__(self,path,root):self.path,self.root=path,root
    @property
    def title(self):return show(self.path.name if self.path!=self.root else 'C128 NETZ')
    def entries(self):
        out=[]
        for p in sorted(self.path.iterdir(),key=lambda p:p.name.lower()):
            if p.name.startswith('.') or not self.inside(p):continue
            try:
                if p.is_dir():out.append((Entry(show(p.name),'dir',0,None),p));continue
                if not p.is_file():continue
                size=p.stat().st_size
            except OSError:continue
            ext=p.suffix.lower();kind=ext[1:] if ext[1:] in TYPES[1:4] else 'prg'
            if ext in IMAGES:kind=ext[1:]
            out.append((Entry(show(p.stem if ext[1:]==kind and kind in TYPES else p.name),kind,size,p.read_bytes),p))
        return out
    def inside(self,p):
        try:return p.resolve().is_relative_to(self.root)
        except OSError:return False
    def target(self,name,kind):
        n=plattform.name(plain(name).replace('/','-').strip())
        if not n or n.startswith('.'):raise Problem(33)
        return self.path/f'{n}.{kind}'
    def retire(self,p):
        """Nichts geht verloren: verschieben statt löschen"""
        bin_=self.root/'.geloescht';bin_.mkdir(exist_ok=True)
        t=bin_/f'{time.strftime("%Y%m%d-%H%M%S")}-{p.name}';i=1
        while t.exists():i+=1;t=bin_/f'{time.strftime("%Y%m%d-%H%M%S")}-{i}-{p.name}'
        p.rename(t)

class Image:
    """D64, D71 und D81, nur lesend"""
    readonly=True
    def __init__(self,path):
        self.path=path;self.data=path.read_bytes();ext=path.suffix.lower()
        if ext=='.d81':self.tracks=[40]*80;self.head=(40,0);self.dir=(40,3);self.at=4
        else:
            side=[21]*17+[19]*7+[18]*6+[17]*5
            self.tracks=side*2 if ext=='.d71' else side+[17]*5
            self.head=(18,0);self.dir=(18,1);self.at=0x90
        if len(self.data)<sum(self.tracks[:80 if ext=='.d81' else 70 if ext=='.d71' else 35])*256:raise Problem(74)
        self.title=self.sector(*self.head)[self.at:self.at+16].rstrip(b'\xa0')
    def sector(self,t,s):
        if not 1<=t<=len(self.tracks) or s>=self.tracks[t-1]:raise Problem(74)
        a=(sum(self.tracks[:t-1])+s)*256;b=self.data[a:a+256]
        if len(b)<256:raise Problem(74)
        return b
    def chain(self,t,s):
        out=bytearray();seen=set()
        while t:
            if (t,s) in seen:raise Problem(74)
            seen.add((t,s));b=self.sector(t,s);t,s=b[0],b[1]
            out+=b[2:] if t else b[2:s+1]
        return bytes(out)
    def entries(self):
        out=[];t,s=self.dir;seen=set()
        while t and (t,s) not in seen:
            seen.add((t,s));b=self.sector(t,s)
            for i in range(0,256,32):
                e=b[i:i+32]
                if e[2]&15 in(1,2,3) and e[2]&128:
                    out.append((Entry(e[5:21].rstrip(b'\xa0'),TYPES[e[2]&15],0,lambda t=e[3],s=e[4]:self.chain(t,s),e[30]+256*e[31]),None))
            t,s=b[0],b[1]
        return out

class Drive:
    """Zustand des Laufwerks. Überlebt die Verbindung, wie Ordner und Meldung bei einem echten."""
    def __init__(self,root):
        self.root=Path(root).resolve();self.place=Folder(self.root,self.root);self.files={};self.lock=threading.Lock();self.ok(73)
    def ok(self,code=0,track=0):self.status=b'%02d, %s,%02d,00\r'%(code,MESSAGE[code].encode(),track)
    def attempt(self,f,*a):
        """Führt etwas aus, merkt sich die Meldung. Rückgabe: Fehlernummer und Ergebnis"""
        try:self.ok();return 0,f(*a)
        except Problem as e:self.ok(e.code,e.track);return e.code if e.code>=20 else 0,None
        except OSError as e:print('Fehler:',e,flush=True);self.ok(74);return 74,None
    # --- Namen
    def split(self,b):
        """[@][0:]name[,typ][,modus]"""
        parts=b.split(b',');name=parts[0];over=name[:1]==b'@'
        if over:name=name[1:]
        name=re.sub(rb'^\d?:',b'',name)
        flags={fold(p.strip())[:1] for p in parts[1:]}
        kind=next((k for k,c in (('seq',b'S'),('prg',b'P'),('usr',b'U')) if c in flags),None)
        return name,over,kind,next((c for c in (b'W',b'A',b'M') if c in flags),b'R')
    def find(self,name,kind=None):
        for e,p in self.place.entries():
            if e.kind!='dir' and matches(e.name,name) and kind in(None,e.kind):return e,p
        raise Problem(62)
    # --- Verzeichnis als BASIC-Programm
    def listing(self,name):
        name=re.sub(rb'^\d?:?',b'',name[1:]);kind=None
        if b'=' in name:name,k=name.split(b'=',1);kind=plain(k[:1])
        pats=[p for p in name.split(b',') if p]
        out=bytearray(b'\1\x1c')
        def line(n,b):out.extend(b'\1\1'+min(n,65535).to_bytes(2,'little')+b+b'\0')
        title=self.place.title[:16]
        line(0,b'\x12"'+title.ljust(16)+b'" 00 2A')
        for e,_ in self.place.entries():
            if pats and not any(matches(e.name,p) for p in pats) or kind and e.kind[0]!=kind:continue
            pad=b' '*(3-min(3,len(str(e.blocks))) +1)
            line(e.blocks,pad+b'"'+(e.name[:16]+b'"').ljust(18)+e.kind.upper().encode())
        free=0 if self.place.readonly else 65535
        line(free,b'BLOCKS FREE.')
        return bytes(out)+b'\0\0'
    def content(self,b):
        if b[:1]==b'$':return self.listing(b)
        name,_,kind,_=self.split(b)
        if not name:raise Problem(33)
        return self.find(name,kind)[0].read()
    # --- Befehle
    def open(self,chan,b):
        self.files.pop(chan,None)
        if chan==15:
            if b:self.command(b)
            return
        name,over,kind,mode=self.split(b)
        if chan==1 and b[:1]!=b'$':mode=b'W';kind=kind or 'prg'
        if mode in b'WA':
            if self.place.readonly:raise Problem(26)
            if not name or re.search(rb'[*?]',name):raise Problem(33)
            old=next((p for e,p in self.place.entries() if e.kind!='dir' and fold(e.name)==fold(name)),None)
            if mode==b'A':
                if not old:raise Problem(62)
                self.files[chan]=['a',old,bytearray()];return
            if old and not over:raise Problem(63)
            self.files[chan]=['w',(old,self.place.target(name,kind or 'seq'),self.place),bytearray()];return
        self.files[chan]=['r',self.content(b),0]
    def close(self,chan):
        f=self.files.pop(chan,None)
        if not f or f[0]=='r':return
        if f[0]=='a':
            with f[1].open('ab') as h:h.write(f[2])
            return
        old,new,place=f[1]
        if old and old.exists():place.retire(old)
        if new.exists():place.retire(new)
        new.write_bytes(f[2]);print(f'geschrieben: {new.name}, {len(f[2])} Bytes',flush=True)
    def closeall(self):
        for c in list(self.files):self.attempt(self.close,c)
    def chdir(self,b):
        b=b.lstrip(b':')
        absolute=b[:1]==b'/'
        here=Folder(self.root,self.root) if absolute else self.place
        for part in b.split(b'/'):
            if not part:continue
            if part in(b'_',b'\x5f',b'..'):
                p=here.path.parent
                here=Folder(p,self.root) if here.path!=self.root else here
                continue
            if isinstance(here,Image):raise Problem(39)
            hit=next((p for e,p in here.entries() if (e.kind=='dir' or '.'+e.kind in IMAGES) and matches(e.name,part)),None)
            if not hit:raise Problem(39)
            here=Folder(hit,self.root) if hit.is_dir() else Image(hit)
        self.place=here
    def command(self,b):
        b=b.rstrip(b'\r');u=fold(b);word,_,arg=b.partition(b':');w=fold(word)
        if u[:2]==b'CD':return self.chdir(b[2:])
        if u[:1]==b'I' or u[:1]==b'V':return
        if u[:2] in(b'UI',b'UJ',b'U9',b'U:'):raise Problem(73)
        if self.place.readonly and w[:1] in b'SRCMN':raise Problem(26)
        if u[:2]==b'MD':
            n=plattform.name(plain(arg).replace('/','-').strip())
            if not n or n.startswith('.'):raise Problem(33)
            if (self.place.path/n).exists():raise Problem(63)
            (self.place.path/n).mkdir();return
        if w[:1]==b'S' and arg:
            n=0
            for pat in arg.split(b','):
                pat=re.sub(rb'^\d?:',b'',pat)
                for e,p in self.place.entries():
                    if pat and e.kind!='dir' and matches(e.name,pat):self.place.retire(p);n+=1
            raise Problem(1,min(n,99))
        if w[:1] in(b'R',b'C') and b'=' in arg:
            new,src=arg.split(b'=',1)
            src=[re.sub(rb'^\d?:',b'',x) for x in src.split(b',')]
            if any(fold(e.name)==fold(new) for e,_ in self.place.entries()):raise Problem(63)
            hits=[self.find(x) for x in src];e,p=hits[0]
            image='.'+e.kind in IMAGES;t=self.place.target(new,e.kind if image or e.kind in TYPES else 'prg')
            if image and t.stem.endswith('.'+e.kind):t=t.with_name(t.stem)      # BILD.D64 nicht zu bild.d64.d64
            if w[:1]==b'R':p.rename(t)
            else:t.write_bytes(b''.join(h[0].read() for h in hits))
            return
        raise Problem(31)
    # --- Aufträge von NETZ128
    def serve(self,op,chan,data):
        if op==79 and chan==15 and not data:return b'\0'                                    # nur Meldung lesen
        if op==79:return bytes([self.attempt(self.open,chan,data)[0]])                       # O
        if op==67:return bytes([self.attempt(self.close,chan)[0] if self.files.get(chan,'r')[0]!='r' else self.close(chan) or 0])  # C
        if op==76:                                                                            # L
            code,b=self.attempt(self.content,data)
            if not code and len(b)<2:self.ok(62);code=62
            return bytes([code]) if code else b'\0'+(len(b)-2).to_bytes(3,'little')+b
        if op==87:                                                                            # W
            if chan==15:return bytes([self.attempt(self.command,data)[0]])
            f=self.files.get(chan)
            if not f or f[0]=='r':self.ok(61);return b'\x3d'
            f[2]+=data;return b'\0'
        if op==82:                                                                            # R
            if chan==15:b=self.status;self.ok();return bytes([len(b),1])+b
            f=self.files.get(chan)
            if not f or f[0]!='r':return b'\0\1'
            b=f[1][f[2]:f[2]+254];f[2]+=len(b);return bytes([len(b),f[2]>=len(f[1])])+b
        if op==85:                                                                            # U
            f=self.files.get(chan)
            if f and f[0]=='r':f[2]=max(0,f[2]-self.back)
            return b'\0'
        raise ConnectionError(f'Unbekannter Auftrag {op}')

def talk(drive,s,tokens):
    s.settimeout(15);s.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
    if sys.platform=='darwin':
        try:s.setsockopt(socket.IPPROTO_TCP,0x103,1)      # TCP_SENDMOREACKS, siehe remote.py
        except OSError:pass
    def exact(n):
        b=b''
        while len(b)<n:
            x=s.recv(n-len(b))
            if not x:raise EOFError
            b+=x
        return b
    code=exact(8)
    if not any([hmac.compare_digest(code,t) for t in tokens]):raise ConnectionError('falscher Code')
    s.sendall(b'\1');s.settimeout(None)
    with drive.lock:
        try:
            while True:
                op,chan,n=exact(3)
                drive.back=n
                s.sendall(drive.serve(op,chan&15,b'' if op==85 else exact(n)))
        except EOFError:pass
        finally:drive.closeall()
def listen(root,token,host='',port=PORT,peer=None):
    tokens=[token] if isinstance(token,bytes) else token;drive=Drive(root);l=socket.socket();plattform.share(l);l.bind((host,port));l.listen(4)
    def one(s,a):
        try:
            if peer and a[0]!=peer:print('abgewiesen:',a[0],flush=True);return
            talk(drive,s,tokens)
        except (OSError,EOFError,ConnectionError) as e:print('Verbindung beendet:',e or 'vorzeitig',flush=True)
        finally:s.close()
    def run():
        while True:
            try:s,a=l.accept()
            except OSError:return
            s.setsockopt(socket.SOL_SOCKET,socket.SO_KEEPALIVE,1)
            threading.Thread(target=one,args=(s,a),daemon=True).start()
    threading.Thread(target=run,daemon=True).start()
    return drive,l
def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('ordner',nargs='?',default=str(Path.home()/'C128-Netz'));p.add_argument('--mac',help='eigene Adresse, sonst selbst ermittelt');p.add_argument('--esp',help='Adresse des ESP32, sonst aus C128.TXT');p.add_argument('--port',type=int)
    a=p.parse_args();import konfig
    # NETZ128 meldet sich mit dem Code von REMOTE128, ältere Fassungen mit einem eigenen.
    try:konfig.service(a,HERE/'.env.token',HERE.parent/'Remote128/.env.token',port=PORT)
    except konfig.Problem as e:sys.exit(str(e))
    root=Path(a.ordner).expanduser();root.mkdir(parents=True,exist_ok=True)
    listen(root,[x.encode() for x in a.codes],a.mac,a.port,a.esp)
    print(f'Netzlaufwerk: {root} auf Port {a.port}, nur für {a.esp}. Ende mit CTRL-C.',flush=True)
    try:
        while True:time.sleep(3600)         # ein Event ließe sich unter Windows nicht mit CTRL-C beenden
    except KeyboardInterrupt:pass
if __name__=='__main__':main()
