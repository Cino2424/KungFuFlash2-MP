"""Fernsteuerung und Debugger für die Webseite. Alles läuft über die Befehle von remote.py.

Bildschirm und Verbindung liest `live` aus dem Speicher des Empfängers, das stört weder den C128 noch
eine Übertragung. Alles andere spricht den C128 an und wartet, solange dort das Hilfsprogramm läuft."""
import contextlib, json, re, threading, time, zlib
from pathlib import Path
from cards import CONTROL, CardError, Lost, Remote, encode
from helper import BUSY, Helper, idle

# ------------------------------------------------------------------ Zeichen
# Bildschirmcodes 64 bis 127, soweit Unicode-Schriften sie kennen. Der Rest ist angenähert.
UPPER='─♠│───││─╮╰╯└╲╱┌┐●─♥│╭╳○♣│♦┼▒│π◥\xa0▌▄▔▁▎▒▕▒◤▕├▗└┐▂┌┴┬┤▎▍▐▔▔▃┘▖▝┘▘▚'
LOWER='─'+''.join(map(chr,range(65,91)))+'┼▒│▒▒\xa0▌▄▔▁▎▒▕▒▒▕├▗└┐▂┌┴┬┤▎▍▐▔▔▃✓▖▝┘▘▚'
def letters(lower):
    first='@'+''.join(chr((97 if lower else 65)+i) for i in range(26))+'[£]↑←'
    return first+''.join(map(chr,range(32,64)))+(LOWER if lower else UPPER)
SETS=letters(False),letters(True)
assert all(len(s)==128 for s in SETS)
def cells(row):
    """Bildzeile des Empfängers: Text und je Zelle eine Hexziffer Farbe und eine für 1 invers, 2 unterstrichen, 4 blinkend."""
    w=len(row)//2;text='';style=''
    for c,a in zip(row[:w],row[w:]):
        if w==80:text+=SETS[a>>7][c&127];style+=f'{a&15:x}{(a>>6&1)^(c>>7)|(a>>4&2)|(a>>2&4):x}'
        else:text+=SETS[0][c&127];style+=f'{a&15:x}{c>>7:x}'
    return text,style

# ------------------------------------------------------------------ 6502
NAMES=('BRK ORA - - - ORA ASL - PHP ORA ASL - - ORA ASL - BPL ORA - - - ORA ASL - CLC ORA - - - ORA ASL - '
 'JSR AND - - BIT AND ROL - PLP AND ROL - BIT AND ROL - BMI AND - - - AND ROL - SEC AND - - - AND ROL - '
 'RTI EOR - - - EOR LSR - PHA EOR LSR - JMP EOR LSR - BVC EOR - - - EOR LSR - CLI EOR - - - EOR LSR - '
 'RTS ADC - - - ADC ROR - PLA ADC ROR - JMP ADC ROR - BVS ADC - - - ADC ROR - SEI ADC - - - ADC ROR - '
 '- STA - - STY STA STX - DEY - TXA - STY STA STX - BCC STA - - STY STA STX - TYA STA TXS - - STA - - '
 'LDY LDA LDX - LDY LDA LDX - TAY LDA TAX - LDY LDA LDX - BCS LDA - - LDY LDA LDX - CLV LDA TSX - LDY LDA LDX - '
 'CPY CMP - - CPY CMP DEC - INY CMP DEX - CPY CMP DEC - BNE CMP - - - CMP DEC - CLD CMP - - - CMP DEC - '
 'CPX SBC - - CPX SBC INC - INX SBC NOP - CPX SBC INC - BEQ SBC - - - SBC INC - SED SBC - - - SBC INC -').split()
def mode(op):
    if op==0x20:return '${w}',3
    if op==0x6c:return '(${w})',3
    if op in(0x00,0x40,0x60):return '',1
    if op in(0x0a,0x2a,0x4a,0x6a):return 'A',1
    x=op&31
    if x==0x10:return 'rel',2
    if x in(0,2,9):return '#${b}',2
    if x==1:return '(${b},X)',2
    if x==0x11:return '(${b}),Y',2
    if x in(4,5,6):return '${b}',2
    if x in(0x14,0x15,0x16):return '${b},'+('Y' if op in(0x96,0xb6) else 'X'),2
    if x in(12,13,14):return '${w}',3
    if x==0x19:return '${w},Y',3
    if x in(0x1c,0x1d,0x1e):return '${w},'+('Y' if op==0xbe else 'X'),3
    return '',1
def disassemble(addr,data,lines):
    out=[];i=0
    while i<len(data) and len(out)<lines:
        op=data[i];name=NAMES[op];form,n=mode(op) if name!='-' else ('',1)
        raw=data[i:i+n]
        if len(raw)<n:break
        if name=='-':text=f'.BYTE ${op:02X}'
        elif form=='rel':text=f'{name} ${(addr+i+2+(raw[1]^128)-128)&65535:04X}'
        else:text=f'{name} {form}'.replace('{b}',f'{raw[-1]:02X}').replace('{w}',f'{int.from_bytes(raw[1:],"little"):04X}').strip()
        out.append(dict(addr=(addr+i)&65535,bytes=raw.hex(' '),text=text));i+=n
    return out

# ------------------------------------------------------------------ C128
KEY=re.compile(r'\{[a-z0-9]+\}|[ -\]a-z\n]')
START=Path(__file__).resolve().parent/'c128/start.prg'
LOW,RESULT=0x11b,0x0ffc          # Teil ab $0E00, der Rest gehört nach $1C01
FERN=Path(__file__).resolve().parent/'c128/fern.prg'    # dasselbe ab KFF2 2.T8, mit Laufwerk
PLAIN=re.compile(rb"[A-Z0-9 .+\-()!&'#%][A-Z0-9 ._+\-()!&'#%]*")
def short(name):
    """So heißt eine Datei der Karte im Laufwerk für den C128 (fs_native_entry in der Firmware)."""
    return (name[:-4] if len(name)>4 and name[-4:] in(b'.PRG',b'.SEQ',b'.USR') else name)[:16]
def drivename(parts,files):
    """Name für das Laufwerk des KFF2 und Befehl für den Ordner. None, wenn dort nicht eindeutig diese Datei gemeint wäre."""
    name=parts[-1]
    if any(not PLAIN.fullmatch(p) for p in parts):return None
    if name[-4:] in(b'.D64',b'.D71',b'.D81'):folder,name=parts,b'*,P'
    else:
        folder=parts[:-1]
        # Das Laufwerk vergleicht die ersten 16 Zeichen des kurzen Namens oder den ganzen langen.
        if [f for f in files if f==name or short(f)==name[:16]]!=[name]:return None
    command=b'CD//'+b'/'.join(folder)
    return (command,name) if len(command)+len(name)<250 else None
BUFFER=10                       # Tastaturpuffer des C128
RESERVED=((0x0000,0x03ff),(0x0c00,0x0dff),(0x1300,0x1bff),(0xff00,0xff04))      # wie in remote.py
BANKS=('0','1','15')
def overlaps(a,n,first,last):return a<=last and a+n>first

class Console(Remote):
    PATIENCE=20                 # Suche in großen Ordnern
    WAIT=.3                     # so lange wartet eine Eingabe auf eine andere
    def __init__(self,control=CONTROL):
        super().__init__(control);self.free=0;self.plain=0;self.first={};self.own=0
    @contextlib.contextmanager
    def turn(self):
        """Nie zugleich mit dem Hilfsprogramm: Tasten kämen ihm in die Quere, und STOP bräche es ab."""
        if not Helper.turn.acquire(timeout=self.WAIT):
            raise CardError('Der vorige Befehl läuft noch. Bitte gleich noch einmal versuchen' if self.own else
                'Der C128 überträgt gerade Dateien. Die Eingabe geht danach wieder')
        self.own+=1
        try:yield
        finally:self.own-=1;Helper.turn.release()
    # --- Bildschirm
    def live(self):
        if time.monotonic()>=self.plain:
            try:return json.loads(self.remote('live'))
            except Lost as e:
                if 'Unbekannter Befehl' not in str(e):raise
                self.plain=time.monotonic()+20      # älterer Empfänger: nur Buchstaben und Ziffern
        text=self.remote('screen').split('\n');w=40 if max(map(len,text))<=40 else 80
        return dict(connected=None,columns=w,plain=[t.ljust(w)[:w] for t in (text+['']*25)[:25]])
    def screen(self,since='',wait=1.5):
        """Der Bildschirm, sobald er sich von since unterscheidet, sonst nach wait Sekunden nur sein Stand."""
        end=time.monotonic()+wait
        while True:
            try:s=self.live()
            except Lost:s=dict(connected=False,running=False)
            mark=f'{zlib.crc32(json.dumps({k:v for k,v in s.items() if k!="serial"}).encode()):08x}'
            if mark!=since:break
            if time.monotonic()>=end:return dict(id=mark)
            time.sleep(.04)
        out=dict(id=mark,running=s.get('running',True),connected=s['connected'])
        if 'rows' in s:
            rows=[cells(bytes.fromhex(r)) for r in s['rows']]
            out.update(columns=s['columns'],text=[t for t,_ in rows],style=[x for _,x in rows])
        elif 'plain' in s:out.update(columns=s['columns'],text=s['plain'],style=['']*25)
        return out
    def status(self):
        """Cursor und Zustand. Während einer Übertragung wird der C128 nicht gefragt."""
        if not Helper.turn.acquire(blocking=False):return dict(busy=not self.own)      # eigene Eingaben und Abfragen zählen nicht
        self.own+=1
        try:
            s=self.info()
            # wie in helper.idle, eine angefangene Zeile zählt auch nicht als READY
            ready=not s['stopped'] and s['keys']==s['column']=='0' and not self.peek(0x7f,1,'0')[0]&0xc0
        finally:self.own-=1;Helper.turn.release()
        return dict(busy=False,ready=ready,columns=int(s['columns']),row=int(s['row']),column=int(s['column']),stopped=s['stopped'])
    def info(self):return dict(x.split('=',1) for x in self.remote('status').split())
    # --- Tasten
    def keys(self,text):
        if not isinstance(text,str) or not 0<len(text)<=600:raise ValueError
        todo=KEY.findall(text)
        if ''.join(todo)!=text:raise CardError('Diese Zeichen gibt es auf dem C128 nicht')
        with self.turn():
            end=time.monotonic()+3
            while todo:
                # free ist, was sicher noch in den Puffer passt. So wartet remote.py nie auf Platz.
                if self.free<=0:
                    s=self.info()
                    if s['stopped']:raise CardError('Das Programm ist angehalten. Erst mit „Weiter“ fortsetzen')
                    self.free=BUFFER-int(s['keys'])
                    if self.free<=0:
                        if time.monotonic()>end:raise CardError('Das Programm am C128 holt keine Tasten ab. Der Rest wurde nicht gesendet')
                        time.sleep(.05);continue
                part,todo=todo[:self.free],todo[self.free:]
                self.free-=len(part);self.remote('type',''.join(part));end=time.monotonic()+3
        return {}
    def stop(self):
        with self.turn():self.free=0;self.remote('stop')
        return {}
    def refresh(self):
        with self.turn():self.remote('refresh')
        return {}
    # --- Programme von der KFF2-Karte
    def start(self,path,files=()):
        """Startet ein BASIC-7-Programm von der KFF2-Karte ohne Neustart. files sind die Namen in seinem Ordner.
        Ab KFF2 2.T8 ist die Karte oder die Diskette dabei Laufwerk (Remote128/src/kffstart.s), sonst und
        bei Namen, die das Laufwerk nicht eindeutig findet, lädt c128/start.s nur das Programm."""
        raw=lambda n:n.encode('latin-1','replace').upper()              # bytes.upper ändert nur a bis z
        parts=[p.upper() for p in encode(path).split(b'/') if p]
        if not parts:raise ValueError
        disk=parts[-1][-4:] in(b'.D64',b'.D71',b'.D81');new=drivename(parts,[raw(f) for f in files])
        if disk and not new:raise CardError('Diesen Pfad kann das Laufwerk des KFF2 nicht öffnen. Bitte Ordner und Datei ohne Sonderzeichen benennen')
        peek=lambda a,n:self.peek(a,n,'0')
        with self.turn():
            self.free=0;idle(self.remote,peek)
            if peek(0x2d,2)!=b'\x01\x1c':raise CardError('Bitte am C128 erst GRAPHIC CLR eingeben, das BASIC liegt nicht ab $1C01')
            state=0
            if new:
                command,name=new;code=FERN.read_bytes();n=2+int.from_bytes(code[:2],'little')
                state=self.launch(code[2:n],code[n:]+bytes([len(name),len(command)])+command+name,0xe00,3584)
            if not new or state in(2,3) and not disk:
                code=START.read_bytes()
                state=self.launch(code[:LOW],code[LOW:]+b''.join(bytes([len(p)])+p for p in parts)+b'\0',0xe00+LOW-3,0xe00+LOW-3)
                if state in(2,3,4):state+=10
        if state!=1:
            name=path.rpartition('/')[2]
            raise CardError({2:'Disketten startet das KFF2 im C128-Modus erst ab Firmware 2.T8',3:'Auf der KFF2-Karte liegt noch die alte REMOTE128.ROM, das Laufwerk fehlt darin',
                4:'Auf der Diskette ist kein Programm' if disk else f'„{path}“ gibt es auf der KFF2-Karte nicht',5:f'„{name}“ ist zu groß',
                6:f'„{name}“ ist kein BASIC-Programm für den C128. C64-Programme starten mit einem Neustart über das KFF2',7:f'„{path}“ lässt sich auf der KFF2-Karte nicht öffnen',
                12:'Das KFF2 antwortet dem C128 nicht. Dafür braucht es Firmware 2.T6 im Modus F6, mit eingeschalteter REU 2.T7',13:'Fehler beim Zugriff auf die Karte',
                14:f'„{path}“ gibt es auf der KFF2-Karte nicht'}.get(state,f'Fehler {state} beim Starten'))
        return {}
    def launch(self,low,high,stop,entry):
        """Beide Teile eines Startprogramms ablegen und aufrufen. Solange es nicht lädt, bleibt das BASIC-Programm erhalten."""
        peek=lambda a,n:self.peek(a,n,'0')
        def put(a,b):
            self.remote('poke',f'{a:04X}',b.hex(),'0')
            if peek(a,len(b))!=b:raise CardError('Das Startprogramm kam nicht richtig an')
        keep=peek(0x1c01,len(high));state=0
        try:
            put(0x1c01,high);put(0xe00,low);put(RESULT,b'\0')
            # genau zehn Tasten, damit nie eine halbe Zeile im Puffer bleibt
            self.remote('type',f'{{esc}}qsys{entry}{{return}}');end=time.monotonic()+self.PATIENCE
            while not state:
                if time.monotonic()>end:
                    if peek(0x1c01,24)!=high[:24]:break         # das Programm läuft schon
                    raise CardError(BUSY)
                time.sleep(.05)
                try:state=peek(RESULT,1)[0]
                except Lost:pass            # kurze Störung
        finally:
            if state!=1:
                # Ein schnell gestartetes Programm kann die Meldung überschrieben haben, dann steht es schon ab $1C01.
                if state in range(2,8) or peek(0x1c01,24)==high[:24]:
                    # Kommt BASIC erst später dazu, kehrt der Aufruf sofort zurück.
                    if not state:put(stop,b'\x60')
                    put(0x1c01,keep)
                else:state=1
        return state
    # --- Debugger
    def debug(self,op,addr=None):
        """pause, step, go, basic oder regs. Antwort: Register, Haltepunkte und die nächsten Befehle."""
        if op not in('pause','step','go','basic','regs'):raise ValueError
        with self.turn():
            self.free=0
            if op!='regs':self.remote(op)
            return self.view()
    def view(self):
        t=self.remote('regs').split();r=dict(x.split('=') for x in t if '=' in x)
        out={k.lower():int(v,16) for k,v in r.items()};out['flags']=t[-2];out['stopped']='' if t[-1]=='läuft' else t[-1]
        points=self.points();code=[]
        if out['stopped']:
            pc=out['pc'];n=min(36,0x10000-pc);bank=self.bank(out['mmu'],pc)
            if not self.io(pc,n,bank):
                b=bytearray(self.peek(pc,n,bank))
                for a in points:
                    if bank!='1' and pc<=a<pc+n and a in self.first:b[a-pc]=self.first[a]
                code=disassemble(pc,bytes(b),10)
        return dict(regs=out,points=points,code=code)
    @staticmethod
    def bank(mmu,addr):
        """Welche Sicht von remote.py dem Programm am nächsten kommt."""
        if mmu&0x3f==0x3f or addr<0x4000:return '1' if mmu&0x40 else '0'
        return '15'
    @staticmethod
    def io(addr,n,bank):
        # Schon Lesen ändert dort etwas: $DE00 bis $DFFF gehören dem KFF2, $DC00 bis $DDFF den Zeitgebern.
        return bank=='15' and overlaps(addr,n,0xdc00,0xdfff)
    def points(self):
        t=self.remote('break');return [] if t=='keine' else [int(x,16) for x in t.split()]
    def setpoint(self,addr,on):
        self.check(addr,1,'0')
        with self.turn():
            if on:
                if addr not in self.points():
                    if any(overlaps(addr,1,a,b) for a,b in RESERVED):raise CardError('Dort liegt REMOTE128 oder das System')
                    old=self.peek(addr,1,'0')[0];self.remote('break',f'{addr:04X}');self.first[addr]=old
            else:self.remote('clear',f'{addr:04X}');self.first.pop(addr,None)
            return self.view()
    @staticmethod
    def check(addr,n,bank):
        if type(addr) is not int or not 0<=addr<=0xffff or bank not in BANKS or not 0<n<=0x10000-addr:raise CardError('Die Adresse geht nicht')
    def memory(self,addr,bank):
        n=min(256,0x10000-addr) if type(addr) is int else 0;self.check(addr,n,bank)
        if self.io(addr,n,bank):raise CardError('Der Bereich $DC00 bis $DFFF bleibt in Bank 15 gesperrt, schon Lesen stört dort den C128 und das KFF2')
        with self.turn():b=self.peek(addr,n,bank)
        return dict(addr=addr,bank=bank,data=b.hex())
    def write(self,addr,bank,data):
        b=bytes.fromhex(data)
        if len(b)>64:raise CardError('Höchstens 64 Bytes auf einmal')
        self.check(addr,len(b),bank)
        if any(overlaps(addr,len(b),*r) for r in RESERVED) or bank=='15' and addr+len(b)>0x4000:
            raise CardError('Dort liegt REMOTE128, das System, ein ROM oder ein Chip. Dieser Bereich ist gesperrt')
        with self.turn():
            if bank!='1' and any(addr<=a<addr+len(b) for a in self.points()):raise CardError('Dort steht ein Haltepunkt. Erst entfernen')
            self.remote('poke',f'{addr:04X}',b.hex(),bank);back=self.peek(addr,len(b),bank)
        if back!=b:raise CardError('Dort steht jetzt etwas anderes. Vielleicht benutzt ein Programm diese Stelle')
        return self.memory(addr&0xfff0,bank)
