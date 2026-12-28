"""Fernsteuerung für einen C128 mit REMOTE128. Dienst und Befehlszeile in einem.

    python3 remote.py serve          Dienst starten, wartet auf den C128
    python3 remote.py help           Befehle anzeigen
"""
import argparse, ipaddress, json, os, queue, re, select, socket, sys, threading, time
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'Konfig128'))
import plattform
CONTROL=Path.home()/'.remote128.sock'
CHUNK=224
# Schnelle Übertragung ganzer Seiten, siehe src/turbo.s. Lohnt sich ab etwa 2 KB.
TURBO=HERE/'bin/turbo.bin'
IMAGE=HERE/'bin/resident.bin'   # aktuelle Fassung für update
STAGE=0x2000                    # Zwischenablage dafür, wird danach zurückgeschrieben
FAST=2048
PAGES=64                        # je Aufruf, so lange stehen die Interrupts (knapp 2 Sekunden)
HOOK=0x0d08
FASTMMU={0x3f:0x3e,0x00:0x00}   # nur Bank 0 und 15, die KFF2-Register müssen sichtbar bleiben
RAM={'0':0x3f,'1':0x7f,'15':0x00}
# Nur zum Lesen: internes ROM im U32 ab $8000, ohne I/O, damit kein Register angesprochen wird.
VIEW={**RAM,'u32':0x17}
# Vom residenten Teil, seinen Puffern und dem System belegt.
RESERVED=((0x0000,0x03ff),(0x0c00,0x0dff),(0x1300,0x1bff),(0xff00,0xff04))
NAMED={'return':13,'stop':3,'home':19,'clr':147,'up':145,'down':17,'left':157,'right':29,
       'del':20,'inst':148,'esc':27,'tab':9,'space':32,
       'f1':133,'f3':134,'f5':135,'f7':136,'f2':137,'f4':138,'f6':139,'f8':140}
# Befehlslängen der 6502-Opcodes, eine Zeile je oberem Nibble. 0 = undokumentiert.
LENGTH=[int(c) for c in
    '1200022012100330' '2200022013000330' '3200222012103330' '2200022013000330'
    '1200022012103330' '2200022013000330' '1200022012103330' '2200022013000330'
    '0200222010103330' '2200222013100300' '2220222012103330' '2200222013103330'
    '2200222012103330' '2200022013000330' '2200222012103330' '2200022013000330']
BRANCH={0x10:(0x80,0),0x30:(0x80,1),0x50:(0x40,0),0x70:(0x40,1),
        0x90:(0x01,0),0xb0:(0x01,1),0xd0:(0x02,0),0xf0:(0x02,1)}

class Refused(Exception):pass

class Resident:
    """Adressen im laufenden REMOTE128, aus dem Speicher gelesen. Die Fassung im ROM kann älter sein."""
    def __init__(self,image):
        def find(pattern):
            hits=list(re.finditer(pattern,image,re.S))
            if len(hits)!=1:raise LookupError('Diese Fassung von REMOTE128 kann keine schnelle Übertragung')
            return hits[0]
        if image[6:11]!=b'R128\1':raise LookupError('REMOTE128 nicht gefunden')
        m=find(rb'\x0a\xaa\xbd(..)\x48\xbd..\x48\x60')
        self.entry=int.from_bytes(m[1],'little')+1+16     # Befehl 9
        a=self.entry+2
        if image[a-0x1300:a-0x1300+13]!=b'\xa9\x7f\x8d\x00\x0d\xa0\x00\xad\x00\x0d\x8d\x07\x0c':
            raise LookupError('REMOTE128 unbekannt aufgebaut')
        self.answer=a+7
        self.drop=0x1300+find(rb'\x20..\xa9\x00(?:\x8d..){4}\xa9\xb4\x8d').start()
        self.original=word(0x1300+find(rb'\xad..\xd0.\xee..\xa0\x00\x4c').start()-1)
        self.at=self.entry-28;self.probe=image[self.at-0x1300:self.entry-0x1300]
        # Für update: Einsprung und Ende von tick, Zustand ab phase, gerettete Vektoren
        m=find(rb'\x6c(..)\xad\x08\xde\xc9\x54\xd0.')
        self.service=0x1300+m.start()+3;self.old=int.from_bytes(m[1],'little')
        m=find(rb'\xad(..)\xf0.\xee(..)\xf0.\xc9\x01')
        self.phase=int.from_bytes(m[1],'little')
        self.tick=image[0x100:self.service-0x1300]
    def link(self,code):
        return code.replace(b'\x4c\xf0\xff',b'\x4c'+word(self.answer)).replace(b'\x4c\xf1\xff',b'\x4c'+word(self.drop))

def word(v):return v.to_bytes(2,'little')

def petscii(text):
    """Kleinbuchstaben werden zu normalen C128-Tasten, Großbuchstaben zu SHIFT. {return} usw. für Sondertasten."""
    out=bytearray()
    for part in re.findall(r'\{[a-z0-9]+\}|.|\n',text):
        if len(part)>1:
            if part[1:-1] not in NAMED:raise ValueError(f'Unbekannte Taste {part}')
            out.append(NAMED[part[1:-1]]);continue
        c=ord(part)
        if part=='\n':out.append(13)
        elif 97<=c<=122:out.append(c-32)
        elif 65<=c<=90:out.append(c+128)
        elif 32<=c<=93:out.append(c)
        else:raise ValueError(f'Zeichen {part!r} gibt es auf dem C128 nicht')
    return bytes(out)

def unpack(b,size):
    out=bytearray();i=0
    while i<len(b):
        n=b[i];i+=1
        if n&128:out+=bytes([b[i]])*(n&127);i+=1
        else:
            if not n or i+n>len(b):raise ValueError('Bildzeile beschädigt')
            out+=b[i:i+n];i+=n
    if len(out)!=size:raise ValueError('Bildzeile beschädigt')
    return bytes(out)

def visible(codes):
    s=''
    for c in codes:
        c&=127
        s+=chr(c+64) if c<32 else chr(c) if c<64 else chr(c) if 65<=c<=90 else '·'
    return s

class C128:
    """Hält die Verbindung. Nach einem Abbruch ersetzt die nächste Verbindung die alte."""
    def __init__(self,token):
        self.token=token
        self.sock=None
        self.replies=queue.Queue()
        self.lock=threading.RLock()     # ein Befehl zur Zeit
        self.change=threading.Condition()
        self.rows={w:[bytes([32]*w+[0]*w)]*25 for w in (40,80)}
        self.width=80
        self.serial=0
        self.stamp=None
        self.breaks={}
        self.turbo=TURBO.read_bytes() if TURBO.exists() else b''
        self.resident=None;self.checked=None    # Adressen und die Verbindung, für die sie geprüft sind
        self.hooked=None                        # None: unbekannt, etwa nach einem Neustart des Dienstes
        self.raw=0
        self.baud=2;self.sped=None              # höchste noch versuchte Baudrate, Verbindung mit Versuch
        self.rate=self.faults=0                 # erreichte Baudrate, Abbrüche damit
    # --- Verbindung
    def attach(self,s):
        with self.change:
            old,self.sock=self.sock,None
        if old:
            try:old.shutdown(socket.SHUT_RDWR)
            except OSError:pass
        s.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        if sys.platform=='darwin':
            # TCP_SENDMOREACKS: verzögerte Bestätigungen halten sonst den ESP beim Senden auf.
            try:s.setsockopt(socket.IPPROTO_TCP,0x103,1)
            except OSError:pass
        s.settimeout(15)
        s.sendall(self.token)
        op,data=self.receive(s)
        if op!=1 or not data or data[0]!=1:raise ConnectionError('REMOTE128 Version 1 erwartet')
        s.settimeout(None)
        with self.change:
            self.replies=queue.Queue()
            self.raw=0
            self.sock=s
            self.change.notify_all()
        threading.Thread(target=self.reader,args=(s,self.replies),daemon=True).start()
    @staticmethod
    def exact(s,n):
        b=bytearray()
        while len(b)<n:
            piece=s.recv(n-len(b))
            if not piece:raise EOFError('Verbindung beendet')
            b+=piece
        return bytes(b)
    @classmethod
    def receive(cls,s):
        op,n=cls.exact(s,2)
        return op,cls.exact(s,n)
    def reader(self,s,replies):
        try:
            while True:
                op,data=self.receive(s)
                if op==16:self.row(data)
                elif op==9 and not data and self.raw:
                    n,self.raw=self.raw,0
                    replies.put(('raw',self.exact(s,n)))
                else:replies.put((op,data))
        except (OSError,EOFError,ValueError,IndexError) as e:
            print('Verbindung beendet:',e or type(e).__name__,flush=True)
        with self.change:
            if self.sock is s:self.sock=None
            self.change.notify_all()
        replies.put(None)
        s.close()
    def row(self,data):
        y,width=data[0],data[1]
        if y>24 or width not in (40,80):raise ValueError('Bildzeile beschädigt')
        line=unpack(data[2:],2*width)
        with self.change:
            self.rows[width][y]=line;self.width=width
            self.serial+=1;self.stamp=time.time()
            self.change.notify_all()
    def ask(self,op,data=b'',timeout=12):
        with self.lock:
            with self.change:s,replies=self.sock,self.replies
            if not s:raise ConnectionError('C128 nicht verbunden')
            s.sendall(bytes([op,len(data)])+data)
            return self.reply(s,replies,op,timeout)
    @staticmethod
    def reply(s,replies,op,timeout=12):
        try:answer=replies.get(timeout=timeout)
        except queue.Empty:
            # Eine verspätete Antwort würde zum nächsten Befehl passen, also trennen.
            s.shutdown(socket.SHUT_RDWR)
            raise TimeoutError('C128 antwortet nicht. IRQs gesperrt oder abgestürzt?')
        if not answer:raise ConnectionError('Verbindung beendet')
        if answer[0]==127:raise Refused('C128 hat den Befehl abgelehnt')
        if answer[0]!=op:raise ConnectionError('Falsche Antwort')
        return answer[1]
    # --- Schnelle Übertragung
    def locate(self):
        """Adressen suchen. Kostet einmal eine Sekunde, nach einer neuen Verbindung nur eine Abfrage."""
        if self.resident and self.checked is not self.sock:
            r=self.resident
            if self.slowpeek(r.at,len(r.probe),0)!=r.probe:self.resident=None
        if not self.resident:self.resident=Resident(self.slowpeek(0x1300,0x7f0,0))
        self.checked=self.sock
        return self.resident
    def unhook(self):
        r=self.locate();self.slowpoke(r.entry,r.original,0);self.hooked=False
    def unhook_safe(self):
        """Vor Befehl 9: Ein abgebrochener Aufruf kann ihn umgelenkt zurückgelassen haben."""
        try:self.unhook()
        except LookupError:self.hooked=False
    @staticmethod
    def fast(addr,n,write):
        """Aufteilen in (Adresse, Länge, schnell?). Ausgespart bleiben I/O und die eigenen Puffer."""
        out=[];end=addr+n
        blocked=[(0x0c00,0x0dff),(0xd000,0xdfff),(0xff00,0xff04)]
        if write:blocked+=[(0,0x3ff),(0x1300,0x1bff)]
        while addr<end:
            inside=[b for a,b in blocked if a<=addr<=b]
            stop=min(end,inside[0]+1 if inside else min([a for a,b in blocked if a>addr],default=end))
            k=(stop-addr)//256*256
            if inside or k<FAST:out.append((addr,stop-addr,False))
            else:
                out.append((addr,k,True))
                if stop>addr+k:out.append((addr+k,stop-addr-k,False))
            addr=stop
        return out
    def pages(self,addr,mmu,n,code,data=None):
        """Bis PAGES Seiten in einem Zug lesen oder (data) schreiben. Danach laufen die Interrupts weiter."""
        with self.change:s,replies=self.sock,self.replies
        if not s or s is not self.checked:raise ConnectionError('Verbindung beendet')
        self.raw=0 if data else 256*n
        args=word(addr)+bytes([FASTMMU[mmu],n&255,0,0])+code
        s.sendall(bytes([9,len(args)])+args)
        if not data:
            out=self.reply(s,replies,'raw')
            self.reply(s,replies,9)
            return out
        if self.reply(s,replies,9):raise ConnectionError('Falsche Antwort')
        s.sendall(data)
        c=0
        for b in data:c=((c<<1)+(c>>7)+b)&255
        if self.reply(s,replies,9)!=bytes([c]):raise ValueError(f'Rücklesen ab ${addr:04X} weicht ab')
    def routine(self,which):
        size=len(self.turbo)//3;code=self.resident.link(self.turbo[which*size:which*size+size])
        return code[2:2+code[0]+256*code[1]]
    def speedup(self):
        """Einmal je Verbindung: J3 auf 460800 oder 230400 Baud, wenn KFF2 (ab 2.T6) und ESP (ab 1.6) das können."""
        while self.baud and self.sped is not self.sock:
            r=self.locate();sock=self.sock;self.sped=sock;self.rate=0
            try:
                self.hooked=True;self.slowpoke(r.entry,word(HOOK-1),0)
                code=self.routine(2)
                self.slowpoke(0x0cae,code[:82],0)
                self.ask(9,bytes([0,0,0x3e,self.baud,0,0])+code[82:])
                with self.change:s,replies=self.sock,self.replies
                done=self.reply(s,replies,9)==b'\1'
                self.unhook()
                if done:self.rate=self.baud;print(f'J3 mit {115200<<self.baud} Baud',flush=True)
                return
            except (ConnectionError,TimeoutError,OSError):
                # Leitung zu schlecht oder KFF2 und ESP uneins: beide fallen zurück, dann langsamer.
                self.baud-=1;self.hooked=None
                print('Umschalten der Baudrate gescheitert',flush=True)
                with self.change:
                    if not self.change.wait_for(lambda:self.sock and self.sock is not sock,25):raise
    def turbocopy(self,addr,n,mmu,data=None):
        out=b''
        r=self.locate()
        if self.hooked is not True:
            self.hooked=True;self.slowpoke(r.entry,word(HOOK-1),0)
        code=self.routine(0 if data else 1)
        try:
            self.slowpoke(0x0cae,code[:82],0)     # Ende des Sendepuffers, Bildzeilen reichen nicht so weit
            for i in range(0,n,256*PAGES):
                k=min(PAGES,(n-i)//256)
                out+=self.pages(addr+i,mmu,k,code[82:],data and data[i:i+256*k]) or b''
        except (ConnectionError,TimeoutError):
            # Zweimal mit derselben hohen Rate gescheitert: nächstes Mal langsamer.
            if self.rate and self.rate==self.baud:
                self.faults+=1
                if self.faults>1:self.baud-=1;self.faults=0
            raise
        finally:
            # Bei abgerissener Verbindung holt pause() das nach.
            if self.sock is self.checked:self.unhook()
        return out
    def usable(self,n,mmu):
        if not self.turbo or n<FAST or mmu not in FASTMMU:return False
        try:self.locate();self.speedup();return True
        except LookupError:self.turbo=b'';return False
    # --- Grundfunktionen
    def info(self):
        b=self.ask(1)
        return dict(version=b[0],stopped=('','brk','pause')[b[1]],columns=80 if b[2]&128 else 40,
                    row=b[3],column=b[4],keys=b[5])
    def peek(self,addr,n,mmu=0):
        if not (0<=addr and 1<=n and addr+n<=0x10000):raise ValueError('Adressbereich ungültig')
        with self.lock:
            if not self.usable(n,mmu):return self.slowpeek(addr,n,mmu)
            return b''.join(self.turbocopy(a,k,mmu) if fast else self.slowpeek(a,k,mmu) for a,k,fast in self.fast(addr,n,False))
    def slowpeek(self,addr,n,mmu):
        out=b''
        while len(out)<n:
            k=min(CHUNK,n-len(out))
            piece=self.ask(2,word(addr+len(out))+bytes([mmu,k]))
            if len(piece)!=k:raise ConnectionError('Falsche Länge')
            out+=piece
        return out
    def poke(self,addr,data,mmu=0,check=True):
        if not data or addr<0 or addr+len(data)>0x10000:raise ValueError('Adressbereich ungültig')
        with self.lock:
            if not self.usable(len(data),mmu):return self.slowpoke(addr,data,mmu,check)
            for a,k,fast in self.fast(addr,len(data),True):
                part=data[a-addr:a-addr+k]
                if fast:self.turbocopy(a,k,mmu,part)
                else:self.slowpoke(a,part,mmu,check)
    def slowpoke(self,addr,data,mmu,check=True):
        for i in range(0,len(data),CHUNK):
            part=data[i:i+CHUNK]
            back=self.ask(3,word(addr+i)+bytes([mmu])+part)
            if check and back[0]!=sum(part)&255:
                raise ValueError(f'Rücklesen ab ${addr+i:04X} weicht ab')
    def type(self,text,timeout=60):
        data=petscii(text);end=time.monotonic()+timeout
        while data:
            n=self.ask(4,data[:10])[0]
            data=data[n:]
            if n:end=time.monotonic()+timeout
            elif time.monotonic()>end:raise TimeoutError('Tastaturpuffer wird nicht geleert')
            else:time.sleep(.05)
    def screen(self):
        with self.change:return [visible(r[:self.width]).rstrip() for r in self.rows[self.width]]
    def wait(self,text,timeout=20):
        """Wartet, bis der Text auf dem Bildschirm steht. Groß/klein wird nicht unterschieden."""
        end=time.monotonic()+timeout
        with self.change:
            while True:
                for y,line in enumerate(self.screen()):
                    if text.lower() in line.lower():return y
                left=end-time.monotonic()
                if left<=0:raise TimeoutError(f'{text!r} erscheint nicht auf dem Bildschirm')
                self.change.wait(left)
    def update(self,image=None):
        """Laufendes REMOTE128 gegen die gebaute Fassung tauschen, ohne Neustart und ohne die Verbindung zu lösen.
        Der C128 tauscht erst, wenn alles geprüft im Speicher liegt, und ohne Interrupts dazwischen."""
        with self.lock:
            new=(image or IMAGE.read_bytes())
            if new[:2]!=b'\0\x13' or len(new)>0x802:raise ValueError('Keine Fassung von REMOTE128')
            new=new[2:].ljust(0x900,b'\0')
            if self.info()['stopped'] or self.breaks:raise ValueError('Erst das angehaltene Programm fortsetzen und Haltepunkte entfernen')
            self.resident=None;a=self.locate();b=Resident(new)
            live=self.slowpeek(0x1300,0x7f0,0)
            new=new[:11]+live[11:25]+new[25:]       # Adresse, Port und Code kommen aus C128.TXT
            if live[17:a.phase-0x1300]==new[17:b.phase-0x1300]:return False
            if live[6:25]!=new[6:25]:raise ValueError('Andere Version')
            # Der Rücksprung aus dem Interrupt landet in der neuen Fassung und muss dort passen.
            mine=lambda i:re.search(rb'\x14\x03\x16\x03\x28\x03\x00\x0a(.{8})',i,re.S)[1]
            if a.service!=b.service or mine(live)!=mine(new):raise ValueError('Der Aufbau passt nicht zur laufenden Fassung')
            def copy(src,dst,n):return bytes([0xa2,n-1,0xbd])+word(src)+b'\x9d'+word(dst)+b'\xca\x10\xf7'
            code=copy(a.phase,STAGE+b.phase-0x1300,17)+copy(a.old,STAGE+b.old-0x1300,10)
            loop=0x0d08+len(code)+4
            code+=b'\xa0\x09\xa2\x00\xbd'+word(STAGE)+b'\x9d\x00\x13\xe8\xd0\xf7\xee'+word(loop+2)+b'\xee'+word(loop+5)
            code+=b'\x88\xd0\xee\xa0\x00\x4c'+word(b.answer)
            keep=self.slowpeek(STAGE,0x900,0)
            try:
                self.slowpoke(STAGE,new,0)
                if self.slowpeek(STAGE,0x900,0)!=new:raise ValueError('Zwischenablage weicht ab')
                self.slowpoke(a.entry,word(HOOK-1),0);self.hooked=True
                self.ask(9,bytes(6)+code)
                self.resident=None;self.hooked=False
            finally:
                if self.hooked:self.hooked=None
                self.slowpoke(STAGE,keep,0)
            if self.slowpeek(0x1300,b.phase-0x1300,0)!=new[:b.phase-0x1300]:raise ValueError('Neue Fassung weicht ab')
            self.ask(7,b'\1')
            return True
    def tempo(self,rounds=20):
        """Millisekunden für Befehl und Antwort, Taste bis Bild und ein ganzes Bild. Tippt und löscht Zeichen."""
        def times(f,n):
            out=[]
            for _ in range(n):
                t=time.monotonic();f();out.append((time.monotonic()-t)*1000)
            return sum(out)/n,max(out)
        def image():
            with self.change:n=self.serial
            self.ask(7,b'\1')
            with self.change:
                if not self.change.wait_for(lambda:self.serial>=n+25,20):raise TimeoutError('Bild unvollständig')
        def key(c):
            i=self.info();y=i['row'];old=self.rows[i['columns']][y]
            t=time.monotonic();self.ask(4,petscii(c))
            with self.change:
                if not self.change.wait_for(lambda:self.rows[i['columns']][y]!=old,5):raise TimeoutError('Taste erscheint nicht')
            keys.append((time.monotonic()-t)*1000);time.sleep(.15+.013*(len(keys)%7))
        image();keys=[]
        for c in ('abcde'+'{del}'*5,)*(rounds//10):
            for k in re.findall(r'\{[a-z]+\}|.',c):key(k)
        return dict(befehl=times(self.info,rounds),taste=(sum(keys)/len(keys),max(keys)),bild=times(image,3))
    def load(self,image):
        """PRG an seine Ladeadresse in Bank 0 schreiben. BASIC-Programme danach mit RUN starten."""
        if len(image)<3:raise ValueError('Leeres PRG')
        addr=int.from_bytes(image[:2],'little');data=image[2:];end=addr+len(data)
        for a,b in RESERVED:
            if addr<=b and end>a:raise ValueError(f'PRG ${addr:04X}-${end-1:04X} überdeckt ${a:04X}-${b:04X}')
        self.poke(addr,data,RAM['0'])
        if addr==0x1c01:self.poke(0x1210,word(end))
        return addr,end
    # --- Anhalten, Register, Haltepunkte
    def regs(self):
        b=self.ask(6)
        r=dict(zip(('mmu','y','x','a','p'),b[2:7]))
        r.update(stopped=('','brk','pause')[b[0]],frame=b[1],sp=(b[1]+7)&255,pc=b[7]+256*b[8])
        if r['stopped']=='brk':r['pc']=(r['pc']-2)&65535     # BRK legt PC+2 ab
        return r
    def setpc(self,r,pc):
        self.poke(0x101+r['frame']+5,word(pc))
    def ram(self,r):return RAM['1'] if r['mmu']&0x40 else RAM['0']
    def pause(self,timeout=5):
        with self.lock:
            if self.hooked is not False:self.unhook_safe()
            self.ask(9)
        return self.stopped(timeout)
    def stopped(self,timeout=10):
        end=time.monotonic()+timeout
        while True:
            r=self.regs()
            if r['stopped']:return r
            if time.monotonic()>end:raise TimeoutError('Programm hält nicht an')
            time.sleep(.05)
    def plant(self,addr,mmu,ram):
        """BRK setzen, sofern dort wirklich RAM sichtbar ist. Gibt das alte Byte zurück."""
        for a,b in RESERVED[2:]:
            if a<=addr<=b:raise ValueError('Dort liegt REMOTE128')
        old=self.peek(addr,1,ram)
        self.poke(addr,b'\0',ram)
        if self.peek(addr,1,mmu)!=b'\0':
            self.poke(addr,old,ram)
            raise ValueError(f'${addr:04X} ist ROM oder I/O')
        return old
    def setbreak(self,addr):
        if addr in self.breaks:return
        self.breaks[addr]=self.plant(addr,RAM['0'],RAM['0'])
    def clearbreak(self,addr):
        self.poke(addr,self.breaks[addr],RAM['0']);del self.breaks[addr]
    def successors(self,r):
        """Mögliche nächste Adressen. JSR ins ROM wird als ein Schritt behandelt."""
        pc=r['pc'];code=bytearray(self.peek(pc,min(3,0x10000-pc),r['mmu']))
        if pc in self.breaks:code[0]=self.breaks[pc][0]
        op=code[0];n=LENGTH[op]
        arg=int.from_bytes(code[1:3],'little')
        stack=lambda k,m:self.peek(0x100+((r['sp']+k)&255),m)
        if op==0 or not n:raise ValueError(f'Opcode ${op:02X} bei ${pc:04X} nicht unterstützt')
        if op==0x4c:return [arg]
        if op==0x6c:
            return [self.peek(arg,1,r['mmu'])[0]+256*self.peek(arg&0xff00|(arg+1)&255,1,r['mmu'])[0]]
        if op==0x20:return [arg,pc+3]
        if op==0x60:return [(int.from_bytes(stack(1,2),'little')+1)&65535]
        if op==0x40:return [int.from_bytes(stack(2,2),'little')]
        if op in BRANCH:
            mask,want=BRANCH[op]
            if bool(r['p']&mask)==bool(want):return [(pc+2+(code[1]^128)-128)&65535]
        return [(pc+n)&65535]
    def step(self):
        with self.lock:
            r=self.regs()
            if not r['stopped']:raise ValueError('Erst pause oder ein Haltepunkt')
            ram=self.ram(r);old=None;target=None
            for target in self.successors(r):
                if target in self.breaks:break
                try:old=self.plant(target,r['mmu'],ram);break
                except ValueError:pass
            else:raise ValueError('Der nächste Befehl liegt im ROM')
            here=self.breaks.get(r['pc'])
            if here and target!=r['pc']:self.poke(r['pc'],here,ram)
            if r['stopped']=='brk':self.setpc(r,r['pc'])
            try:
                self.ask(8)
                return self.stopped()
            finally:
                if old is not None:self.poke(target,old,ram)
                if here and target!=r['pc']:self.poke(r['pc'],b'\0',ram)
    def go(self):
        with self.lock:
            r=self.regs()
            if not r['stopped']:raise ValueError('Das Programm läuft bereits')
            if r['pc'] in self.breaks:
                self.step();r=self.regs()
                if r['pc'] in self.breaks:return      # direkt der nächste Haltepunkt
            if r['stopped']=='brk':
                # Erst prüfen: setpc verschiebt den PC, bei einem Fehler zeigte regs danach zwei Bytes zu früh.
                if self.peek(r['pc'],1,r['mmu'])==b'\0':raise ValueError('Hier steht BRK. Mit basic („Zurück zu BASIC“) beenden')
                self.setpc(r,r['pc'])
            self.ask(8)
    def basic(self):
        """Laufendes, hängendes oder abgestürztes Programm verlassen und BASIC warm starten."""
        r=self.regs()
        if not r['stopped']:r=self.pause()
        self.poke(0x101+r['frame'],b'\0')
        p=r['p']&~0x0c
        self.poke(0x105+r['frame'],bytes([p]))
        self.poke(0x3d5,b'\x0f')        # BANK 15, ein abgebrochenes SYS kann BANK 0 hinterlassen
        self.setpc(r,0x4003)
        self.ask(8)

# ------------------------------------------------------------------- Befehle
def hexa(s):return int(s.lstrip('$'),16)
def show(r):
    flags=''.join(c if r['p']&(128>>i) else '.' for i,c in enumerate('NV-BDIZC'))
    return (f"PC={r['pc']:04X} A={r['a']:02X} X={r['x']:02X} Y={r['y']:02X} SP={r['sp']:02X} "
            f"MMU={r['mmu']:02X} {flags} {r['stopped'] or 'läuft'}")
def dump(addr,b):
    return '\n'.join(f'{addr+i:04X}  {b[i:i+16].hex(" ")}' for i in range(0,len(b),16))
def mirror(c):return '\n'.join(c.screen()).rstrip()

COMMANDS={}
def command(usage):
    def add(f):COMMANDS[usage.split()[0]]=(usage,f);return f
    return add
@command('status  Verbindung, Bildschirmmodus, Cursor')
def _(c):
    i=c.info();return ' '.join(f'{k}={v}' for k,v in i.items())
@command('screen  Letzter Textbildschirm')
def _(c):return mirror(c)
@command('live  Bildschirm mit Attributen als JSON, ohne den C128 anzusprechen')
def _(c):
    with c.change:up,width,rows=c.sock is not None,c.width,list(c.rows[c.width])
    return json.dumps(dict(connected=up,columns=width,rows=[r.hex() for r in rows]))
@command('update  Laufendes REMOTE128 gegen die gebaute Fassung tauschen, bei READY aufrufen')
def _(c):return 'neue Fassung läuft' if c.update() else 'ist schon aktuell'
@command('tempo  Reaktionszeit messen, tippt und löscht dabei Zeichen am Cursor')
def _(c):return '\n'.join(f'{k}: im Mittel {a:.0f} ms, höchstens {b:.0f} ms' for k,(a,b) in c.tempo().items())
@command('refresh  Alle Zeilen neu anfordern')
def _(c):c.ask(7,b'\1')
@command('quiet  Bildschirmabfrage ausschalten, etwa bei eigenem VDC-Code. refresh schaltet sie ein')
def _(c):c.ask(7,b'\0')
@command('type TEXT  Text tippen. {return} {stop} {up} {f1} ... für Sondertasten')
def _(c,text):c.type(text)
@command('stop  RUN/STOP für ein laufendes BASIC-Programm')
def _(c):c.ask(5)
@command('wait TEXT [SEKUNDEN]  Warten, bis der Text auf dem Bildschirm steht')
def _(c,text,timeout='20'):c.wait(text,float(timeout));return mirror(c)
@command('load DATEI  PRG in Bank 0 laden und zurücklesen')
def _(c,name):
    a,b=c.load(Path(name).read_bytes());return f'${a:04X}-${b-1:04X} geladen'
@command('run DATEI  PRG laden und starten, BASIC mit RUN, sonst mit SYS')
def _(c,name):
    a,b=c.load(Path(name).read_bytes())
    # Ab $4000 liegt in Bank 15 das ROM, dort läuft das Programm in Bank 0 ohne Kernal und I/O.
    c.type('run\n' if a==0x1c01 else sysline(a));return f'${a:04X}-${b-1:04X} gestartet'
@command('peek ADRESSE [ANZAHL] [BANK 0|1|15|u32]  Speicher lesen')
def _(c,addr,n='16',bank='15'):return dump(hexa(addr),c.peek(hexa(addr),int(n),VIEW[bank]))
@command('poke ADRESSE BYTES [BANK]  Speicher schreiben, BYTES hexadezimal')
def _(c,addr,data,bank='15'):c.poke(hexa(addr),bytes.fromhex(data),RAM[bank],check=False)
@command('save DATEI ADRESSE ANZAHL [BANK]  Speicher als PRG sichern')
def _(c,name,addr,n,bank='0'):
    b=c.peek(hexa(addr),int(n),VIEW[bank]);Path(name).write_bytes(word(hexa(addr))+b);return f'{len(b)} Bytes gesichert'
@command('restore DATEI [BANK]  Gesicherten Speicher zurückschreiben')
def _(c,name,bank='0'):
    b=Path(name).read_bytes();c.poke(int.from_bytes(b[:2],'little'),b[2:],RAM[bank])
@command('regs  CPU-Register des laufenden oder angehaltenen Programms')
def _(c):return show(c.regs())
@command('pause  Laufendes Programm anhalten')
def _(c):return show(c.pause())
@command('break [ADRESSE]  Haltepunkt im RAM setzen oder alle anzeigen')
def _(c,addr=None):
    if addr:c.setbreak(hexa(addr))
    return ' '.join(f'{a:04X}' for a in sorted(c.breaks)) or 'keine'
@command('clear ADRESSE  Haltepunkt entfernen')
def _(c,addr):
    if hexa(addr) not in c.breaks:raise ValueError('Dort ist kein Haltepunkt')
    c.clearbreak(hexa(addr))
@command('until [SEKUNDEN]  Warten, bis das Programm anhält')
def _(c,timeout='20'):return show(c.stopped(float(timeout)))
@command('step  Ein Maschinenbefehl. JSR ins ROM zählt als einer')
def _(c):return show(c.step())
@command('go  Angehaltenes Programm fortsetzen')
def _(c):c.go()
@command('basic  Programm abbrechen und zu BASIC zurückkehren')
def _(c):c.basic()

@command('kff PFAD  Programm oder Diskette von der KFF2-Karte starten, C128 und C64 werden erkannt')
def _(c,path):raise ValueError('kff geht nur über die Befehlszeile')
def kff(path):
    """Läuft beim Aufrufer mit dem Code der Weboberfläche und spricht den Dienst über CONTROL an."""
    sys.path.insert(0,str(HERE.parent/'SDWeb'))
    try:import sdweb
    except ImportError:sys.exit('Dafür fehlt der Ordner SDWeb neben Remote128')
    if not path.startswith('/'):path='/'+path
    card=sdweb.Wlan(CONTROL);f=sdweb.Files(dict(wlan=card),None);f.console=sdweb.Console(CONTROL)
    try:return 'startet im C128-Modus' if f.launch(card,path) else 'startet im C64-Modus, die Fernsteuerung ist bis zum Aus- und Einschalten weg'
    except sdweb.CardError as e:sys.exit(str(e))
def sysline(a):return f'sys{a}\n' if a<0x4000 else f'bank0:sys{a}:bank15\n'

def perform(c,items):
    op,*args=items
    if op not in COMMANDS:raise ValueError('Unbekannter Befehl. Hilfe mit: remote.py help')
    try:return COMMANDS[op][1](c,*args) or 'ok'
    except (TypeError,KeyError) as e:raise ValueError('Aufruf: '+COMMANDS[op][0]) from e

ERRORS=(Refused,ValueError,OSError,EOFError)
def control(c,path):
    """Befehle nur über einen Kanal, den ausschließlich der eigene Benutzer öffnen kann, siehe plattform.py."""
    try:s=plattform.Listener(path)
    except FileExistsError as e:raise SystemExit(str(e))
    def one(k):
        with k:
            if not s.known(k):return
            try:
                items=json.loads(k.makefile('rb').readline())
                try:out=dict(ok=True,text=perform(c,items))
                except ERRORS as e:out=dict(ok=False,text=str(e) or type(e).__name__)
                k.sendall(json.dumps(out).encode()+b'\n')
            except (OSError,ValueError):pass
    def loop():
        while True:
            try:k=s.accept()
            except OSError:return
            threading.Thread(target=one,args=(k,),daemon=True).start()
    threading.Thread(target=loop,daemon=True).start()

def accept(c,listener,esp):
    while True:
        try:s,peer=listener.accept()
        except OSError:return
        if peer[0]!=esp:s.close();continue
        try:c.attach(s);print(time.strftime('%H:%M:%S'),'C128 verbunden',flush=True)
        except (OSError,EOFError,ValueError) as e:
            print('Verbindung abgelehnt:',e or type(e).__name__,flush=True);s.close()

def serve(args):
    for ip in (args.mac,args.esp):
        if not any(ipaddress.IPv4Address(ip) in ipaddress.ip_network(n) for n in ('192.168.0.0/16','172.16.0.0/12','10.0.0.0/8')):
            sys.exit('Nur private LAN-Adressen')
    c=C128(args.code.encode())
    control(c,CONTROL)
    with socket.socket() as listener:
        plattform.share(listener)
        listener.bind((args.mac,args.port));listener.listen(2)
        print(f'REMOTE128 wartet auf {args.mac}:{args.port}',flush=True)
        try:accept(c,listener,args.esp)
        except KeyboardInterrupt:pass
        finally:CONTROL.unlink(missing_ok=True)

def main():
    if len(sys.argv)<2 or sys.argv[1] in ('help','-h','--help'):
        print(__doc__);print('\n'.join('    '+u for u,_ in COMMANDS.values()));return
    if sys.argv[1]=='serve':
        p=argparse.ArgumentParser(prog='remote.py serve')
        p.add_argument('--mac',help='eigene Adresse, sonst selbst ermittelt')
        p.add_argument('--esp',help='Adresse des ESP32, sonst aus C128.TXT')
        args=p.parse_args(sys.argv[2:]);import konfig
        try:konfig.service(args,HERE/'.env.token')
        except konfig.Problem as e:sys.exit(str(e))
        return serve(args)
    items=sys.argv[1:]
    if items[0]=='kff' and len(items)==2:print(kff(items[1]));return
    # Dateinamen gelten relativ zum Aufrufer, nicht zum Dienst.
    if items[0] in ('load','run','save','restore') and len(items)>1:items[1]=str(Path(items[1]).resolve())
    try:s=plattform.connect(CONTROL)
    except OSError:sys.exit('Der Dienst läuft nicht. Starten mit: python3 remote.py serve')
    with s:
        s.sendall(json.dumps(items).encode()+b'\n')
        line=s.makefile('rb').readline()
    if not line:sys.exit('Dienst beendet')
    out=json.loads(line)
    print(out['text'],file=sys.stdout if out['ok'] else sys.stderr)
    sys.exit(0 if out['ok'] else 1)
if __name__=='__main__':main()
