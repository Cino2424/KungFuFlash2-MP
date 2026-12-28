"""Webseite zum Schreiben auf die SD-Karte des KFF2.

    python3 sdweb.py        danach http://127.0.0.1:8087/ öffnen

USB   KFF2 per Kabel am Mac, das KFF2-Menü muss offen sein.
WLAN  Über den Dienst remote.py aus Remote128, ab Firmware 2.T5. Löschen ab 2.T6.
"""
import collections, json, re, secrets, shutil, socket, subprocess, sys, tempfile, threading, time, unicodedata, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote
from cards import *
import plattform
from iec import Iec
from console import Console
from services import DETACH, services
from ordner import Ordner, folder

PORT=8087
PAGE='index.html'

# ----------------------------------------------------------------- Empfänger
class Receiver:
    """Der Dienst remote.py serve auf diesem Rechner. Läuft schon einer, wird er mitbenutzt."""
    def __init__(self,wlan,script=HERE.parent/'Remote128/remote.py',log=HERE/'remote.log'):
        self.wlan=wlan;self.script=script;self.log=log;self.lock=threading.Lock();self.proc=None
    def running(self):
        if self.proc:self.proc.poll()
        try:
            plattform.connect(self.wlan.control,3).close();return True
        except OSError:return False
    def state(self,busy=False):
        if not self.running():return dict(running=False,c128=False)
        if busy:return dict(running=True,c128=None)     # die Übertragung nicht bremsen
        try:self.wlan.remote('status');return dict(running=True,c128=True)
        except CardError:return dict(running=True,c128=False)
    def start(self):
        with self.lock:
            if self.running():return
            with self.log.open('wb') as out:
                # eigene Sitzung: läuft weiter, wenn sdweb.py endet
                self.proc=subprocess.Popen([sys.executable,'-u',self.script.name,'serve'],cwd=self.script.parent,
                    stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,start_new_session=DETACH)
            end=time.monotonic()+8
            while self.proc.poll() is None and time.monotonic()<end:
                # Die Zeile kommt erst, wenn auch der Netzwerkport offen ist.
                if b'wartet auf' in self.log.read_bytes() and self.running():return
                time.sleep(.1)
            if self.proc.poll() is None:self.proc.terminate()
            last=(self.log.read_text(errors='replace').strip().splitlines() or ['keine Meldung'])[-1]
            raise CardError('Der Empfänger ließ sich nicht starten: '+last)

# ------------------------------------------------------------------ Aufträge
def inside(path,folder):return path.casefold()==folder.casefold() or path.casefold().startswith(folder.rstrip('/').casefold()+'/')
def files(card,path,item):
    """Eine Datei oder alles in einem Ordner: (Pfad, Eintrag), Ordner vor ihrem Inhalt."""
    yield path,item
    if item['folder']:
        for e in card.list(path):yield from files(card,join(path,e['name']),e)

class Jobs:
    """Eine Warteschlange für alles, was die Karten verändert oder lange dauert."""
    KEEP=100
    def __init__(self,cards):
        self.cards=cards;self.jobs=[];self.wake=threading.Condition();self.next=1
        threading.Thread(target=self.run,daemon=True).start()
    def add(self,kind,title,work,vias,size=0,file=None,**extra):
        """work(job, report) läuft im Hintergrund. file wird geschlossen, sobald der Auftrag verschwindet."""
        with self.wake:
            old=[j for j in self.jobs if j['end']]
            if len(self.jobs)>=self.KEEP+50 and not old:raise CardError('Zu viele Aufträge')
            for j in old[:max(0,len(self.jobs)-self.KEEP)]:self.drop(j)
            j=dict(id=self.next,kind=kind,title=title,vias=vias,size=size,done=0,phase='wartet',error=None,start=None,end=None,
                   work=work,file=file,cancel=False,**extra)
            self.next+=1;self.jobs.append(j);self.wake.notify_all();return j['id']
    def drop(self,j):
        self.jobs.remove(j)
        if j['file']:j['file'].close()
    def find(self,number):return next((j for j in self.jobs if j['id']==number),None)
    def cancel(self,number):
        with self.wake:
            j=self.find(number)
            if j and not j['end']:j['cancel']=True;self.wake.notify_all()
    def retry(self,number):
        with self.wake:
            j=self.find(number)
            if j and j['error']:
                j.update(done=0,phase='wartet',error=None,start=None,end=None,cancel=False)
                self.jobs.remove(j);self.jobs.append(j);self.wake.notify_all()
    def clear(self):
        with self.wake:
            for j in [j for j in self.jobs if j['end']]:self.drop(j)
    def busy(self,via):
        with self.wake:return any(via in j['vias'] and not j['end'] for j in self.jobs)
    def running(self,via):
        with self.wake:return any(via in j['vias'] and j['start'] and not j['end'] for j in self.jobs)
    def view(self):
        with self.wake:return [{k:v for k,v in j.items() if k not in ('file','cancel','work')} for j in self.jobs]
    def run(self):
        while True:
            with self.wake:
                while not (j:=next((j for j in self.jobs if not j['end']),None)):self.wake.wait()
                j['start']=time.time()
            def report(phase,n=0,size=None,j=j):
                if j['cancel']:raise Cancelled('Abgebrochen')
                if phase!=j['phase']:j['since']=time.time()
                j['phase'],j['done']=phase,n
                if size is not None:j['size']=size
            try:
                report('beginnt');j['work'](j,report);error=None
            except Exception as e:error=str(e) or type(e).__name__
            with self.wake:
                j['error']=error;j['phase']='Fehler' if error else 'fertig'
                if not error:j['done']=j['size']
                j['end']=time.time()
                last=[v for v in j['vias'] if not any(v in k['vias'] and not k['end'] for k in self.jobs)]
            print(time.strftime('%H:%M:%S'),j['kind'],j['title'],error or 'fertig',flush=True)
            for v in last:
                try:self.cards[v].refresh()     # das KFF2-Menü zeigt die neuen Dateien
                except Exception:pass

class Files:
    """Vorgänge des Dateimanagers. Jeder wird ein Auftrag."""
    def __init__(self,cards,jobs):self.cards=cards;self.jobs=jobs
    def ensure(self,card,path,known):
        """Legt fehlende Ordner für hochgeladene Ordner an."""
        parts=[p for p in path.split('/') if p]
        for i in range(1,len(parts)+1):
            p='/'+'/'.join(parts[:i])
            if p.casefold() in known:continue
            up='/'+'/'.join(parts[:i-1])
            e=next((e for e in card.list(up) if e['name'].casefold()==parts[i-1].casefold()),None)
            if e and not e['folder']:raise CardError(f'„{parts[i-1]}“ ist dort eine Datei')
            if not e:card.mkdir(p)
            known.add(p.casefold())
    def upload(self,via,path,f,size,overwrite,date,parents):
        card=self.cards[via]
        def work(j,report):
            if parents:self.ensure(card,path.rpartition('/')[0],set())
            card.upload(path,f,size,overwrite,report,date)
        return self.jobs.add('hochladen',path,work,[via],size,f,to=path.rpartition('/')[0] or '/')
    def title(self,items):return items[0]['path'].rpartition('/')[2]+(f' und {len(items)-1} weitere' if len(items)>1 else '')
    def mkdir(self,via,path):
        card=self.cards[via];return self.jobs.add('Ordner anlegen',path,lambda j,report:card.mkdir(path),[via])
    def rename(self,via,item,new):
        card=self.cards[via];return self.jobs.add('umbenennen',f"{item['path']} → {new.rpartition('/')[2]}",lambda j,report:card.rename(item['path'],new,item),[via])
    def delete(self,via,items):
        card=self.cards[via]
        def work(j,report):
            n=0
            def one(path,item):
                nonlocal n
                if item['folder']:
                    for e in card.list(path):one(join(path,e['name']),e)
                report(f'{n} gelöscht, {path}');card.delete(path,item);n+=1
            while items:
                one(items[0]['path'],items[0]);items.pop(0)     # ein neuer Versuch macht dahinter weiter
        return self.jobs.add('löschen',self.title(items),work,[via])
    def transfer(self,via,items,to,folder,move):
        """Kopieren oder Verschieben, auch zwischen den Laufwerken. Jeder Eintrag bringt seinen neuen Namen mit."""
        a,b=self.cards[via],self.cards[to]
        for i in items:
            if via==to and i['folder'] and inside(folder,i['path']):raise CardError('Ein Ordner passt nicht in sich selbst')
            if via==to and join(folder,i['to']).casefold()==i['path'].casefold():raise CardError('Quelle und Ziel sind gleich')
        def work(j,report):
            while items:
                i=items[0];new=join(folder,i['to'])
                if move and via==to and 'move' in a.caps and not i.get('replace'):
                    report('verschieben');a.rename(i['path'],new,i);items.pop(0);continue
                report('auflisten')
                if i['folder'] and not i.get('begun'):
                    # Nie in einen vorhandenen Ordner mischen. Nach einem Abbruch ist es der eigene.
                    if any(e['name'].casefold()==i['to'].casefold() for e in b.list(folder)):raise CardError(f"„{i['to']}“ gibt es dort schon")
                    i['begun']=True
                todo=list(files(a,i['path'],i))
                total=sum(e['size'] for _,e in todo if not e['folder']);before=0
                for path,e in todo:
                    target=new+path[len(i['path']):]
                    def step(phase,n,name=path.rpartition('/')[2]):report(f'{phase}, {name}',before+n,total)
                    if e['folder']:
                        step('Ordner anlegen',0)
                        self.ensure(b,target,set());continue
                    replace=bool(i.get('replace')) or i['folder']
                    if via==to and 'copy' in a.caps:a.copy(path,target,e,replace,step)
                    else:
                        with tempfile.TemporaryFile() as t:
                            a.read(path,e,t,step);t.seek(0,2)
                            b.upload(target,t,t.tell(),replace,step,e.get('date'))
                    before+=e['size']
                if move:
                    # Erst wenn alles geprüft am Ziel liegt, verschwindet die Quelle.
                    for path,e in reversed(todo):report('Quelle löschen',total,total);a.delete(path,e)
                items.pop(0)
        return self.jobs.add('verschieben' if move else 'kopieren',self.title(items),work,sorted({via,to}),to=folder)
    def fetch(self,via,items):
        """Eine Datei, sonst ein ZIP. Die Seite holt das Ergebnis danach unter /file ab."""
        card=self.cards[via];plain=len(items)==1 and not items[0]['folder']
        name=items[0]['path'].rpartition('/')[2] if plain else (items[0]['path'].rpartition('/')[2] if len(items)==1 else 'KFF2-Dateien')+'.zip'
        f=tempfile.TemporaryFile()
        def work(j,report):
            f.seek(0);f.truncate()
            if plain:card.read(items[0]['path'],items[0],f,report);return
            report('auflisten');todo=[]
            for i in items:
                cut=len(i['path'].rpartition('/')[0])+1
                todo+=[(p[cut:],p,e) for p,e in files(card,i['path'],i)]
            total=sum(e['size'] for _,_,e in todo if not e['folder']);before=0;report('lesen',0,total)
            with zipfile.ZipFile(f,'w',zipfile.ZIP_DEFLATED) as z:
                for short,p,e in todo:
                    when=time.localtime(e.get('date') or time.time())[:6]
                    info=zipfile.ZipInfo(short+('/' if e['folder'] else ''),when);info.compress_type=zipfile.ZIP_DEFLATED
                    if e['folder']:z.writestr(info,b'');continue
                    with tempfile.TemporaryFile() as t:
                        card.read(p,e,t,lambda phase,n:report(f'{phase}, {short}',before+n,total));t.seek(0)
                        with z.open(info,'w') as o:shutil.copyfileobj(t,o)
                    before+=e['size']
        return self.jobs.add('herunterladen',name,work,[via],items[0]['size'] if plain else 0,f,result=name)
    def start(self,via,path):
        card=self.cards[via]
        if not hasattr(card,'launch'):raise CardError('Starten geht nur von der KFF2-Karte')
        def work(j,report):
            report('starten');self.launch(card,path)
        return self.jobs.add('starten',path,work,[via])
    def launch(self,card,path):
        """C128-Programme und Disketten damit ohne Neustart, alles andere wie im KFF2-Menü im C64-Modus."""
        if card.native(path):self.native(path);return True
        card.launch(path);return False
    def native(self,path):
        """Im C128-Modus, ohne Neustart. Der Ordner zeigt, ob das Laufwerk des KFF2 den Namen eindeutig findet."""
        files=[]
        if path[-4:].upper() not in('.D64','.D71','.D81'):
            try:files=[e['name'] for e in self.cards['wlan'].list(path.rpartition('/')[0] or '/') if not e['folder']]
            except CardError:pass       # dann ohne Laufwerk, der Start selbst meldet, was fehlt
        return self.console.start(path,files)

class Page(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.0'
    timeout=60
    def log_message(self,*a):pass
    @property
    def hosts(self):p=self.server.server_address[1];return (f'127.0.0.1:{p}',f'localhost:{p}')
    def head(self,size,kind):
        self.send_response(200 if self.code is None else self.code)
        for k,v in {'Content-Type':kind,'Content-Length':str(size),'Cache-Control':'no-store','X-Frame-Options':'DENY',
                    'X-Content-Type-Options':'nosniff',
                    'Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'"}.items():
            self.send_header(k,v)
        self.end_headers()
    code=None
    def reply(self,value,code=200,kind='application/json'):
        data=value if isinstance(value,bytes) else json.dumps(value).encode()
        self.code=code;self.head(len(data),kind);self.wfile.write(data)
    def do_GET(self):
        if self.headers.get('Host') not in self.hosts:return self.send_error(403)
        if self.path=='/':
            return self.reply((HERE/PAGE).read_bytes().replace(b'__TOKEN__',self.server.token.encode()),kind='text/html; charset=utf-8')
        if self.headers.get('X-Token')!=self.server.token:return self.send_error(404)
        if self.path=='/state':
            jobs=self.server.jobs
            return self.reply(dict(jobs=jobs.view(),drives=[dict(id=k,label=c.label,caps=c.caps,limit=c.limit) for k,c in jobs.cards.items()]))
        if m:=re.fullmatch(r'/screen/([0-9a-f]{8})?',self.path):return self.reply(self.server.console.screen(m[1] or ''))
        if m:=re.fullmatch(r'/file/(\d{1,9})',self.path):
            jobs=self.server.jobs
            with jobs.wake:
                j=jobs.find(int(m[1]))
                if not j or not j.get('result') or not j['end'] or j['error']:return self.send_error(404)
                f=tempfile.TemporaryFile();j['file'].seek(0);shutil.copyfileobj(j['file'],f)
            with f:
                size=f.tell();f.seek(0);self.head(size,'application/octet-stream');shutil.copyfileobj(f,self.wfile)
            return
        self.send_error(404)
    def do_POST(self):
        host=self.headers.get('Host')
        if host not in self.hosts or self.headers.get('Origin')!='http://'+host or not secrets.compare_digest(self.headers.get('X-Token') or '',self.server.token):
            return self.send_error(403)
        size=self.headers.get('Content-Length','')
        if not re.fullmatch(r'\d{1,10}',size):return self.send_error(411)
        size=int(size)
        try:
            if self.path=='/upload':return self.upload(size)
            if size>MIB:return self.send_error(413)
            self.reply(self.act(self.path,json.loads(self.rfile.read(size))))
        except CardError as e:self.reply(dict(error=str(e)),409)
        except (KeyError,TypeError,ValueError,AttributeError):self.send_error(400)
    def act(self,path,q):
        jobs=self.server.jobs;do=self.server.files
        if path=='/remote':
            if q.get('start') is True:self.server.receiver.start()
            return self.server.receiver.state(jobs.running('wlan') or jobs.running('u9'))
        if path=='/c128':return self.steer(q)
        if path=='/services':
            all_=self.server.services
            if 'op' in q:
                if q['op'] not in ('start','stop'):raise ValueError
                getattr(all_[q['id']],q['op'])()
            return dict(services=[s.state() for s in all_.values()])
        if path=='/cancel':jobs.cancel(int(q['id']));return {}
        if path=='/retry':jobs.retry(int(q['id']));return {}
        if path=='/clear':jobs.clear();return {}
        via=q['via'];card=jobs.cards[via]
        if path=='/list':
            # Das KFF2 mit 2.T6 kann nebenbei auflisten, alle anderen haben währenddessen zu tun.
            if jobs.running(via) and not getattr(card,'manager',False):raise CardError('Hier läuft gerade ein Auftrag. Der Ordner erscheint danach')
            out=card.list(q['path']);space=None
            if q.get('space') and not jobs.running(via):space=card.space()
            return dict(files=out,caps=card.caps,space=space)
        if path=='/kind':
            if jobs.running(via):raise CardError('Hier läuft gerade ein Auftrag. Starten geht danach')
            return dict(c128=hasattr(card,'native') and card.native(q['path']+''))
        if path!='/do':raise ValueError
        op=q['op']
        def item(i):
            if type(i['folder']) is not bool or type(i['size']) is not int or not 0<=i['size']<1<<32 or not isinstance(i['path'],str) or i['path'][:1]!='/' or i['path']=='/':raise ValueError
            out={k:i.get(k) for k in ('path','folder','size','date','type','to','replace')}
            if out['date'] is not None and type(out['date']) is not int:raise ValueError
            return out
        if op=='mkdir':number=do.mkdir(via,q['path']+'')
        elif op=='rename':
            i=item(q['item']);number=do.rename(via,i,join(i['path'].rpartition('/')[0],q['name']))
        elif op=='start':number=do.start(via,q['path']+'')
        else:
            items=[item(i) for i in q['items']]
            if not items:raise ValueError
            if op=='delete':number=do.delete(via,items)
            elif op=='get':number=do.fetch(via,items)
            elif op in ('copy','move'):
                if q['to'] not in jobs.cards or not q['folder'].startswith('/'):raise ValueError
                for i in items:join('/',i['to'])
                number=do.transfer(via,items,q['to'],q['folder'],op=='move')
            else:raise ValueError
        return dict(id=number)
    def steer(self,q):
        c=self.server.console;op=q['op']
        if op=='keys':return c.keys(q['text'])
        if op=='start':return self.server.files.native(q['path']+'')
        if op in('stop','refresh','status'):return getattr(c,op)()
        if op=='point':
            if type(q['on']) is not bool:raise ValueError
            return c.setpoint(q['addr'],q['on'])
        if op=='memory':return c.memory(q['addr'],q['bank'])
        if op=='write':return c.write(q['addr'],q['bank'],q['data'])
        return c.debug(op)
    def upload(self,size):
        via=self.headers.get('X-Via');path=unquote(self.headers.get('X-Path') or '');cards=self.server.jobs.cards
        if via not in cards or not path.startswith('/'):return self.send_error(400)
        date=self.headers.get('X-Date') or '';date=int(date) if re.fullmatch(r'\d{1,11}',date) else None
        folder,_,name=path.rpartition('/')
        path=unicodedata.normalize('NFC',join(folder,name));cards[via].checkname(path)
        if size>cards[via].limit:raise CardError(f'{cards[via].label}: höchstens {cards[via].limit//MIB} MB')
        f=tempfile.TemporaryFile()
        try:
            left=size
            while left:
                b=self.rfile.read(min(MIB,left))
                if not b:raise CardError('Übertragung abgebrochen')
                f.write(b);left-=len(b)
            number=self.server.files.upload(via,path,f,size,self.headers.get('X-Overwrite')=='1',date,self.headers.get('X-Parents')=='1')
        except BaseException:f.close();raise
        self.reply(dict(id=number))

class Web(ThreadingHTTPServer):
    allow_reuse_address=not plattform.WINDOWS       # dort teilten sich sonst zwei Programme den Port

def server(cards,port=PORT,receiver=None):
    s=Web(('127.0.0.1',port),Page);s.daemon_threads=True
    s.token=secrets.token_urlsafe(24);s.jobs=Jobs(cards);s.files=Files(cards,s.jobs)
    s.receiver=receiver or Receiver(cards['wlan']);s.console=s.files.console=Console(cards['wlan'].control);s.services=services();return s

if __name__=='__main__':
    if len(sys.argv)>1:sys.exit(__doc__)
    cards=dict(wlan=Wlan(),u9=Iec())
    if p:=folder():cards['netz']=Ordner(p)
    if sys.platform=='darwin':cards['usb']=Usb()
    s=server(cards)
    print(f'http://127.0.0.1:{PORT}/',flush=True)
    try:s.serve_forever()
    except KeyboardInterrupt:pass
