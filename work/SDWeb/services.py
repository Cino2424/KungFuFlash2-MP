"""Dienste neben der Weboberfläche: Netzlaufwerk (Net128) und Spielserver (Game128).

Sie starten nur auf Klick. Beide öffnen einen Port im Heimnetz, den sie selbst auf die Adresse des
ESP32 beschränken. Beenden lässt sich nur, was von hier gestartet wurde. Das bleibt auch nach einem
Neustart von sdweb.py so: Die erste Zeile im Protokoll merkt sich den Prozess."""
import json, os, signal, socket, subprocess, sys, threading, time
from cards import HERE, CardError

sys.path.insert(0,str(HERE.parent/'Konfig128'))
import konfig, plattform
DETACH='C128_STARTER' not in os.environ     # Dienste/c128.py beendet am Ende auch, was von hier gestartet wurde
def address(esp):
    """Adresse dieses Rechners in dem Netz, in dem der ESP32 steht. Gesendet wird dafür nichts."""
    ip=konfig.own(esp)
    if not ip:raise CardError('Dieser Rechner ist gerade nicht im Heimnetz')
    return ip
def taken(port,ip):
    """Lauscht dort schon jemand? Ohne Verbindung, die Dienste würden sie als fremd melden."""
    for host in ('',ip):        # wer auf allen Adressen lauscht, blockiert nur ''
        with socket.socket() as s:
            plattform.share(s)
            try:s.bind((host,port))
            except OSError:return True
    return False
def born(pid):
    """Startzeit und Aufruf eines Prozesses, leer, wenn es ihn nicht gibt. Nummern werden neu vergeben."""
    t=subprocess.run(['ps','-o','stat=,lstart=,command=','-p',str(pid)],capture_output=True,text=True,env={**os.environ,'LC_ALL':'C'}).stdout.strip()
    stat,_,rest=t.partition(' ');return '' if stat[:1]=='Z' else rest.strip()

class Service:
    def __init__(self,id,label,script,port,args,ready,folder=HERE,esp='',**more):
        self.id=id;self.label=label;self.script=script;self.port=port;self.args=args;self.ready=ready
        self.log=folder/f'{id}.log';self.esp=esp;self.more=more;self.proc=None;self.lock=threading.Lock()
    def mine(self):
        """Prozessnummer, wenn der laufende Dienst von hier stammt."""
        if self.proc:self.proc.poll()           # räumt einen beendeten auf
        if plattform.WINDOWS:return self.proc.pid if self.proc and self.proc.returncode is None else None       # kennt kein ps
        try:
            with self.log.open() as f:pid,mark=json.loads(f.readline())
        except (OSError,ValueError,TypeError):return None
        return pid if type(pid) is int and mark and born(pid)==mark else None
    def state(self):
        own=bool(self.mine())
        if not own:
            try:ip=address(self.esp)
            except CardError:ip='127.0.0.1'
        return dict(id=self.id,label=self.label,own=own,running=own or taken(self.port,ip),**self.more)
    def start(self):
        with self.lock:
            if not self.esp:raise CardError('ESP fehlt in C128.TXT, siehe work/Konfig128/README.md')
            ip=address(self.esp)
            if self.mine() or taken(self.port,ip):return
            if not self.script.exists():raise CardError(f'{self.script.name} fehlt')
            with self.log.open('w') as out:
                out.write(' '*400+'\n');out.flush()
                # eigene Sitzung: läuft weiter, wenn sdweb.py endet
                self.proc=subprocess.Popen([sys.executable,'-u',self.script.name,*self.args(ip,self.esp)],cwd=self.script.parent,
                    stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,start_new_session=DETACH)
            end=time.monotonic()+8;ok=False
            while self.proc.poll() is None and time.monotonic()<end and not ok:
                time.sleep(.05);ok=self.ready in self.log.read_text(errors='replace')
            if ok:
                # Erst jetzt steht der endgültige Aufruf fest, Python startet sich auf dem Mac selbst neu.
                mark=json.dumps([self.proc.pid,born(self.proc.pid)])
                if len(mark)<=400:
                    with self.log.open('r+') as f:f.write(mark)
                    return
            if self.proc.poll() is None:self.proc.terminate();self.proc.wait(5)
            last=(self.log.read_text(errors='replace').strip().splitlines() or ['keine Meldung'])[-1]
            raise CardError(f'{self.label} ließ sich nicht starten: {last}')
    def stop(self):
        with self.lock:
            pid=self.mine()
            if not pid:raise CardError(f'{self.label} wurde nicht von hier gestartet und läuft weiter')
            if plattform.WINDOWS:self.proc.terminate();self.proc.wait(5);return
            for sig,wait in ((signal.SIGTERM,5),(signal.SIGKILL,2)):
                try:os.kill(pid,sig)
                except ProcessLookupError:return
                end=time.monotonic()+wait
                while time.monotonic()<end:
                    if not self.mine():return
                    time.sleep(.05)
            raise CardError(f'{self.label} lässt sich nicht beenden')

def services():
    work=HERE.parent;c=konfig.load();esp=c.get('esp','');port=c.get('port',konfig.PORT)
    return {s.id:s for s in (
        Service('netz','Netzlaufwerk 11',work/'Net128/netz.py',port+1,lambda ip,esp:['--mac',ip,'--esp',esp,'--port',str(port+1)],'auf Port',esp=esp,
            program='/C128/NETZ128.prg'),
        Service('spiel','Spielserver',work/'Game128/server/spiel.py',port+2,lambda ip,esp:['--bind',ip,'--c128',esp,'--port',str(port+2)],'GAME128 ',esp=esp,
            program='/C128/VIER128.prg',page='http://127.0.0.1:8088/')) if s.script.is_file()}       # die Spiele dürfen fehlen
