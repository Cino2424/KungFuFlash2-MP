"""Zugriff auf die Karten: KFF2 über USB oder WLAN. Das SD2IEC steht in iec.py."""
import json, os, plistlib, re, secrets, select, struct, subprocess, sys
import tempfile, threading, time, unicodedata, zlib
from pathlib import Path
try:import fcntl, termios, tty
except ImportError:fcntl=termios=tty=None       # Windows. Nur USB braucht sie, und das gibt es nur am Mac

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'Konfig128'))
import plattform
CONTROL=Path.home()/'.remote128.sock'
MIB=1<<20
OWN=('KFFWEB.TMP','KFFWEB.OLD')

class CardError(Exception):pass
class Cancelled(CardError):pass

def crc_file(f):
    f.seek(0);crc=0
    while b:=f.read(MIB):crc=zlib.crc32(b,crc)
    f.seek(0);return crc

def encode(path):
    """Absoluter Pfad. Die Firmware nimmt die Bytes unverändert als Unicode, also gilt Latin-1 wie am Mac geschrieben."""
    path=unicodedata.normalize('NFC',path)
    if not path.startswith('/'):raise CardError('Pfad muss mit / beginnen')
    path='/'+'/'.join(p for p in path.split('/') if p)
    for part in path[1:].split('/') if path!='/' else []:
        if part.startswith('.') or part[-1] in '. ' or part[0]==' ' or re.search(r'[\x00-\x1f\x7f-\x9f\\:*?"<>|]',part) or part.upper() in OWN:
            raise CardError(f'„{part}“ ist als Name auf der Karte nicht möglich')
    try:raw=path.encode('latin-1')
    except UnicodeEncodeError as e:
        raise CardError(f'Das Zeichen {path[e.start]!r} ist auf der Karte nicht möglich') from e
    if len(raw)>200:raise CardError('Der Pfad ist zu lang')
    return raw
def join(folder,name):
    if '/' in name or not name:raise CardError('Ungültiger Name')
    return folder.rstrip('/')+'/'+name

# ----------------------------------------------------------------------- USB
def usb_port():
    """Gerätedatei des KFF2. Andere serielle Geräte werden nicht angesprochen."""
    try:out=subprocess.run(['ioreg','-a','-l','-r','-n','Kung Fu Flash 2'],capture_output=True,timeout=5).stdout
    except (OSError,subprocess.TimeoutExpired):return None
    def walk(o):
        if isinstance(o,dict):
            if 'IOCalloutDevice' in o:return o['IOCalloutDevice']
            o=list(o.values())
        if isinstance(o,list):
            for x in o:
                if r:=walk(x):return r
    try:return walk(plistlib.loads(out)) if out.strip() else None
    except (ValueError,plistlib.InvalidFileException):return None

class Usb:
    """Dateidienst der KFF2-Firmware (usb_files.c), nur solange das KFF2-Menü läuft."""
    limit=256*MIB
    label='KFF2-Karte (USB)'
    caps=['write','read']
    ERRORS={1:'Datei oder Ordner lässt sich nicht öffnen',2:'Schreibfehler, ist die Karte voll?',
            3:'Lesefehler auf der Karte',4:'Prüfsumme falsch',5:'KFF2 hat zu lange gewartet',6:'Pfad nicht möglich'}
    def __init__(self,opener=None,backup=HERE/'backup'):
        self.opener=opener or self.open;self.lock=threading.RLock();self.backup=backup
    @staticmethod
    def open():
        port=usb_port()
        if not port:raise CardError('KFF2 nicht per USB gefunden. Kabel anschließen und C128 einschalten')
        try:
            fd=os.open(port,os.O_RDWR|os.O_NOCTTY|os.O_NONBLOCK)
            fcntl.ioctl(fd,termios.TIOCEXCL);tty.setraw(fd)
        except OSError as e:raise CardError(f'{port} lässt sich nicht öffnen: {e.strerror}') from e
        return fd,fd
    def start(self,cmd):
        self.r,self.w=self.opener();self.buf=b''
        try:
            while select.select([self.r],[],[],.05)[0]:
                if not os.read(self.r,4096):raise CardError('USB-Verbindung getrennt')
            self.send(b'EFSTART:'+cmd+b'\0')
            seen=b''
            while not seen.endswith(b'\xa5KFFSD'):
                try:seen=(seen+self.take(1,4))[-6:]
                except TimeoutError:raise CardError('KFF2 antwortet nicht. Ist das KFF2-Menü auf dem Bildschirm?') from None
        except BaseException:self.stop();raise
    def stop(self):
        for fd in {self.r,self.w}:
            try:os.close(fd)
            except OSError:pass
    def send(self,data,timeout=10):
        view=memoryview(data);end=time.monotonic()+timeout
        while view:
            if not select.select([],[self.w],[],max(0,end-time.monotonic()))[1]:raise CardError('KFF2 nimmt keine Daten an')
            try:view=view[os.write(self.w,view[:4096]):]
            except BlockingIOError:time.sleep(.001)
            except OSError as e:raise CardError('USB-Verbindung getrennt') from e
    def take(self,n,timeout=15):
        end=time.monotonic()+timeout
        while len(self.buf)<n:
            if not select.select([self.r],[],[],max(0,end-time.monotonic()))[0]:raise TimeoutError
            try:b=os.read(self.r,65536)
            except BlockingIOError:continue
            except OSError:b=b''
            if not b:raise CardError('USB-Verbindung getrennt')
            self.buf+=b
        out,self.buf=self.buf[:n],self.buf[n:];return out
    def status(self):
        s=self.take(1)[0]
        if s&127:raise CardError(self.ERRORS.get(s&127,f'Fehler {s}'))
    def session(self,cmd,work):
        with self.lock:
            self.start(cmd)
            try:return work()
            except TimeoutError:raise CardError('KFF2 antwortet nicht mehr') from None
            finally:self.stop()
    def list(self,path):
        raw=encode(path)
        def work():
            self.send(bytes([0,len(raw)])+raw);self.status();out=[]
            while (kind:=self.take(1)[0])!=255:
                size=int.from_bytes(self.take(4),'little');name=self.take(self.take(1)[0]).decode('latin-1')
                out.append(dict(name=name,folder=kind==1,size=size,date=None))
            self.status();return [e for e in out if e['name'].upper()!=OWN[0]]
        return self.session(b'DIR',work)
    def get(self,raw,out,report=lambda n:None):
        def work():
            self.send(bytes([len(raw)])+raw);self.status()
            size=int.from_bytes(self.take(4),'little');total=done=0
            while done<size:
                b=self.take(min(4096,size-done));out.write(b);total+=sum(b);done+=len(b)
                report(done);self.send(b'\0')
            if int.from_bytes(self.take(4),'little')!=total&0xffffffff:raise CardError('Lesefehler auf der Karte')
            return size
        return self.session(b'GET',work)
    def put(self,raw,f,size,report=lambda n:None):
        folder,_,name=raw.rpartition(b'/')
        folder=folder or b'/'
        def work():
            self.send(bytes([len(folder)])+folder+bytes([len(name)])+name+struct.pack('<I',size));self.status()
            total=done=0;f.seek(0)
            while done<size:
                report(done)            # wirft bei Abbruch, das KFF2 löscht den Rest nach 2 s
                b=f.read(4096);self.send(b);self.status();total+=sum(b);done+=len(b)
            self.send(struct.pack('<I',total&0xffffffff));self.status();report(done)
        return self.session(b'PUT',work)
    def checkname(self,path):encode(path)
    def space(self):return None
    def read(self,path,item,out,report):
        if self.get(encode(path),out,lambda n:report('lesen',n))!=item['size']:raise CardError('Hat sich seit der Anzeige geändert, bitte neu laden')
    def upload(self,path,f,size,overwrite,report,date=None):
        raw=encode(path);folder,_,name=path.rpartition('/');old=None
        with self.lock:
            report('prüfen',0)
            for e in self.list(folder or '/'):
                if e['name'].casefold()==name.casefold():
                    if e['folder']:raise CardError('Dort gibt es einen Ordner mit diesem Namen')
                    if not overwrite:raise CardError('Die Datei gibt es schon')
                    # Die Firmware überschreibt direkt. Deshalb die alte Fassung vorher auf den Mac holen.
                    self.backup.mkdir(exist_ok=True)
                    old=self.backup/f'{time.strftime("%Y%m%d-%H%M%S")}-{secrets.token_hex(2)}-{name}'
                    report('sichern',0)
                    with old.open('xb') as b:self.get(raw,b)
            try:
                self.put(raw,f,size,lambda n:report('schreiben',n))
                report('zurücklesen',0)
                with tempfile.TemporaryFile() as back:
                    self.get(raw,back,lambda n:report('zurücklesen',n))
                    if back.tell()!=size or crc_file(back)!=crc_file(f):raise CardError('Die Datei auf der Karte weicht ab')
            except CardError as e:
                if not old:raise
                for _ in range(3):
                    time.sleep(2.5)         # so lange wartet das KFF2 noch auf Daten
                    try:
                        with old.open('rb') as b:self.put(raw,b,old.stat().st_size)
                        break
                    except CardError:pass
                else:raise CardError(f'{e}. Die alte Fassung liegt nur noch in backup/{old.name}') from e
                raise type(e)(f'{e}. Die alte Fassung ist wieder auf der Karte') from e
    def refresh(self):self.session(b'MNU',self.status)

# ---------------------------------------------------------------------- WLAN
class Lost(CardError):pass
class Remote:
    """Befehle an den laufenden Dienst remote.py."""
    def __init__(self,control=CONTROL):self.control=control
    def remote(self,*items,timeout=40):
        try:
            with plattform.connect(self.control,timeout) as s:
                s.sendall(json.dumps(items).encode()+b'\n')
                line=s.makefile('rb').readline()
            out=json.loads(line)
        except (OSError,ValueError) as e:raise Lost('Der Empfänger läuft nicht') from e
        if not out['ok']:raise Lost(out['text'])
        return out['text']
    def peek(self,addr,n,bank='15'):
        text=self.remote('peek',f'{addr:04X}',str(n),bank)
        b=bytes.fromhex(''.join(line[6:] for line in text.splitlines()))
        if len(b)!=n:raise Lost('Antwort unvollständig')
        return b

HELLO,LIST,NEXT,MKDIR,BEGIN,WRITE,VERIFY,COMMIT,ABORT,DELETE,SOURCE,RENAME,COPY,STAMP,OPEN,READ,SPACE,START,GO=range(1,20)
OK,BADCRC,STATE,OFFSET=1,2,4,10
RAM,BATCH,RAMSIZE=0x5000,72,4096         # Puffer des Hilfsprogramms, 72 Blöcke sind etwa 16 KB
def fatdate(t):
    """Sekunden seit 1970 in das Datum einer FAT-Karte, Ortszeit."""
    d=time.localtime(t) if t else None
    if not d or not 1980<=d.tm_year<=2107:return None
    return struct.pack('<HH',d.tm_hour<<11|d.tm_min<<5|d.tm_sec//2,(d.tm_year-1980)<<9|d.tm_mon<<5|d.tm_mday)
def unixdate(b):
    t,d=struct.unpack('<HH',b)
    if not t and d==(2025-1980)<<9|1<<5|1:return None      # das KFF2 hat keine Uhr und schreibt immer dieses Datum
    try:return int(time.mktime(((d>>9)+1980,d>>5&15,d&31,t>>11,t>>5&63,(t&31)*2,0,0,-1))) if d>>5&15 and d&31 else None
    except (OverflowError,ValueError):return None

SPT=(21,)*17+(19,)*7+(18,)*6+(17,)*12           # Sektoren je Spur bis Spur 42
def sector(kind,track,number):
    """Lage eines Sektors in D64, D71 oder D81, None außerhalb."""
    if kind=='D81':return ((track-1)*40+number)*256 if 1<=track<=80 and number<40 else None
    side=kind=='D71' and track>35
    if side:track-=35
    if not 1<=track<=(35 if kind=='D71' else 42) or number>=SPT[track-1]:return None
    return (side*683+sum(SPT[:track-1])+number)*256
def is_native(path,size,get):
    """get(Lage, Anzahl) liest aus der Datei. Bei Disketten zählt das erste PRG."""
    name=path.rpartition('/')[2];kind=name.rpartition('.')[2].upper() if '.' in name else 'PRG'
    if kind=='PRG':return get(0,2)==b'\1\x1c'
    if kind not in('D64','D71','D81'):return False
    at,seen=(40,3) if kind=='D81' else (18,1),set()
    while at[0] and at not in seen:
        seen.add(at);pos=sector(kind,*at);b=get(pos,256) if pos is not None else b''
        if len(b)<256:return False
        for i in range(0,256,32):
            if b[i+2]&7==2 and b[i+3]:
                pos=sector(kind,b[i+3],b[i+4]);return pos is not None and get(pos,4)[2:]==b'\1\x1c'
        at=b[0],b[1]
    return False

class Wlan(Remote):
    """Fenster $DF00 der Firmware ab 2.T5 (t80web.h), angesprochen über remote.py.
    Mit eingeschalteter REU (ab 2.T7) stehen die Antworten ab $DF20."""
    limit=16*MIB
    label='KFF2-Karte'
    BLOCK=209
    ERRORS={3:'Name oder Befehl nicht möglich',4:'Der Vorgang wurde auf dem KFF2 unterbrochen',5:'Den Namen gibt es dort schon',
            6:'Datei oder Ordner nicht gefunden',7:'Zugriff verweigert, schreibgeschützt oder Stammordner voll?',8:'Auf der Karte ist zu wenig Platz',9:'Fehler beim Zugriff auf die Karte',
            10:'Daten unvollständig',11:'Zurückgelesene Daten weichen ab. Die alte Fassung ist unverändert',
            12:'Im Ordner liegt noch KFFWEB.OLD von einem Stromausfall. Das ist die alte Fassung einer Datei, bitte erst umbenennen'}
    GONE={**ERRORS,6:'Das gibt es auf der Karte nicht mehr',11:'Hat sich seit der Anzeige geändert, bitte neu laden'}
    def __init__(self,control=CONTROL,pause=1.0,patience=600,tries=4):
        super().__init__(control);self.pause=pause;self.patience=patience;self.tries=tries
        self.window=0xdf00      # Antworten, siehe connect
        self.manager=False      # ab 2.T6, steht in der Antwort auf HELLO
        self.local=threading.local()
        import helper           # braucht selbst Remote von hier
        self.ram=helper.Helper(control,RAM,patience=30)
        self.lock=threading.RLock()     # ein Vorgang zur Zeit
        self.one=threading.RLock()      # eine Anfrage zur Zeit, Auflisten geht auch während eines Vorgangs
        self.active=False;self.tag=secrets.randbelow(256)
    @property
    def report(self):return getattr(self.local,'report',None)   # nur während eines Vorgangs, dann gilt patience
    @report.setter
    def report(self,f):self.local.report=f
    @property
    def caps(self):return ['write','mkdir']+(['read','delete','rename','move','copy','space','start'] if self.manager else [])
    def message(self,cmd,data):
        with self.one:
            self.tag=(self.tag+1)&255
            head=bytes([cmd,self.tag,len(data)])
            return data+head+struct.pack('<I',zlib.crc32(head+data))+b'\xa5'
    def poke(self,cmd,data):
        with self.one:msg=self.message(cmd,data);self.sendmsg(msg);return msg
    # --- Über das RAM des C128: ein Hilfsprogramm reicht 72 Blöcke auf einmal weiter.
    def batches(self,size,step):
        """Ruft step(pos) auf, solange es geht, und liefert, wie weit das kam. Braucht BASIC mit READY
        und freien Speicher ab $5000. Fehlt das oder klemmt es, geht es auf dem langsamen Weg weiter."""
        pos=0
        try:
            while pos<size:
                with self.ram.running():
                    while pos<size and not self.ram.waiting:pos=step(pos)
                if pos<size:time.sleep(.2)          # jemand möchte das SD2IEC sehen
        except Cancelled:raise
        except CardError as e:print('Schnelle Übertragung nicht möglich:',e,flush=True)
        return pos
    def give(self,messages):
        self.ram.put(RAM,b''.join(m.rjust(221,b'\0') for m in messages))
        import helper
        with self.one:st,got,_=self.ram.do(helper.GIVE,sa=self.window&255,count=len(messages))
        return st,got
    def fastwrite(self,f,size,report):
        faults=0
        def step(pos):
            nonlocal faults
            report('schreiben',pos);f.seek(pos);out=[];p=pos
            while p<size and len(out)<BATCH:
                b=f.read(self.BLOCK);out.append(self.message(WRITE,struct.pack('<I',p)+b));p+=len(b)
            st,got=self.give(out)
            if got==len(out):return p
            faults+=1
            if faults>3 or st not in (BADCRC,OFFSET):raise CardError(f'Status {st} nach {got} Blöcken')
            return self.resume(0)
        return self.batches(size,step)
    def fastread(self,out,size,report):
        if size<RAMSIZE:return 0
        import helper
        faults=0;last=None
        def step(pos):
            nonlocal faults,last
            report('lesen',pos);n=min(BATCH,-(-(size-pos)//self.BLOCK));first=last!=self.tag
            if first:
                st,got=self.give([self.message(READ,struct.pack('<I',pos))])
                if not got:raise CardError(f'Status {st}')
            with self.one:
                last=self.tag
                self.ram.do(helper.TAKE,sa=self.window&255,count=n,want=int(first))
            raw=self.ram.get(RAM,224*n)
            for i in range(0,len(raw),224):
                b=raw[i:i+224];body=b[11:11+b[6]]
                if (b[:4]!=b'KW81' or b[5]!=OK or b[6]<5 or b[7:11]!=struct.pack('<I',zlib.crc32(b[4:7]+body))
                    or int.from_bytes(body[:4],'little')!=pos):
                    faults+=1;last=None
                    if faults>3:raise CardError('Blöcke gestört')
                    break
                out.write(body[4:]);pos+=len(body)-4
            return pos
        return self.batches(size,step)
    def sendmsg(self,msg):self.remote('poke',f'{0xe000-len(msg):04X}',msg.hex(),'15')
    def answer(self,expect):
        b=self.peek(self.window,11+expect)
        if b[:4]!=b'KW81' or b[4]!=self.tag:raise Lost('Keine passende Antwort vom KFF2')
        n=b[6]
        if n>213:raise Lost('Antwort beschädigt')
        if n>expect:b+=self.peek(self.window+11+expect,n-expect)
        body=b[11:11+n]
        if struct.unpack('<I',b[7:11])[0]!=zlib.crc32(b[4:7]+body):raise Lost('Antwort beschädigt')
        return b[5],body
    def call(self,cmd,data=b'',expect=6,patience=None):
        """Wiederholt dieselbe Anfrage, bis die Antwort passt. Das KFF2 führt sie nur einmal aus."""
        if patience is None:patience=self.patience if self.report else min(self.patience,10)
        end=time.monotonic()+patience;msg=None
        with self.one:
            while True:
                try:
                    if msg is None:msg=self.poke(cmd,data)
                    else:self.sendmsg(msg)
                    status,body=self.answer(expect)
                    if status!=BADCRC:return status,body
                    e=Lost('Übertragung gestört')
                except Lost as x:
                    e=x
                    if msg is None:self.tag=(self.tag-1)&255
                if time.monotonic()>=end:raise e
                if self.report:self.report('Verbindung unterbrochen, es geht von selbst weiter')
                time.sleep(self.pause)
    def need(self,cmd,data=b'',errors=None,**k):
        status,body=self.call(cmd,data,**k)
        if status!=OK:raise CardError((errors or self.ERRORS).get(status,f'Fehler {status}'))
        return body
    def connect(self):
        # Erst lesen. An $DF00 kann eine REU liegen, dort wird nichts geschrieben. Auch $DF00 selbst
        # bleibt ungelesen, das löscht den Status der REU. $DF20 zählt nur, wenn an $DF01 nichts ist,
        # denn ohne REU stehen dort Dateiinhalte.
        for left in reversed(range(self.tries)):
            try:
                with self.one:
                    if self.peek(0xdf01,3)==b'W81':self.window=0xdf00;break
                    if self.peek(0xdf20,4)==b'KW81':self.window=0xdf20;break
                error=CardError('Über WLAN geht das erst mit Firmware 2.T5 im Modus F6, mit eingeschalteter REU erst ab 2.T7')
            except Lost as e:error=e
            if not left:raise error
            time.sleep(self.pause)
        body=self.need(HELLO,patience=min(self.patience,10))
        self.manager=len(body)>5 and bool(body[5]&1)
        return body
    def begin(self,manager=True):
        """Vor jedem Vorgang. Räumt den Rest eines abgebrochenen weg."""
        body=self.connect()
        if manager and not self.manager:raise CardError('Das geht erst mit der KFF2-Firmware 2.T6')
        if body[0]:self.need(ABORT)
    def list(self,path):
        raw=encode(path);out=[]
        with self.one:          # NEXT gehört zu diesem LIST
            if self.connect()[0] and not self.manager:      # 2.T5 kann nicht beides zugleich
                if not self.lock.acquire(blocking=False):raise CardError('Es wird gerade geschrieben')
                try:self.need(ABORT)
                finally:self.lock.release()
            self.need(LIST,raw)
            head=10 if self.manager else 6
            while b:=self.need(NEXT,b'\1' if self.manager else b'',expect=213):
                while b:
                    n=b[head-1];out.append(dict(name=b[head:head+n].decode('latin-1'),folder=b[0]==1,size=int.from_bytes(b[1:5],'little'),
                        date=unixdate(b[5:9]) if self.manager else None))
                    b=b[head+n:]
        return [e for e in out if e['name'].upper()!=OWN[0]]
    def checkname(self,path):encode(path)
    def space(self):
        if not self.manager:return None
        free,total=struct.unpack('<II',self.need(SPACE,expect=8,patience=30));return dict(free=free*1024,total=total*1024)
    def mkdir(self,path):
        with self.lock:self.begin(False);self.need(MKDIR,encode(path))
    def source(self,cmd,path,item):
        """Art und Größe gehen mit. Passen sie nicht mehr zur Anzeige, bleibt alles, wie es ist."""
        self.need(cmd,struct.pack('<BI',int(item['folder']),0 if item['folder'] else item['size'])+encode(path),
            {**self.GONE,7:'Der Ordner lässt sich nicht löschen. Entweder liegen versteckte Dateien darin oder ein Programm am C128 hat ihn zuletzt geöffnet' if item['folder'] else 'Die Datei ist geschützt'})
    def delete(self,path,item):
        with self.lock:self.begin();self.source(DELETE,path,item)
    def rename(self,old,new,item):
        raw=encode(new)
        if new.casefold().startswith(old.casefold()+'/'):raise CardError('Ein Ordner passt nicht in sich selbst')
        with self.lock:
            self.begin();self.source(SOURCE,old,item)
            self.need(RENAME,raw,{**self.ERRORS,6:'Den Zielordner gibt es nicht'})
    def native(self,path):
        """Gehört das Programm oder das erste Programm der Diskette in den C128-Modus (Ladeadresse $1C01)?
        Dieselbe Regel wie im KFF2-Menü ab 2.T8."""
        with self.lock:
            self.begin();size=int.from_bytes(self.need(OPEN,encode(path),self.GONE),'little')
            def get(pos,n):
                out=b''
                while len(out)<n and pos+len(out)<size:
                    b=self.need(READ,struct.pack('<I',pos+len(out)),expect=213)
                    if int.from_bytes(b[:4],'little')!=pos+len(out) or len(b)<5:raise CardError('Lesefehler')
                    out+=b[4:]
                return out[:n]
            try:return is_native(path,size,get)
            finally:
                try:self.need(ABORT)
                except CardError:pass
    def launch(self,path):
        """Startet wie das KFF2-Menü, aber immer im C64-Modus. Danach läuft REMOTE128 nicht mehr."""
        if self.native(path):raise CardError('Das ist ein Programm für den C128. Dieser Weg führt in den C64-Modus')
        with self.lock:
            self.begin();self.need(START,encode(path),{**self.ERRORS,3:'Diese Datei kann das KFF2 nicht starten'})
            try:self.poke(GO,b'')
            except Lost:pass
    def read(self,path,item,out,report):
        """Nach der ersten Anfrage legt das KFF2 jeden weiteren Block von selbst bereit."""
        with self.lock:
            self.begin();size=int.from_bytes(self.need(OPEN,encode(path),self.GONE),'little')
            if size!=item['size']:self.need(ABORT);raise CardError(self.GONE[11])
            try:
                pos=0;self.report=lambda text:report(text,pos)
                pos=self.fastread(out,size,report);fresh=False;old=0
                while pos<size:
                    report('lesen',pos);body=None
                    if fresh:
                        try:
                            with self.one:status,body=self.answer(213)
                            if status!=OK or len(body)<5:body=None
                        except Lost:body=None
                        if body and int.from_bytes(body[:4],'little')<pos and old<3:old+=1;continue  # noch der alte
                        if body and int.from_bytes(body[:4],'little')!=pos:body=None
                    if body is None:
                        status,body=self.call(READ,struct.pack('<I',pos),expect=213)
                        if status!=OK or int.from_bytes(body[:4],'little')!=pos or len(body)<5:raise CardError(self.ERRORS.get(status,f'Fehler {status}') if status!=OK else 'Lesefehler')
                    out.write(body[4:]);pos+=len(body)-4;fresh=True;old=0
            finally:
                self.report=None
                try:self.call(ABORT,patience=2*self.pause)
                except CardError:pass
    def upload(self,path,f,size,overwrite,report,date=None):
        def fill():
            pos=count=0;self.report=lambda text:report(text,pos)
            if size>=RAMSIZE:self.fastwrite(f,size,report);pos=self.resume(0)
            while pos<size:
                report('schreiben',pos)
                f.seek(pos);b=f.read(self.BLOCK);data=struct.pack('<I',pos)+b;count+=1
                if count%16 and pos+len(b)<size:
                    # Ohne Rückfrage, das spart die Hälfte der Zeit. Lücken zeigt die nächste Kontrolle.
                    try:self.poke(WRITE,data);pos+=len(b);continue
                    except Lost:pos=self.resume();continue
                status,body=self.call(WRITE,data)
                if status not in (OK,OFFSET) or len(body)!=4:raise CardError(self.ERRORS.get(status,f'Fehler {status}'))
                pos=int.from_bytes(body,'little')
        with self.lock:
            report('prüfen',0);self.begin(False)
            self.put(path,size,crc_file(f),int(overwrite),fill,report,date)
    def copy(self,old,new,item,overwrite,report):
        if old.casefold()==new.casefold():raise CardError('Quelle und Ziel sind dieselbe Datei')
        def fill():
            pos=0;self.report=lambda text:report(text,pos)
            while True:
                pos=int.from_bytes(self.need(COPY),'little');report('kopieren',pos)
                if pos==item['size']:return
        with self.lock:
            self.begin();self.source(SOURCE,old,item)
            self.put(new,item['size'],0,int(overwrite)|2,fill,report,item.get('date'))
    def put(self,path,size,crc,flags,fill,report,date):
        self.need(BEGIN,struct.pack('<BII',flags,size,crc)+encode(path),{**self.ERRORS,6:'Den Zielordner gibt es nicht'})
        try:
            fill()
            while True:
                body=self.need(VERIFY);report('zurücklesen',int.from_bytes(body[:4],'little'))
                if body[4]:break
            if self.manager and (d:=fatdate(date)):self.need(STAMP,d)
            report('abschließen',size);self.need(COMMIT);self.report=None
        except BaseException:
            self.report=None
            try:self.call(ABORT,patience=2*self.pause)
            except CardError:pass
            raise
    def resume(self,wait=None):
        time.sleep(self.pause if wait is None else wait);body=self.need(HELLO)
        if body[0]!=1:raise CardError('Das KFF2 wurde neu gestartet')
        return int.from_bytes(body[1:5],'little')
    def refresh(self):pass
