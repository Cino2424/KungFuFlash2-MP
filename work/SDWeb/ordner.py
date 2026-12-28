"""Der Ordner des Netzlaufwerks 11 (Net128/netz.py) als Laufwerk im Dateimanager.

Er liegt auf dem Rechner, auf dem sdweb.py läuft, der C128 ist dafür nicht nötig. Wo, sagt die
Umgebungsvariable C128_NETZ, sonst ~/C128-Netz wie bei netz.py. Gelöschtes und Ersetztes landet
wie dort im Unterordner .geloescht."""
import functools, os, secrets, shutil, time, unicodedata
from pathlib import Path
from cards import MIB, CardError, crc_file
import plattform

HIDDEN='.geloescht'
def folder():
    """Der eingestellte Ordner. Ohne Einstellung nur, wenn es ihn schon gibt."""
    if name:=os.environ.get('C128_NETZ'):return Path(name)
    p=Path.home()/'C128-Netz';return p if p.is_dir() else None
def plain(f):
    @functools.wraps(f)
    def g(*a,**k):
        try:return f(*a,**k)
        except FileNotFoundError as e:raise CardError('Das gibt es im Ordner nicht mehr, bitte neu laden') from e
        except OSError as e:raise CardError(f'Zugriff auf den Ordner gescheitert: {e.strerror or e}') from e
    return g

class Ordner:
    limit=256*MIB
    label='Laufwerk 11 (Netz)'
    caps=['write','read','mkdir','delete','rename','move','copy','space']
    manager=True                # auflisten geht auch, während ein Auftrag läuft
    def __init__(self,root):self.root=Path(root).absolute()
    # --- Pfade
    def ready(self):
        """Fehlt die externe Platte, darf nichts unbemerkt auf der Speicherkarte landen."""
        outer=self.root.parts[1:2]
        if outer and outer[0] in('media','mnt','Volumes') and not any(p.is_mount() for p in (self.root,*self.root.parents[:-1])) or not self.root.is_dir():
            raise CardError('Die Festplatte mit dem Ordner für Laufwerk 11 ist gerade nicht da')
        return self.root.resolve()
    def parts(self,path):
        if not path.startswith('/'):raise CardError('Pfad muss mit / beginnen')
        out=[p for p in path.split('/') if p]
        for p in out:
            if p[0]=='.' or p!=p.strip() or any(ord(c)<32 or ord(c)==127 for c in p) or len(p.encode())>200 or plattform.name(p)!=p:raise CardError(f'„{p}“ ist als Name hier nicht möglich')
        return out
    def find(self,where,name):
        """Wie auf dem C128 ohne Unterschied zwischen groß und klein. Macs schreiben Umlaute anders."""
        key=lambda s:unicodedata.normalize('NFC',s).casefold()
        hits=[p for p in where.iterdir() if key(p.name)==key(name)]
        return next((p for p in hits if p.name==name),hits[0] if hits else None)
    def inside(self,p,root):
        try:return p.resolve(strict=True).is_relative_to(root)
        except (OSError,RuntimeError):return False
    def existing(self,path):
        root=here=self.ready()
        for part in self.parts(path):
            here=self.find(here,part)
            if not here or not self.inside(here,root):raise CardError('Das gibt es im Ordner nicht mehr, bitte neu laden')
        return here
    def target(self,path):
        """Ordner und Name für etwas Neues, dazu, was dort schon so heißt."""
        parts=self.parts(path)
        if not parts:raise CardError('Name fehlt')
        where=self.existing('/'+'/'.join(parts[:-1]))
        if not where.is_dir():raise CardError('Den Zielordner gibt es nicht')
        return where,parts[-1],self.find(where,parts[-1])
    def item(self,path,item):
        p=self.existing(path)
        if p==self.root.resolve():raise CardError('Das ist das Laufwerk selbst')
        if p.is_dir()!=item['folder'] or not item['folder'] and p.stat().st_size!=item['size']:raise CardError('Hat sich seit der Anzeige geändert, bitte neu laden')
        return p
    def retire(self,p):
        bin_=self.ready()/HIDDEN;bin_.mkdir(exist_ok=True);i=1;stamp=time.strftime('%Y%m%d-%H%M%S');t=bin_/f'{stamp}-{p.name}'
        while t.exists():i+=1;t=bin_/f'{stamp}-{i}-{p.name}'
        p.rename(t)
    # --- Laufwerk
    def checkname(self,path):self.parts(path)
    def refresh(self):pass
    @plain
    def space(self):d=shutil.disk_usage(self.ready());return dict(free=d.free,total=d.total)
    @plain
    def list(self,path):
        where=self.existing(path);root=self.ready();out=[]
        for p in where.iterdir():
            if p.name.startswith('.') or not self.inside(p,root):continue
            s=p.stat();out.append(dict(name=p.name,folder=p.is_dir(),size=0 if p.is_dir() else s.st_size,date=int(s.st_mtime)))
        return out
    @plain
    def mkdir(self,path):
        where,name,old=self.target(path)
        if old:raise CardError('Den Namen gibt es dort schon')
        (where/name).mkdir()
    @plain
    def delete(self,path,item):
        p=self.item(path,item)
        if not item['folder']:return self.retire(p)
        try:p.rmdir()
        except OSError as e:raise CardError('Der Ordner lässt sich nicht löschen, vielleicht liegen versteckte Dateien darin') from e
    @plain
    def rename(self,old,new,item):
        p=self.item(old,item);where,name,there=self.target(new)
        if there and not there.samefile(p):raise CardError('Den Namen gibt es dort schon')
        if item['folder'] and where.resolve().is_relative_to(p.resolve()):raise CardError('Ein Ordner passt nicht in sich selbst')
        p.rename(where/name)
    @plain
    def read(self,path,item,out,report):
        with self.item(path,item).open('rb') as f:self.pump(f,out,'lesen',report)
    @staticmethod
    def pump(f,out,phase,report):
        n=0
        while b:=f.read(MIB):report(phase,n);out.write(b);n+=len(b)
        report(phase,n)
    @plain
    def upload(self,path,f,size,overwrite,report,date=None):
        where,name,old=self.target(path)
        if old and (old.is_dir() or not overwrite):raise CardError('Den Namen gibt es dort schon')
        t=where/f'.sdweb-{secrets.token_hex(6)}'
        try:
            f.seek(0)
            with t.open('xb') as out:self.pump(f,out,'schreiben',report);out.flush();os.fsync(out.fileno())
            report('zurücklesen',size)
            with t.open('rb') as back:
                if t.stat().st_size!=size or crc_file(back)!=crc_file(f):raise CardError('Die geschriebene Datei weicht ab')
            if date:os.utime(t,(date,date))
            if old:self.retire(old)
            t.rename(where/name)
        finally:t.unlink(missing_ok=True)
    @plain
    def copy(self,old,new,item,overwrite,report):
        p=self.item(old,item)
        with p.open('rb') as f:self.upload(new,f,item['size'],overwrite,report,item.get('date'))
