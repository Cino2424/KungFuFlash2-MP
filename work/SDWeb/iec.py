"""Laufwerke am seriellen Bus des C128, gedacht für das SD2IEC. Der Mac lädt über
REMOTE128 ein Hilfsprogramm (c128/iec.s) in den Speicher und startet es mit SYS. Es
ruft das KERNAL auf und kehrt nach jedem Vorgang zu BASIC zurück."""
import binascii, contextlib, re
from cards import CONTROL, MIB, CardError
from helper import *

BUF,CHUNK=0x9000,4096
OLD='KFFWEB.OLD'

def topet(text):
    """Kleinbuchstaben sind auf dem C128 die normalen, Großbuchstaben die mit SHIFT."""
    out=bytearray()
    for ch in text:
        c=ord(ch)
        if 97<=c<=122:c-=32
        elif 65<=c<=90:c+=128
        elif ch=='~':c=255          # so zeigt das SD2IEC gekürzte lange Namen
        elif 0xe000<=c<0xe100:c-=0xe000         # ohne Entsprechung, siehe frompet
        elif not 32<=c<=126:raise CardError(f'Das Zeichen {ch!r} geht auf diesem Laufwerk nicht')
        out.append(c)
    return bytes(out)
def frompet(b):
    return ''.join(chr(c+32) if 65<=c<=90 else chr(c-128) if 0xc1<=c<=0xda else '~' if c==255 else chr(c) if 32<=c<126 and not 97<=c<=122 else chr(0xe000+c) for c in b)
def dosname(name,new=False):
    # Platzhalter würden beim Löschen auch andere Dateien treffen.
    if not name or re.search(r'[":*?,=/\r]',name) or name[0]==' ' or name[-1]==' ':raise CardError(f'„{name}“ ist als Name auf diesem Laufwerk nicht möglich')
    if new and len(name)>16:raise CardError('Auf dem SD2IEC höchstens 16 Zeichen')
    return topet(name)
def split(path):
    if not path.startswith('/'):raise CardError('Pfad muss mit / beginnen')
    parts=[p for p in path.split('/') if p];[dosname(p) for p in parts];return parts

ERRORS={20:'Lesefehler',25:'Schreibfehler',26:'Schreibgeschützt',30:'Befehl nicht möglich',31:'Befehl nicht möglich',32:'Name zu lang',33:'Name nicht möglich',
        34:'Name fehlt',39:'Ordner nicht gefunden',60:'Die Datei ist noch offen',62:'Datei oder Ordner nicht gefunden',63:'Den Namen gibt es dort schon',64:'Falscher Dateityp',
        70:'Kein Kanal frei',71:'Verzeichnisfehler',72:'Das Laufwerk ist voll',74:'Keine Karte oder Diskette im Laufwerk'}

class Iec(Helper):
    limit=16*MIB
    caps=['write','read','mkdir','delete','rename','space']
    def __init__(self,dev=9,label='SD2IEC (U9)',control=CONTROL,pause=.03,patience=120):
        super().__init__(control,BUF,pause,patience);self.dev=dev;self.label=label;self.free=None;self.open=False
    @contextlib.contextmanager
    def session(self):
        if self.depth and self.open:yield;return
        with self.running():
            self.open=True
            try:self.do(OPENFILE,COMMAND,15);self.status();yield
            finally:
                self.open=False
                try:self.do(CLOSEFILE,DATA);self.do(CLOSEFILE,COMMAND)
                except CardError:pass
    def fetch(self,count,lfn):
        """Liest vom Laufwerk in den Puffer und weiter zum Mac."""
        st,got,crc=self.do(READ,lfn,count=count);data=b''
        if got:
            for _ in range(4):
                data=self.get(BUF,got)
                if binascii.crc_hqx(data,0)==crc:break
            else:raise CardError('Übertragung vom C128 gestört')
        return st,data
    def push(self,data,lfn):
        want=binascii.crc_hqx(data,0)
        for _ in range(4):
            self.put(BUF,data)
            if self.get(BUF,1)==data[:1]:
                try:st,got,_=self.do(WRITE,lfn,count=len(data),want=want)
                except CardError as e:
                    if 'Fehler 240' in str(e):continue      # im Speicher kam etwas anderes an
                    raise
                if st or got!=len(data):raise CardError('Das Laufwerk nimmt keine Daten mehr an')
                return
        raise CardError('Übertragung zum C128 gestört')
    def status(self):
        text=self.fetch(100,COMMAND)[1].decode('latin-1').strip()
        self.message=text;self.code=int(text[:2]) if text[:2].isdigit() else 99
        return self.code
    def check(self):
        if self.status()>=20:raise CardError(ERRORS.get(self.code) or f'Das Laufwerk meldet: {frompet(self.message.encode("latin-1"))}')
        return self.code
    def dos(self,command,check=True):
        if len(command)>100:raise CardError('Der Pfad ist für das Laufwerk zu lang')
        self.push(command,COMMAND)
        return self.check() if check else self.status()
    # --- Ordner
    def folder(self,path):
        """Vom Stammordner aus hinein. Vorher aus einem geöffneten Image heraus."""
        parts=split(path);left=b'CD\x5f'
        for _ in range(2):self.push(left,COMMAND)
        if self.dos(b'CD//',False)>=30 and parts:raise CardError('Dieses Laufwerk kennt keine Ordner')
        for p in parts:self.dos(b'CD:'+dosname(p))
    def entries(self):
        self.do(OPENFILE,DATA,0,b'$');raw=b''
        while True:
            st,data=self.fetch(CHUNK,DATA);raw+=data
            if st or not data:break
            if len(raw)>200000:raise CardError('Das Verzeichnis ist zu groß')
        self.do(CLOSEFILE,DATA);self.check()
        out=[];pos=2;first=True
        while pos+4<=len(raw) and raw[pos:pos+2]!=b'\0\0':
            low,blocks=raw[pos],raw[pos+2]+256*raw[pos+3];end=raw.find(b'\0',pos+4)
            if end<0:break
            line=raw[pos+4:end];pos=end+1
            if first:first=False;continue
            m=re.match(rb'\s*"([^"]*)"(.*)',line,re.S)
            if not m:self.free=blocks*254 if blocks<65535 else None;continue      # mehr zeigt das SD2IEC nicht an
            kind=m[2].strip(b' \xa0*<').decode('latin-1')[:3]
            # Das SD2IEC verrät die genaue Größe: Rest der Länge durch 254, plus 2.
            size=0 if not blocks else (blocks-1)*254+low-2 if 3<=low else blocks*254
            if m[1] in (b'.',b'..'):continue
            out.append(dict(name=frompet(m[1]),folder=kind=='DIR',size=0 if kind=='DIR' else size,date=None,type=kind))
        return out
    def list(self,path):
        with self.session():self.folder(path);return self.entries()
    def checkname(self,path):split(path);dosname(path.rpartition('/')[2],True)
    def space(self):return dict(free=self.free,total=None) if self.free is not None else None
    def enter(self,path):
        folder,_,name=path.rpartition('/');self.folder(folder or '/');return name
    # --- Dateien
    def find(self,name,entries=None):
        return next((e for e in entries or self.entries() if e['name'].casefold()==name.casefold()),None)
    def mkdir(self,path):
        with self.session():self.dos(b'MD:'+dosname(self.enter(path),True))
    def same(self,name,item):
        e=self.find(name)
        if not e:raise CardError('Das gibt es auf dem Laufwerk nicht mehr')
        if e['folder']!=item['folder'] or not e['folder'] and e['size']!=item['size']:raise CardError('Hat sich seit der Anzeige geändert, bitte neu laden')
    def scratch(self,name):
        self.dos(b'S0:'+dosname(name))
        if self.code!=1 or self.message.split(',')[2:3] in ([],['00']):raise CardError('Das Laufwerk hat nichts gelöscht, vielleicht ist die Datei geschützt')
    def delete(self,path,item):
        with self.session():
            name=self.enter(path);self.same(name,item)
            if item['folder']:self.dos(b'RD:'+dosname(name))
            else:self.scratch(name)
    def rename(self,old,new,item):
        if old.rpartition('/')[0]!=new.rpartition('/')[0]:raise CardError('Verschieben zwischen Ordnern kann dieses Laufwerk nicht')
        target=dosname(new.rpartition('/')[2],True)
        with self.session():
            name=self.enter(old);self.same(name,item)
            self.dos(b'R0:'+target+b'='+dosname(name))
    def read(self,path,item,out,report):
        with self.session():
            name=self.enter(path);kind={'SEQ':b'S','USR':b'U'}.get(item.get('type'),b'P');pos=0
            self.do(OPENFILE,DATA,2,b'0:'+dosname(name)+b','+kind+b',R');self.check()
            while True:
                report('lesen',pos);st,data=self.fetch(CHUNK,DATA);out.write(data);pos+=len(data)
                if st&0x40:break
                if st or not data:self.check();raise CardError('Lesefehler am Laufwerk')
            self.do(CLOSEFILE,DATA);self.check()
    def upload(self,path,f,size,overwrite,report,date=None):
        if not size:raise CardError('Leere Dateien gehen auf diesem Laufwerk nicht')
        name=path.rpartition('/')[2];raw=dosname(name,True)
        with self.session():
            report('prüfen',0);self.enter(path);files=self.entries();old=self.find(name,files)
            if old:
                if old['folder']:raise CardError('Dort gibt es einen Ordner mit diesem Namen')
                if not overwrite:raise CardError('Die Datei gibt es schon')
                if self.find(OLD,files):raise CardError(f'Im Ordner liegt noch {OLD} von einem Abbruch. Das ist die alte Fassung einer Datei, bitte erst umbenennen')
                self.dos(b'R0:'+topet(OLD)+b'='+dosname(old['name']))
            made=False
            try:
                self.do(OPENFILE,DATA,2,b'0:'+raw+b',P,W');self.check();made=True
                crcs=[]
                for pos in range(0,size,CHUNK):
                    report('schreiben',pos);f.seek(pos);b=f.read(CHUNK)
                    crcs.append((len(b),binascii.crc_hqx(b,0)));self.push(b,DATA)
                self.do(CLOSEFILE,DATA);self.check()
                self.do(OPENFILE,DATA,2,b'0:'+raw+b',P,R');self.check();pos=0
                for i,(n,crc) in enumerate(crcs):
                    report('zurücklesen',pos);st,got,back=self.do(CHECK,DATA,count=n);pos+=got
                    if (got,back)!=(n,crc) or (st&0x40!=0)!=(i==len(crcs)-1):raise CardError('Die Datei auf dem Laufwerk weicht ab')
                self.do(CLOSEFILE,DATA)
            except BaseException as e:
                # Die neue Datei ist unvollständig: weg damit, die alte bekommt ihren Namen zurück.
                try:
                    self.do(CLOSEFILE,DATA);self.status()
                    if made:self.scratch(name)
                    if old:self.dos(b'R0:'+dosname(old['name'])+b'='+topet(OLD))
                except CardError:
                    if old:raise CardError(f'{e}. Die alte Fassung liegt als {OLD} im Ordner') from e
                raise
            if old:self.scratch(OLD)
    def refresh(self):pass
