"""Hilfsprogramm im C128 (c128/iec.s). Der Mac lädt es über REMOTE128 in den Speicher und
startet es mit SYS. Es nimmt Aufträge an und kehrt danach zu BASIC zurück."""
import contextlib, struct, threading, time
from pathlib import Path
from cards import CONTROL, CardError, Lost, Remote

CODE=Path(__file__).resolve().parent/'c128/iec.prg'
START,NAME,BOX,OUT,ALIVE=0xb000,0xb600,0xb700,0xb710,0xb717
STUB=0x0ff0
COMMAND,DATA=113,114
OPENFILE,CLOSEFILE,READ,WRITE,CHECK,QUIT,GIVE,TAKE=range(1,9)

BUSY='Der C128 ist beschäftigt. Dafür muss dort BASIC mit READY auf eine Eingabe warten'
def idle(remote,get):
    """Wirft, solange BASIC nicht mit READY auf eine Eingabe wartet."""
    state=dict(x.split('=') for x in remote('status').split() if '=' in x)
    # $7F Programm läuft, $D0 wartende Tasten
    if state.get('stopped') or get(0x7f,1)[0]&0xc0 or get(0xd0,1)[0]:raise CardError(BUSY)
    if state.get('column')!='0':raise CardError('Am C128 steht eine angefangene Zeile. Bitte dort Return drücken')

class Helper(Remote):
    turn=threading.RLock();waiting=0;count=threading.Lock()     # ein Hilfsprogramm für alle Laufwerke
    dev=9
    def __init__(self,control=CONTROL,top=0x9000,pause=.03,patience=120):
        super().__init__(control);self.top=top;self.pause=pause;self.patience=patience;self.seq=0;self.depth=0
    def again(self,*items):
        """Kurze Störungen überstehen. Schreiben und Lesen im Speicher darf doppelt vorkommen."""
        end=time.monotonic()+25
        while True:
            try:return self.remote(*items)
            except Lost:
                if time.monotonic()>end:raise
                time.sleep(1)
    def get(self,addr,n):
        b=bytes.fromhex(''.join(line[6:] for line in self.again('peek',f'{addr:04X}',str(n),'0').splitlines()))
        if len(b)!=n:raise Lost('Antwort unvollständig')
        return b
    def put(self,addr,data):self.again('poke',f'{addr:04X}',data.hex(),'0')
    def start(self):
        idle(self.remote,self.get)
        if int.from_bytes(self.get(0x1210,2),'little')>self.top:raise CardError('Das BASIC-Programm im C128 ist zu groß, bitte dort NEW eingeben')
        code=CODE.read_bytes()[2:];stub=bytes([0x8d,0,0xff,0x20,START&255,START>>8,0xa9,0,0x8d,0,0xff,0x60])
        if self.get(ALIVE,1)==b'\xa5' and self.get(STUB,len(stub))==stub:
            # Läuft noch, weil sdweb.py mitten in der Arbeit beendet wurde.
            seq=self.get(OUT+6,1)[0]%255+1;self.put(BOX,struct.pack('<BBBBHHBB',COMMAND,self.dev,0,0,0,0,seq,QUIT))
            end=time.monotonic()+3
            while self.get(ALIVE,1)!=b'\0' and time.monotonic()<end:time.sleep(self.pause)
            time.sleep(.05)
        self.put(START,code)
        if self.get(START,len(code))!=code:raise CardError('Das Hilfsprogramm kam nicht richtig an')
        self.saved=self.get(STUB,len(stub));self.put(OUT,bytes(8));self.put(STUB,stub)
        try:
            self.remote('type',f'{{esc}}qsys{STUB},14{{return}}')
            end=time.monotonic()+8
            while self.get(ALIVE,1)!=b'\xa5':
                if time.monotonic()>end:raise CardError(BUSY)
                time.sleep(self.pause)
        except BaseException:self.put(STUB,self.saved);raise
    def do(self,op,lfn=COMMAND,sa=0,name=b'',count=0,want=0):
        """Ein Auftrag an das Hilfsprogramm: (Endekennung, Anzahl, CRC)."""
        if name:self.put(NAME,name)
        self.seq=self.seq%255+1
        box=struct.pack('<BBBBHHBB',lfn,self.dev,sa,len(name),count,want,self.seq,op)
        self.put(BOX,box);end=time.monotonic()+self.patience
        while True:
            b=self.get(BOX,24);err,st,got,crc,done,alive=struct.unpack('<BBHHBB',b[16:])
            if done==self.seq:break
            if alive!=0xa5:raise CardError('Das Hilfsprogramm am C128 wurde beendet, vielleicht mit STOP')
            if b[8]!=self.seq:self.put(BOX,box)         # kam nicht an
            if time.monotonic()>end:raise CardError('Das Laufwerk antwortet nicht')
            time.sleep(self.pause)
        if err==0xf1:raise CardError('Am C128 mit STOP abgebrochen')
        if err==5 or st&0x80:raise CardError(f'Laufwerk {self.dev} antwortet nicht')
        if err==0xf3:raise CardError('Das KFF2 antwortet nicht')
        if err:raise CardError(f'Fehler {err} am C128')
        return st,got,crc
    def leave(self):
        try:
            self.do(QUIT);end=time.monotonic()+5
            while self.get(ALIVE,1)!=b'\0' and time.monotonic()<end:time.sleep(self.pause)
            time.sleep(.05)         # bis der Aufruf in BASIC zurück ist
            self.put(STUB,self.saved)
        except CardError:pass
    @contextlib.contextmanager
    def running(self):
        """Ein geladenes Hilfsprogramm. Verschachtelt bleibt es dasselbe."""
        with Helper.count:Helper.waiting+=1
        try:got=Helper.turn.acquire(timeout=60)
        finally:
            with Helper.count:Helper.waiting-=1
        if not got:raise CardError('Der C128 ist mit einer anderen Übertragung beschäftigt')
        try:
            if self.depth:yield;return
            self.start();self.depth=1
            try:self.seq=0;yield
            finally:self.depth=0;self.leave()
        finally:Helper.turn.release()
