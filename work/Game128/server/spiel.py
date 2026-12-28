"""Spielserver für GAME128: Räume, Züge, Chat und Wiederverbindung für C128-Programme mit src/net.c.

    python3 spiel.py                                        nur auf diesem Mac (Webseite und Tests)
    python3 spiel.py --bind 192.168.0.11 --c128 192.168.0.20   im Heimnetz, nur für diesen C128
    ... --gast 6434                                     dazu ein eigener Port für Mitspieler aus dem Internet

Die Webseite http://127.0.0.1:8088/ spielt mit. Ohne Regelklasse reicht der Server Nachrichten nur
weiter. Liegt in spiele/ eine Regelklasse (sdk/ANLEITUNG.md), mischt, verteilt und prüft sie, und
Computer besetzen freie Plätze. Protokoll siehe README.md."""
import argparse,asyncio,collections,contextlib,os,hashlib,hmac,importlib.util,ipaddress,json,random,secrets,socket,ssl,struct,sys,time,traceback,unicodedata
from pathlib import Path
try:import vier
except ImportError:vier=None            # Paket ohne Spiele
HERE=Path(__file__).resolve().parent
PORT,WEB=6433,8088
VERSION=1
MOST=48                     # Bytes je Nachricht, wie NET_MAX
SILENT,FORGET=15,90         # Sekunden bis abwesend, bis endgültig weg
BACKLOG=100                 # unbestätigte Nachrichten, Nummern haben 8 Bit
SESSIONS=32
GUESTS,NEAR=16,4            # Gäste insgesamt und je öffentlicher Adresse, so bleibt immer Platz für das Heimnetz
DIALS,TUNNEL=20,120         # Einwahlen je Minute und Adresse, für private Adressen (Tunnel) mehr
IDLE,LINGER=120,900         # Sekunden ohne Eingabe, nach denen ein Gast bei vollem Haus Platz macht: ohne Raum, im Raum
TRIES,WRONG=8,300           # falsche Raumpasswörter je Adresse, danach so viele Sekunden Pause
BAN=86400                   # so lange bleibt eine hinausgeworfene Adresse draußen
RATE,BURST=10,40            # Pakete eines Gastes je Sekunde, danach wird er gebremst
BOTS={'VIER':vier.Bot} if vier else {}
SERVER=255                  # Absender von Nachrichten der Regelklasse
PAUSE=.7                    # Sekunden vor jedem Zug eines Computers
def load(folder):
    """Regelklassen aus spiele/<name>.py, Kennung -> Modul. Eine kaputte Datei hält die anderen nicht auf."""
    out={}
    for f in sorted(Path(folder).glob('*.py')):
        try:
            spec=importlib.util.spec_from_file_location('spiele_'+f.stem,f);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
            name=m.Tisch.spiel;m.Falsch
            if not (1<=len(name)<=8 and name.isascii() and name.isalnum() and name==name.upper()) or name in BOTS or name=='STATUS' or name in out:raise ValueError(f'Kennung {name!r} ungültig oder doppelt')
            if not m.Tisch.plaetze or not all(2<=n<=8 for n in m.Tisch.plaetze):raise ValueError('plaetze: 2 bis 8')
            page=f.with_suffix('.html');m.PAGE=page if page.is_file() else None;out[name]=m
        except Exception as e:print(f'{f.name} nicht geladen: {type(e).__name__}: {e}',flush=True)
    return out
def tls(code):
    """TLS ohne Zertifikat, die Einladung ist der Schlüssel (ECDHE-PSK). Derselbe Weg steht in Link14/esp/src/bridge.h."""
    key=hashlib.pbkdf2_hmac('sha256',code.encode(),b'GAME128 TLS',4096)
    c=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);c.minimum_version=c.maximum_version=ssl.TLSVersion.TLSv1_2
    c.set_ciphers('ECDHE-PSK-AES128-CBC-SHA256');c.options|=ssl.OP_NO_TICKET|ssl.OP_NO_RENEGOTIATION|ssl.OP_NO_COMPRESSION
    c.set_psk_server_callback(lambda who:key if who=='GAME128' else b'');return c
def ping(writer):
    """Laufzeit bis zum Gerät und zurück in ms, wie das Betriebssystem sie an der Verbindung misst, sonst None"""
    try:
        s=writer.get_extra_info('socket')
        if sys.platform=='linux':n=struct.unpack_from('=I',s.getsockopt(socket.IPPROTO_TCP,socket.TCP_INFO,104),68)[0]/1000
        elif sys.platform=='darwin':n=struct.unpack_from('=I',s.getsockopt(socket.IPPROTO_TCP,0x106,112),44)[0]     # TCP_CONNECTION_INFO
        else:return None
        return max(1,round(n))
    except (OSError,AttributeError,struct.error):return None
def plain(s):
    """Text für den C128: ASCII ohne Steuerzeichen"""
    s=str(s)
    for a,b in (('ä','ae'),('ö','oe'),('ü','ue'),('Ä','Ae'),('Ö','Oe'),('Ü','Ue'),('ß','ss')):s=s.replace(a,b)
    s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode()
    return ''.join(c if ' '<=c<='z' and c not in '\\^_`' else '-' for c in s)

class Room:
    def __init__(s,name,game,size):s.name,s.game,s.size=name,game,size;s.seats=[None]*size;s.round=0;s.playing=False;s.table=None;s.pending=False;s.closed=False;s.code=''
    def people(s):return [p for p in s.seats if p]
    def open(s):return None in s.seats and not s.playing and all(p.ready for p in s.people())
    def running(s):return s.playing and s.table is not None and not s.table.fertig
    def tell(s,kind,who,data=b'',skip=None):
        for p in s.people():
            if p is not skip:p.tell(kind,who,data)

class Player:
    """Ein Teilnehmer, unabhängig davon, wie er verbunden ist"""
    away=False;bot=False
    def __init__(s,hub,name,game):
        s.hub,s.game=hub,game;s.name=plain(name).strip()[:12] or 'Gast';s.room=None;s.seat=0;s.ready=False;s.born=time.monotonic();hub.count+=1;s.nr=hub.count
    def tell(s,kind,who=0,data=b''):raise NotImplementedError
    def do(s,kind,data):
        """Ein Auftrag des Teilnehmers"""
        room=s.room
        if kind=='V':
            for r in s.hub.rooms.values():
                # Räume mit Passwort nur für Programme, die danach fragen können
                if r.game==s.game and r.open() and (data or not r.code):s.tell('V',len(r.people())|128*bool(r.code),r.name.encode())
            s.tell('E')
        elif kind in 'HK' and len(data)>1:
            t=data[1:].decode('ascii','replace');s.join(plain(t[:12].replace('\0',' ')).strip(),data[0],kind,plain(t[12:]).strip()[:12].lower())
        elif kind=='J' and data:s.join(plain(data[1:].decode('ascii','replace')).strip()[:12],data[0])
        elif kind=='D' and room and room.playing and len(data)<=MOST:
            if room.table:s.hub.play(room,s.seat,data)
            else:room.tell('D',s.seat,data,s)
        elif kind=='C' and room and data:room.tell('C',s.seat,plain(data.decode('ascii','replace')).encode()[:MOST],s)
        elif kind=='R' and room and not room.running():
            if not s.ready:s.ready=True
            elif room.playing or room.game not in s.hub.tables:return
            else:s.hub.fill(room)       # wartet schon: Computer auf die freien Plätze
            s.hub.start(room)
        elif kind=='L':s.leave()
    def join(s,name,size,kind='J',code=''):
        """J betritt oder eröffnet, H eröffnet und gibt das Passwort vor, K betritt nur. Gründe für X stehen in net.h."""
        s.leave();hub=s.hub;rules=hub.tables.get(s.game)
        if not 2<=size<=8 or rules and size not in rules.Tisch.plaetze:return s.tell('X',1)
        if kind=='H':
            if not name or name=='*':return s.tell('X',2)
            n,i=name,2                      # viele heißen C128: dann C1282 und so weiter
            while (s.game,n.lower()) in hub.rooms:n=name[:12-len(str(i))]+str(i);i+=1
            room=Room(n,s.game,size);room.code=code;s.tell('V',1|128*bool(code),n.encode())
        elif kind=='K':
            room=hub.rooms.get((s.game,name.lower()))
            if not room:return s.tell('X',5)
        elif name=='*':
            if not rules and (size!=2 or s.game not in BOTS):return s.tell('X',2)
            i=1
            while (s.game,f'mac{i}') in hub.rooms:i+=1
            room=Room(f'Mac{i}',s.game,size)
        elif name:room=hub.rooms.get((s.game,name.lower())) or Room(name,s.game,size)
        else:
            room=next((r for r in hub.rooms.values() if r.game==s.game and r.size==size and r.open() and not r.code),None)
            if not room:
                i=1
                while (s.game,f'raum{i}') in hub.rooms:i+=1
                room=Room(f'Raum{i}',s.game,size)
        if not room.open() or room.size!=size:return s.tell('X',1)
        if room.code and kind!='H' and (why:=hub.locked(room,code,getattr(s,'guest',None) or s.nr)):return s.tell('X',why)
        hub.rooms[s.game,room.name.lower()]=room
        s.enter(room)
        if name=='*':
            if rules:hub.fill(room)
            else:Machine(hub,s.game).enter(room)
        hub.start(room)
    def enter(s,room):
        s.room=room;s.seat=room.seats.index(None);room.seats[s.seat]=s;s.ready=True
        for p in room.people():
            if p is not s:s.tell('N',p.seat,p.name.encode())
        room.tell('N',s.seat,s.name.encode())
    def leave(s):
        room=s.room
        if not room:return
        s.room=None;s.ready=False;room.seats[s.seat]=None
        if room.table and any(not p.bot for p in room.people()):
            # Ein Computer übernimmt den Platz, die Runde geht weiter
            room.tell('L',s.seat);s.hub.fill(room)
            for p in room.people():
                if p.bot and not room.running():p.ready=True
            s.hub.start(room);s.hub.think(room);return
        room.playing=False
        if room.game not in s.hub.tables:
            for p in room.people():p.ready=False
        room.tell('L',s.seat)
        if all(p.bot for p in room.people()):
            for p in room.people():p.room=None
            room.closed=True;s.hub.rooms.pop((room.game,room.name.lower()),None)
    def gone(s,away):
        if away!=s.away:
            s.away=away
            if s.room:s.room.tell('O' if away else 'B',s.seat,skip=s)

class Machine(Player):
    """Computergegner"""
    bot=True
    def __init__(s,hub,game):s.brain=BOTS[game]();super().__init__(hub,s.brain.name,game)
    def tell(s,kind,who=0,data=b''):
        if kind=='S':s.brain.start(who,data[0],data[1])
        elif kind=='D':s.brain.get(data)
        else:return
        asyncio.get_running_loop().call_later(s.brain.pause,s.turn,s.room.round if s.room else 0)
    def turn(s,round_):
        if not s.room or s.room.round!=round_ or not s.room.playing:return
        if wait:=s.hub.resting():asyncio.get_running_loop().call_later(wait,s.turn,round_);return
        with s.hub.working():m=s.brain.move()
        if m is not None:s.do('D',m)
        if s.brain.over:s.do('R',b'')

class Stand(Player):
    """Computer auf einem Platz eines Spiels mit Regelklasse. Er zieht über Hub.think."""
    bot=True
    def tell(s,kind,who=0,data=b''):pass

class Remote(Player):
    """C128 über TCP. Nachrichten bleiben liegen, bis er sie bestätigt."""
    def __init__(s,hub,name,game):
        super().__init__(hub,name,game);s.guest=None;s.last=time.monotonic();s.id=secrets.token_bytes(4);s.log=[];s.seq=0;s.got=0;s.writer=None;s.lost=time.monotonic()
    def frame(s,*b):
        b=b''.join(x if isinstance(x,bytes) else bytes([x]) for x in b)
        if s.writer:s.writer.write(bytes([len(b)])+b)
    def tell(s,kind,who=0,data=b''):
        s.seq=s.seq+1&255;b=kind.encode()+bytes([s.seq,who])+data;s.log.append((s.seq,b))
        if len(s.log)>BACKLOG:asyncio.get_running_loop().call_soon(s.hub.forget,s);return
        s.frame(b)
    def seen(s,n):
        while s.log and (n-s.log[0][0])&255<128:s.log.pop(0)
    def attach(s,writer,seen,known):
        if s.writer:s.writer.close()
        s.writer=writer;s.seen(seen);s.frame(b'W',s.id,int(known),s.got)
        for _,b in s.log:s.frame(b)
        s.gone(False)
    def detach(s,writer):
        if s.writer is writer:s.writer=None;s.lost=time.monotonic();s.gone(True)

class Page(Player):
    """Spieler auf der Webseite. Sie holt sich alles ab der Nummer, die sie schon hat."""
    def __init__(s,hub,name,game):
        super().__init__(hub,name,game);s.id=secrets.token_hex(8);s.log=[];s.news=asyncio.Event();s.lost=time.monotonic();s.polls=0
    def tell(s,kind,who=0,data=b''):
        s.log.append([kind,who,list(data) if kind in 'SD' else data.decode('ascii','replace')]);s.news.set()
        if len(s.log)>5000:asyncio.get_running_loop().call_soon(s.hub.forget,s)
    async def poll(s,n):
        s.polls+=1;s.gone(False)
        try:
            if n>=len(s.log):
                s.news.clear()
                try:await asyncio.wait_for(s.news.wait(),8)
                except asyncio.TimeoutError:pass
            return s.log[n:]
        finally:s.polls-=1;s.lost=time.monotonic()

class Hub:
    def __init__(s,c128=(),trouble=0,verbose=True,tables=None):
        s.tables=tables or {};s.rooms={};s.players=[];s.c128=set(c128);s.trouble=trouble;s.verbose=verbose;s.token=secrets.token_hex(16);s.sockets=0;s.visits=0;s.dials={};s.code='';s.tls=None;s.strict=False;s.born=time.monotonic();s.log=collections.deque(maxlen=40)
        s.guests=GUESTS;s.only=None;s.banned={};s.wrong={};s.rest=0;s.count=0
    # Computergegner rechnen höchstens die halbe Zeit, auch wenn viele Gäste gleichzeitig gegen sie spielen
    def resting(s):return max(0,s.rest-time.monotonic())
    @contextlib.contextmanager
    def working(s):
        t=time.monotonic()
        try:yield
        finally:now=time.monotonic();s.rest=2*now-t
    def state(s):
        """Für die Statusseite. Mit Adressen, also nur für den Betreiber, und ohne Einladung und Kennungen."""
        now=time.monotonic();people=[]
        for p in s.players:
            w=getattr(p,'writer',None);page=isinstance(p,Page);gone=not (p.polls if page else w)
            people.append(dict(nr=p.nr,guest=bool(getattr(p,'guest',None)),near=ipaddress.ip_address(getattr(p,'guest',None) or '127.0.0.1').is_private,name=p.name,game=p.game,room=p.room.name if p.room else '',kind='Webseite' if page else 'C128',since=int(now-p.born),
                away=int(now-p.lost)+1 if gone and (not page or now-p.lost>SILENT) else 0,ping=ping(w) if w else None,address=(w.get_extra_info('peername') or ('',))[0] if w else ''))
        return dict(up=int(now-s.born),banned=sum(t>now for t in s.banned.values()),games=sorted({*s.tables,*BOTS}),people=people,log=list(s.log)[::-1],
            rooms=[dict(game=r.game,name=r.name,locked=bool(r.code),round=r.round,playing=r.running() if r.table else r.playing,seats=[p and p.name for p in r.seats]) for r in s.rooms.values()])
    def locked(s,room,code,who):
        """0, wenn das Passwort stimmt. Wer zu oft rät, muss warten, auch in anderen Räumen."""
        now=time.monotonic();s.wrong={k:v for k,v in s.wrong.items() if now-v[1]<WRONG};n=s.wrong.get(who,(0,0))[0]
        if n>=TRIES:return 6
        if hmac.compare_digest(code.encode(),room.code.encode()):return 0
        if code:s.wrong[who]=(n+1,now)
        return 4
    def say(s,*a):
        s.log.append((int(time.time()),' '.join(map(str,a))))
        if s.verbose:print(time.strftime('%H:%M:%S'),*a,flush=True)
    def start(s,room):
        if None in room.seats or not all(p.ready for p in room.people()):return
        if room.running():return
        room.playing=True;first=room.round%room.size;room.round+=1;seed=random.randrange(256)
        for p in room.people():p.ready=False
        s.say(f'{room.game} {room.name}: Runde {room.round},',' gegen '.join(p.name for p in room.people()))
        for p in room.people():p.tell('S',p.seat,bytes([first,seed,room.size]))
        rules=s.tables.get(room.game)
        if rules:
            def begin():
                if not room.table:room.table=rules.Tisch(room.size,random.SystemRandom())
                return room.table.start(first)
            try:s.rule(room,begin)
            except rules.Falsch:s.broken(room)
    # ------------------------------------------------------------ Spiele mit Regelklasse
    def fill(s,room):
        while None in room.seats:Stand(s,f'Computer {room.seats.index(None)+1}',room.game).enter(room)
    def rule(s,room,f):
        """Ruft die Regelklasse auf und verteilt, was sie zurückgibt. Falsch geht an den Aufrufer.
        Ein Fehler in der Klasse beendet nur diesen Raum."""
        try:
            out=f()
            for to,d in out:
                if not (to is None or type(to) is int and 0<=to<room.size) or not isinstance(d,bytes) or not 1<=len(d)<=MOST or not 1<=d[0]<=254:
                    raise ValueError(f'Nachricht {(to,d)!r}')
        except s.tables[room.game].Falsch:raise
        except Exception:s.broken(room);return
        for to,d in out:
            for p in room.people():
                if to is None or to==p.seat:p.tell('D',SERVER,d)
        if room.table.fertig:
            for p in room.people():
                if p.bot:p.ready=True
            s.start(room)
        s.think(room)
    def broken(s,room):
        s.say(f'{room.game} {room.name}: Fehler in der Regelklasse, Raum geschlossen');traceback.print_exc()
        room.closed=True;room.playing=False;s.rooms.pop((room.game,room.name.lower()),None)
        for p in room.people():
            p.room=None;p.ready=False;p.tell('X',3)
    def play(s,room,seat,data):
        try:s.rule(room,lambda:room.table.zug(seat,data))
        except s.tables[room.game].Falsch as e:room.seats[seat].tell('D',SERVER,bytes([255,int(e.grund)&255]))
    def think(s,room):
        if room.pending or room.closed or not room.running() or not any(p.bot for p in room.people()):return
        room.pending=True;asyncio.get_running_loop().call_later(PAUSE,s.move,room)
    def move(s,room):
        """Höchstens ein Zug, dann wieder eine Pause"""
        room.pending=False
        if room.closed or not room.running():return
        if wait:=s.resting():room.pending=True;asyncio.get_running_loop().call_later(wait,s.move,room);return
        try:
            for p in room.people():
                if not p.bot:continue
                with s.working():d=room.table.computer(p.seat)
                if d is not None:
                    s.rule(room,lambda:room.table.zug(p.seat,d));return
        except Exception:s.broken(room)
    def forget(s,p):
        if p not in s.players:return
        s.players.remove(p);p.leave()
        w=getattr(p,'writer',None)
        if w:p.writer=None;w.close()
        s.say(p.name,'ist weg')
    async def clock(s):
        while True:
            await asyncio.sleep(1);now=time.monotonic()
            for p in list(s.players):
                if isinstance(p,Page):
                    if p.polls:continue
                    if now-p.lost>SILENT:p.gone(True)
                elif p.writer:continue
                if now-p.lost>FORGET:s.forget(p)
    # ------------------------------------------------------------ C128
    def welcome(s,peer):
        """Darf diese Adresse jetzt den Gästeport anrufen?"""
        now=time.monotonic();s.dials={k:v for k,v in s.dials.items() if now-v[-1]<60}
        l=[t for t in s.dials.get(peer,()) if now-t<60]
        if s.banned.get(peer,0)>now:return False
        if s.visits>=2*s.guests or len(l)>=(TUNNEL if ipaddress.ip_address(peer).is_private else DIALS):return False
        if peer not in s.dials and len(s.dials)>=1000:return False
        s.dials[peer]=l+[now];return True
    def room_for(s,peer):
        l=[p for p in s.players if getattr(p,'guest',None)]
        if not ipaddress.ip_address(peer).is_private and sum(p.guest==peer for p in l)>=NEAR:return False
        if len(l)<s.guests:return True
        # voll: wer am längsten nichts getan hat, macht Platz
        now=time.monotonic();l=[p for p in l if now-p.last>(LINGER if p.room else IDLE)]
        if not l:return False
        s.forget(min(l,key=lambda p:p.last));return True
    def kick(s,nr):
        """Wirft einen Gast hinaus. Seine Adresse bleibt einen Tag gesperrt, eine private nicht: dahinter steckt der Router oder ein Tunnel."""
        p=next((p for p in s.players if p.nr==nr and getattr(p,'guest',None)),None)
        if not p:return False
        now=time.monotonic();s.banned={k:t for k,t in s.banned.items() if t>now}
        same=[p]
        if not ipaddress.ip_address(p.guest).is_private:
            if len(s.banned)>=1000:s.banned.pop(min(s.banned,key=s.banned.get))
            s.banned[p.guest]=now+BAN;same=[x for x in s.players if getattr(x,'guest',None)==p.guest]
        for x in same:s.say(x.name,'wurde hinausgeworfen');s.forget(x)
        return True
    def invite(s,code,strict=False):s.code=code;s.tls=tls(code) if code else None;s.strict=strict
    async def door(s,sock):
        """Gästeport: jeder darf anrufen, aber mit engeren Grenzen. Er führt nur zu den Spielen."""
        loop=asyncio.get_running_loop();jobs=set()
        while True:
            try:conn,peer=await loop.sock_accept(sock)
            except OSError:await asyncio.sleep(.2);continue
            if not s.welcome(peer[0]):conn.close();continue
            s.visits+=1;j=loop.create_task(s.guest(conn,peer[0]));jobs.add(j);j.add_done_callback(jobs.discard)
    async def guest(s,conn,peer):
        """Das erste Byte zeigt, ob der Gast verschlüsselt"""
        loop=asyncio.get_running_loop();writer=None
        try:
            conn.setblocking(False);ready=loop.create_future();loop.add_reader(conn,lambda:ready.done() or ready.set_result(0))
            try:await asyncio.wait_for(ready,5)
            finally:loop.remove_reader(conn)
            first=conn.recv(1,socket.MSG_PEEK);safe=first==b'\x16'
            if not first or (safe and not s.tls):return
            reader=asyncio.StreamReader(limit=1024);protocol=asyncio.StreamReaderProtocol(reader)
            transport,_=await loop.connect_accepted_socket(lambda:protocol,conn,ssl=s.tls if safe else None,ssl_handshake_timeout=8 if safe else None)
            writer=asyncio.StreamWriter(transport,protocol,reader,loop);await s.talk(reader,writer,peer,safe)
        except (OSError,asyncio.TimeoutError):pass      # ssl.SSLError gehört zu OSError
        finally:
            s.visits-=1
            if not writer:conn.close()
    async def c128_(s,reader,writer):
        if writer.get_extra_info('peername')[0] not in s.c128 or s.sockets>=SESSIONS:writer.close();return
        s.sockets+=1
        try:await s.talk(reader,writer)
        finally:s.sockets-=1
    async def talk(s,reader,writer,guest=None,safe=False):
        p=None;tokens,at=BURST,time.monotonic()
        async def frame(limit):
            async def read():return await reader.readexactly((await reader.readexactly(1))[0])
            return await asyncio.wait_for(read(),limit)
        try:
            b=await frame(5)
            # Version 2 ist dasselbe mit 16 Zeichen Einladung dahinter
            if len(b)<2 or b[0]!=72 or (b[1],len(b)) not in ((VERSION,27),(VERSION+1,43)):writer.write(b'\x02X\x01');await writer.drain();return
            if guest and s.strict and not safe or guest and s.code and not hmac.compare_digest(b[27:].rstrip(b'\0').upper(),s.code.encode()):writer.write(b'\x02X\x02');await writer.drain();return
            id_,seen=b[2:6],b[6];game,name=(x.split(b'\0')[0].decode('ascii','replace') for x in (b[7:15],b[15:27]))
            p=next((x for x in s.players if isinstance(x,Remote) and x.guest==guest and hmac.compare_digest(x.id,id_)),None);known=bool(p)
            if not p:
                if any(id_):seen=0
                if guest and s.only is not None and game.upper() not in s.only:writer.write(b'\x02X\x01');await writer.drain();return
                if guest:
                    if not s.room_for(guest):return
                elif sum(not getattr(p,'guest',None) for p in s.players)>=SESSIONS:return
                p=Remote(s,name,game.upper());p.guest=guest;s.players.append(p)
            p.attach(writer,seen,known);s.say(p.name,'wieder da' if known else f'verbunden ({p.game})'+(' als Gast, '+('verschlüsselt' if safe else 'NICHT verschlüsselt'))*bool(guest))
            left=s.trouble
            while True:
                b=await frame(SILENT)
                if guest:
                    now=time.monotonic();tokens=min(BURST,tokens+(now-at)*RATE)-1;at=now
                    if tokens<0:await asyncio.sleep(-tokens/RATE)
                if p.writer is not writer:break
                if not b:break
                kind=chr(b[0])
                if kind=='P' and len(b)==2:p.seen(b[1]);p.frame(b'P');await asyncio.wait_for(writer.drain(),10);continue
                if kind=='Z':s.forget(p);break
                if len(b)<2:break
                left-=1
                if s.trouble and not left:s.say('Störung: Verbindung getrennt');break     # vor der Bestätigung
                if b[1]==p.got+1&255:p.got=b[1];p.last=time.monotonic();p.do(kind,b[2:])
                p.frame(b'A',p.got)
                await asyncio.wait_for(writer.drain(),10)
        except (asyncio.IncompleteReadError,ConnectionError,asyncio.TimeoutError):pass
        finally:
            if p:
                if p.writer is writer:s.say(p.name,'nicht mehr verbunden')
                p.detach(writer)
            writer.close();asyncio.get_running_loop().call_later(5,writer.transport.abort)    # auch wenn niemand liest
    # ------------------------------------------------------------ Webseite
    async def web(s,reader,writer):
        async def answer(code,body=b'',kind='application/json'):
            if not isinstance(body,bytes):body=json.dumps(body).encode()
            writer.write(f'HTTP/1.1 {code}\r\nContent-Type: {kind}; charset=utf-8\r\nContent-Length: {len(body)}\r\nCache-Control: no-store\r\n'
                "X-Content-Type-Options: nosniff\r\nX-Frame-Options: DENY\r\nReferrer-Policy: no-referrer\r\nContent-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'\r\n"
                'Connection: close\r\n\r\n'.encode()+body)
            await writer.drain()
        try:
            head=(await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'),5)).decode('latin1').split('\r\n')
            method,path,_=head[0].split(' ');h={k.lower():v.strip() for k,_,v in (l.partition(':') for l in head[1:] if l)}
            at=writer.get_extra_info('sockname');port=at[1] if isinstance(at,tuple) else WEB;hosts=(f'127.0.0.1:{port}',f'localhost:{port}')
            if h.get('host') not in hosts or h.get('origin','http://'+h['host']) not in ['http://'+x for x in hosts]:return await answer('403 Forbidden')
            pages={'/'+k.lower():m.PAGE for k,m in s.tables.items() if getattr(m,'PAGE',None)}
            if method=='GET' and (path=='/status' or path=='/' and not (HERE/'index.html').exists()):
                return await answer('200 OK',(HERE/'status.html').read_text(encoding='utf-8').replace('%TOKEN%',s.token).encode(),'text/html')
            if method=='GET' and (path=='/' or path in pages):
                text=(pages.get(path) or HERE/'index.html').read_text(encoding='utf-8').replace('%TOKEN%',s.token)
                if path=='/' and pages:text=text.replace('</main>','<p>Weitere Spiele: '+' · '.join(f'<a style="color:inherit" href="{x}">{x[1:].capitalize()}</a>' for x in pages)+'</p></main>',1)
                if path=='/':text=text.replace('</main>','<p><a style="color:inherit" href="/status">Wer spielt gerade?</a></p></main>',1)
                return await answer('200 OK',text.encode(),'text/html')
            if method!='POST' or not hmac.compare_digest(h.get('x-token','').encode(),s.token.encode()):return await answer('403 Forbidden')
            n=int(h.get('content-length','0'))
            if not 0<n<=1000:return await answer('413 Too Large')
            q=json.loads(await asyncio.wait_for(reader.readexactly(n),5))
            if path=='/state':return await answer('200 OK',s.state())
            if path=='/kick':return await answer('200 OK' if s.kick(q['nr']) else '410 Gone',{})
            if path=='/open':
                if sum(not getattr(p,'guest',None) for p in s.players)>=SESSIONS:return await answer('503 Busy',{})
                p=Page(s,q['name'],str(q['game']).upper());s.players.append(p);s.say(p.name,'auf der Webseite')
                return await answer('200 OK',{'id':p.id,'name':p.name})
            p=next((x for x in s.players if isinstance(x,Page) and hmac.compare_digest(x.id.encode(),str(q.get('id')).encode())),None)
            if not p:return await answer('410 Gone',{})
            if path=='/poll':return await answer('200 OK',await p.poll(max(0,int(q['n']))))
            if path=='/do':
                kind=q['kind'];data=q.get('data','')
                data=bytes(data) if isinstance(data,list) else plain(data).encode()
                if kind=='J':data=bytes([int(q['size'])])+data
                if kind in ('H','K'):data=bytes([int(q['size'])])+data[:12].ljust(12)+plain(q.get('passwort','')).encode()
                if kind=='Z':s.forget(p)
                else:p.do(kind,data)
                return await answer('200 OK',{})
            await answer('404 Not Found',{})
        except (ValueError,KeyError,TypeError,json.JSONDecodeError):
            try:await answer('400 Bad Request',{})
            except ConnectionError:pass
        except (asyncio.IncompleteReadError,asyncio.LimitOverrunError,ConnectionError,asyncio.TimeoutError):pass
        finally:writer.close()

async def serve(hub,bind,port,web,guest=None,file=None):
    a=await asyncio.start_server(hub.c128_,bind,port,limit=1024)
    if file:b=await asyncio.start_unix_server(hub.web,file,limit=16384);os.chmod(file,0o666);where=f'über {file}'
    else:b=await asyncio.start_server(hub.web,'127.0.0.1',web,limit=16384);where=f'http://127.0.0.1:{b.sockets[0].getsockname()[1]}/'
    print(f'GAME128 {bind}:{a.sockets[0].getsockname()[1]}  Webseite {where}',flush=True)
    if guest:
        g=socket.create_server(guest,backlog=16);g.setblocking(False);keep=asyncio.create_task(hub.door(g))
        print(f'Gästeport {guest[0]}:{guest[1]}, nur diesen im Router freigeben.',
            'Nur verschlüsselt.' if hub.strict else 'Verschlüsselt, ältere ESP32 auch ohne.' if hub.tls else 'Offen für alle und nicht verschlüsselt.',flush=True)
    async with a,b:await hub.clock()
def main():
    p=argparse.ArgumentParser(description='Spielserver für GAME128')
    p.add_argument('--bind',default='127.0.0.1',help='private Adresse des Mac im Heimnetz')
    p.add_argument('--c128',action='append',default=[],help='Adresse des ESP32, mehrfach möglich')
    p.add_argument('--port',type=int,default=PORT);p.add_argument('--web',type=int,default=WEB)
    p.add_argument('--web-datei',metavar='PFAD',help='Webseite über eine Socket-Datei statt über einen Port, für tor.py auf dem Pi');p.add_argument('--stoeren',type=int,default=0,metavar='N',help='trennt den C128 nach je N Nachrichten (Test der Wiederverbindung)')
    p.add_argument('--gast',type=int,metavar='PORT',help='eigener Port für Mitspieler aus dem Internet, ohne Angabe gibt es keinen')
    p.add_argument('--gast-bind',metavar='ADRESSE',help='Adresse dafür, sonst wie --bind. 127.0.0.1 für einen Tunnel auf diesem Rechner')
    p.add_argument('--gast-code',metavar='CODE',default='',help='Einladung aus 12 bis 16 zufälligen Buchstaben und Ziffern, die Gäste eingeben müssen. Sie ist auch der Schlüssel. neu würfelt eine')
    p.add_argument('--gaeste',type=int,default=GUESTS,metavar='N',help=f'so viele Gäste gleichzeitig, 1 bis 64, sonst {GUESTS}')
    p.add_argument('--gast-spiele',metavar='A,B',help='Gäste nur in diesen Spielen, zum Beispiel VIER,OKEY. eigene: nur eingerichtete')
    p.add_argument('--gast-sicher',action='store_true',help='Gäste nur verschlüsselt, sie brauchen dann ESP32-Firmware 1.8')
    a=p.parse_args()
    home=[ipaddress.ip_network(x) for x in ('127.0.0.0/8','10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')]
    for x in (a.bind,*a.c128):
        try:ok=any(ipaddress.IPv4Address(x) in n for n in home)
        except ValueError:ok=False
        if not ok:p.error(f'{x}: nur Adressen im Heimnetz')
    if not a.bind.startswith('127.') and not a.c128:p.error('--c128 mit der Adresse des ESP32 angeben, sonst darf niemand spielen')
    if (a.gast_bind or a.gast_code) and not a.gast:p.error('--gast-bind und --gast-code nur zusammen mit --gast')
    a.gast_code=a.gast_code.upper()
    if a.gast_sicher and not a.gast_code:p.error('--gast-sicher braucht --gast-code')
    if a.gast_code=='NEU':a.gast_code=''.join(secrets.choice('ABCDEFGHJKMNPQRSTUVWXYZ23456789') for _ in range(12));print('Einladung',a.gast_code,flush=True)
    if a.gast_code and not (12<=len(a.gast_code)<=16 and a.gast_code.isascii() and a.gast_code.isalnum()):p.error('--gast-code: 12 bis 16 Buchstaben oder Ziffern, oder neu')
    if a.gast is not None and (not 1024<=a.gast<=65535 or a.gast in (a.port,a.web)):p.error('--gast: ein eigener Port zwischen 1024 und 65535')
    if a.gast_bind:
        try:ipaddress.IPv4Address(a.gast_bind)
        except ValueError:p.error('--gast-bind: eine IPv4-Adresse')
    if not 1<=a.gaeste<=64:p.error('--gaeste: 1 bis 64')
    if a.gast_spiele is not None and not a.gast:p.error('--gast-spiele nur zusammen mit --gast')
    try:hub=Hub(a.c128 or ['127.0.0.1'],a.stoeren,tables=load(HERE/'spiele'));hub.invite(a.gast_code,a.gast_sicher);hub.guests=a.gaeste;hub.only=None if a.gast_spiele is None else {*hub.tables,*BOTS} if a.gast_spiele=='eigene' else {x.strip().upper() for x in a.gast_spiele.split(',')};asyncio.run(serve(hub,a.bind,a.port,a.web,(a.gast_bind or a.bind,a.gast) if a.gast else None,a.web_datei))
    except KeyboardInterrupt:pass
if __name__=='__main__':main()
