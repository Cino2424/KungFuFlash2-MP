#!/usr/bin/env python3
"""Die Dienste für den C128 einrichten, starten und beenden. Windows, macOS und Raspberry Pi.

    python3 c128.py                     Menü
    python3 c128.py einrichten          fragt nach der Adresse des ESP32 und legt C128.TXT an
    python3 c128.py start | stop | status | web
    python3 c128.py autostart an | aus  beim Anmelden von selbst starten (Windows und macOS)
    python3 c128.py spiel <Regeln.py>   Regeldatei für ein eigenes Spiel prüfen und in den Spielserver legen
    python3 c128.py oeffentlich an | aus   Spielserver für Mitspieler aus dem Internet, TCP 6434
    python3 c128.py entfernen           beenden und den Autostart entfernen, eigene Dateien bleiben

Ohne Fragen: einrichten ESP=<Adresse> ORDNER=<Pfad> SPIELSERVER=ja
Auf Windows und macOS laufen die Dienste unter dem angemeldeten Benutzer, ohne Administratorrechte.
Auf dem Raspberry Pi richtet ../Pi128/install.sh sie als Systemdienste ein und fragt dafür nach sudo."""
import ipaddress,json,os,plistlib,re,shutil,signal,subprocess,sys,threading,time,webbrowser
from pathlib import Path
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
sys.path.insert(0,str(BASE/'Konfig128'))
import konfig,plattform
WINDOWS,LINUX=plattform.WINDOWS,sys.platform=='linux'
CONTROL=Path.home()/'.c128-dienste.sock'
REMOTE=Path.home()/'.remote128.sock'
SETTINGS=HERE/'einstellungen.json'
LOGS=HERE/'protokolle'
PAGE='http://127.0.0.1:8087/'
AGENT=Path.home()/'Library/LaunchAgents/kff2mp.dienste.plist'
RUN=r'Software\Microsoft\Windows\CurrentVersion\Run';ENTRY='KFF2MP-Dienste'
RETRY,WATCH=5,30                # Sekunden bis zum neuen Versuch, zwischen zwei Blicken auf die eigene Adresse
HIDE=dict(creationflags=0x08000000) if WINDOWS else {}      # CREATE_NO_WINDOW
SERVER=BASE/'Game128/server/spiel.py'
class Problem(Exception):pass

# ------------------------------------------------------------- Einstellungen
def settings():
    try:d=json.loads(SETTINGS.read_text(encoding='utf-8'))
    except (OSError,ValueError):d={}
    if not isinstance(d,dict):d={}
    return dict(ordner=str(d.get('ordner') or Path.home()/'C128-Netz'),spielserver=bool(d.get('spielserver',True)) and SERVER.is_file(),oeffentlich=bool(d.get('oeffentlich')) and SERVER.is_file())
def keep(s):SETTINGS.write_text(json.dumps(s,ensure_ascii=False,indent=1),encoding='utf-8')
def ready():
    c=konfig.load();return 'esp' in c and 'code' in c
def yes(text,default):
    a=input(f'{text} [{"J/n" if default else "j/N"}]: ').strip().lower()
    return default if not a else a[0] in 'jy'
def esp_address(v):
    v=konfig.value('ESP',v.strip())
    if not v or not any(ipaddress.ip_address(v) in n for n in konfig.HOME):raise Problem('Das ist keine Adresse im Heimnetz. Sie sieht etwa so aus: 192.168.0.20')
    return v
def folder(v):
    p=Path(v.strip().strip('"')).expanduser()
    if not p.is_absolute():raise Problem('Bitte den ganzen Pfad angeben')
    if p.exists() and not p.is_dir():raise Problem(f'{p} ist kein Ordner')
    return str(p)
def ask(text,default,check):
    while True:
        try:return check(input(f'{text}{f" [{default}]" if default else ""}: ').strip() or default or '')
        except Problem as e:print(' ',e)
def setup(items=()):
    given={}
    for i in items:
        k,_,v=i.partition('=');k=k.upper()
        if k not in('ESP','ORDNER','SPIELSERVER') or not v:raise Problem(f'Nicht verstanden: {i}')
        given[k]=v
    c=konfig.load();s=settings();quiet=bool(items)
    if quiet and 'ESP' not in given and 'esp' not in c:raise Problem('ESP=<Adresse des ESP32> fehlt')
    esp=esp_address(given.get('ESP') or c['esp']) if quiet else ask('Adresse des ESP32',c.get('esp'),esp_address)
    me=konfig.own(esp)
    if not me:raise Problem('Dieser Rechner ist nicht im Heimnetz. Erst mit dem WLAN oder Netzwerkkabel verbinden')
    if esp==me:raise Problem('Das ist die Adresse dieses Rechners, nicht die des ESP32')
    old=c.get('server')
    if old and old!=me:
        text=f'Bisher ruft der C128 den Rechner {old} an.'
        if quiet:print(f'{text} Jetzt eingetragen: {me}')
        elif not yes(f'{text} Auf diesen hier umstellen ({me})?',False):raise Problem('Nichts geändert')
    s['ordner']=folder(given.get('ORDNER') or s['ordner']) if quiet else ask('Ordner für Laufwerk 11',s['ordner'],folder)
    if SERVER.is_file():s['spielserver']=given['SPIELSERVER'].lower()[0] in 'jy' if 'SPIELSERVER' in given else s['spielserver'] if quiet else yes('Spielserver mitstarten?',s['spielserver'])
    if not LINUX:Path(s['ordner']).mkdir(parents=True,exist_ok=True)
    items=[f'ESP={esp}',f'SERVER={me}']
    if c:
        c.setdefault('port',konfig.PORT);c.setdefault('code',konfig.old_code() or konfig.new_code());konfig.save(konfig.change(c,items))
    else:konfig.main(['neu',*items])
    keep(s)
    print(f'\nEingerichtet. Jetzt diese Datei in den Hauptordner der KFF2-Karte kopieren:\n  {konfig.FILE}\nSie enthält den Code für diesen C128, also nicht weitergeben.')
    print(f'Diesem Rechner ({me}) und dem ESP32 ({esp}) am besten im Router feste Adressen geben.')

# ------------------------------------------- Aufsicht, läuft im Hintergrund
def why(text):
    """Der Grund aus dem Protokoll eines beendeten Dienstes, in einer Zeile"""
    if re.search(r'Errno (48|98)\]|WinError 100(48|13)\]',text):return 'Der Port ist schon von einem anderen Programm belegt'
    lines=text.strip().splitlines() or ['keine Meldung']
    return next((l for l in lines[::-1] if re.match(r'[\w.]*(Error|Exception)\b',l)),lines[-1])[:300]
class Service:
    def __init__(s,id,label,script,args,mark):s.id=id;s.label=label;s.script=script;s.args=args;s.mark=mark;s.proc=None;s.due=0;s.last='';s.log=LOGS/f'{id}.log'
    def text(s):
        try:return s.log.read_bytes()[:65536].decode('utf-8','replace')
        except OSError:return ''
    def start(s,env):
        with s.log.open('wb') as out:
            s.proc=subprocess.Popen([sys.executable,'-u',s.script.name,*s.args],cwd=s.script.parent,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,start_new_session=not WINDOWS,**HIDE)
    def look(s,env):
        """Beendete nach einer Pause neu starten und merken, warum sie endeten"""
        if s.proc and s.proc.poll() is not None:
            s.last=why(s.text());s.proc=None;s.due=time.monotonic()+RETRY
        if not s.proc and time.monotonic()>=s.due:s.start(env)
    def state(s):
        up=bool(s.proc) and s.proc.poll() is None and s.mark in s.text()
        return dict(label=s.label,up=up,last='' if up else s.last)
    def signal(s,hard=False):
        if not s.proc or s.proc.poll() is not None and WINDOWS:return
        if WINDOWS:subprocess.run(['taskkill','/PID',str(s.proc.pid),'/T','/F'],capture_output=True,**HIDE)
        else:
            try:os.killpg(s.proc.pid,signal.SIGKILL if hard else signal.SIGTERM)      # auch, was die Webseite gestartet hat
            except (ProcessLookupError,PermissionError):pass
    def wait(s,end):
        if not s.proc:return
        try:s.proc.wait(max(.1,end-time.monotonic()))
        except subprocess.TimeoutExpired:pass
def plan(ip):
    c=konfig.load();s=settings();port=c.get('port',konfig.PORT)
    out=[Service('fernsteuerung','Fernsteuerung',BASE/'Remote128/remote.py',['serve'],'wartet auf'),
         Service('netzlaufwerk','Netzlaufwerk 11',BASE/'Net128/netz.py',[s['ordner']],'auf Port')]
    if s['spielserver']:out.append(Service('spielserver','Spielserver',SERVER,['--bind',ip,'--c128',c['esp'],'--port',str(port+2)],'GAME128 '))
    # Dieselben Angaben wie c128-offen auf dem Raspberry Pi, nur ohne dessen Abschottung
    if s['oeffentlich']:out.append(Service('oeffentlich','Öffentlich (6434)',SERVER,['--port','6435','--web','8091','--gast','6434','--gast-bind',ip,'--gaeste','32','--gast-spiele','eigene'],'Gästeport'))
    return out+[Service('webseite','Webseite',BASE/'SDWeb/sdweb.py',[],'http://')]
def end(all_):
    for hard in (False,True):
        for x in all_:x.signal(hard)
        limit=time.monotonic()+5
        for x in all_:x.wait(limit)
        if all(not x.proc or x.proc.poll() is not None for x in all_):break
def supervise():
    if not ready():raise Problem('Noch nicht eingerichtet')
    try:l=plattform.Listener(CONTROL)
    except FileExistsError:raise Problem('Die Dienste laufen schon')
    LOGS.mkdir(exist_ok=True);stop=threading.Event();all_=[];shared={'ip':None}
    def one(k):
        with k:
            try:
                if not l.known(k):return
                k.settimeout(5);word=k.makefile('rb').readline().strip()
                if word==b'stop':stop.set()
                if word==b'regeln':
                    for x in list(all_):
                        if x.script==SERVER:x.signal()      # look() startet ihn gleich wieder
                k.sendall(json.dumps(dict(ip=shared['ip'],services=[x.state() for x in list(all_)])).encode()+b'\n')
            except OSError:pass
    def loop():
        while True:
            try:k=l.accept()
            except OSError:return
            threading.Thread(target=one,args=(k,),daemon=True).start()
    threading.Thread(target=loop,daemon=True).start()
    if not WINDOWS:signal.signal(signal.SIGTERM,lambda *_:stop.set())
    env={**os.environ,'PYTHONUTF8':'1','C128_STARTER':'1','C128_NETZ':settings()['ordner']};seen=-WATCH
    try:
        while not stop.is_set():
            if time.monotonic()-seen>=WATCH or not all_:
                seen=time.monotonic();ip=konfig.own(konfig.load().get('esp'))
                if ip and ip!=shared['ip']:             # neue Adresse, etwa nach dem Wechsel des Netzes
                    old=all_[:];all_.clear();end(old);shared['ip']=ip;all_.extend(plan(ip))
            for x in all_:x.look(env)
            time.sleep(.3)                              # wait() ließe sich unter Windows nicht unterbrechen
    except KeyboardInterrupt:pass
    finally:end(all_);l.close()

# ------------------------------------------------------------------- Befehle
def call(word):
    """Antwort der Aufsicht, None wenn sie nicht läuft"""
    try:
        with plattform.connect(CONTROL,8) as k:k.sendall(word+b'\n');return json.loads(k.makefile('rb').readline())
    except (OSError,ValueError):return None
def c128():
    """Ist der C128 mit der Fernsteuerung verbunden?"""
    try:
        with plattform.connect(REMOTE,4) as k:k.sendall(b'["status"]\n');return bool(json.loads(k.makefile('rb').readline())['ok'])
    except (OSError,ValueError,KeyError):return False
def show(s):
    if not s:return print('Die Dienste laufen nicht.')
    for x in s['services']:print(f'  {x["label"]:16} {"läuft" if x["up"] else "läuft nicht: "+(x["last"] or "startet noch")}')
    if not s['services']:print('  Dieser Rechner ist gerade nicht im Heimnetz.')
    want=konfig.load().get('server')
    if s['ip'] and want and s['ip']!=want:print(f'  Achtung: Der C128 ruft {want} an, dieser Rechner ist jetzt {s["ip"]}. Neu einrichten und C128.TXT auf der Karte ersetzen.')
    print('  C128             '+('verbunden' if c128() else 'nicht verbunden'))
def start():
    if not ready():raise Problem('Noch nicht eingerichtet. Erst: einrichten')
    if not call(b'status'):
        LOGS.mkdir(exist_ok=True);log=LOGS/'dienste.log'
        with log.open('wb') as out:p=subprocess.Popen([sys.executable,'-u',str(HERE/'c128.py'),'lauf'],cwd=HERE,env={**os.environ,'PYTHONUTF8':'1'},stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,start_new_session=not WINDOWS,**HIDE)
        limit=time.monotonic()+15
        while time.monotonic()<limit:
            time.sleep(.3)
            if p.poll() is not None:raise Problem('Nicht gestartet: '+(log.read_text(encoding='utf-8',errors='replace').strip().splitlines() or ['keine Meldung'])[-1])
            s=call(b'status')
            if s and s['services'] and all(x['up'] for x in s['services']):break
    s=call(b'status');show(s)
    if WINDOWS:print('Fragt Windows nach der Firewall: „Private Netzwerke“ erlauben, „Öffentliche“ nicht.')
    good=bool(s and s['services']) and all(x['up'] for x in s['services'])
    if good:print('Webseite: '+PAGE)
    return good
def stop():
    if call(b'stop') is None:print('Die Dienste laufen nicht.');return
    limit=time.monotonic()+20
    while time.monotonic()<limit:
        if call(b'status') is None:print('Beendet.');return
        time.sleep(.2)
    raise Problem('Die Dienste lassen sich nicht beenden')
def auto():
    if WINDOWS:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,RUN) as k:winreg.QueryValueEx(k,ENTRY);return True
        except OSError:return False
    return AGENT.is_file()
def autostart(on):
    if LINUX:raise Problem('Auf dem Raspberry Pi starten die Dienste immer von selbst')
    if on and not ready():raise Problem('Erst einrichten')
    if WINDOWS:
        import winreg
        if on:
            w=Path(sys.executable).with_name('pythonw.exe');exe=w if w.is_file() else sys.executable        # ohne Fenster
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER,RUN) as k:winreg.SetValueEx(k,ENTRY,0,winreg.REG_SZ,f'"{exe}" "{HERE/"c128.py"}" lauf')
        elif auto():
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,RUN,0,winreg.KEY_SET_VALUE) as k:winreg.DeleteValue(k,ENTRY)
    elif on:
        # Programme, die macOS beim Anmelden startet, dürfen in diesen Ordnern nichts lesen.
        for n in ('Desktop','Documents','Downloads','Library/Mobile Documents'):
            if HERE.is_relative_to(Path.home()/n):raise Problem(f'Für den Autostart muss der Programmordner aus „{n}“ heraus, zum Beispiel direkt in den Benutzerordner')
        AGENT.parent.mkdir(parents=True,exist_ok=True)
        AGENT.write_bytes(plistlib.dumps(dict(Label='kff2mp.dienste',ProgramArguments=[sys.executable,str(HERE/'c128.py'),'lauf'],RunAtLoad=True,ProcessType='Interactive',EnvironmentVariables=dict(PYTHONUTF8='1'))))
    else:AGENT.unlink(missing_ok=True)
    print('Autostart '+('an, gilt ab der nächsten Anmeldung.' if on else 'aus.'))
def rules(path):
    """Regeldatei prüfen, einlegen und den Spielserver damit neu starten"""
    path=path.strip().strip('"')
    if not WINDOWS and '\\' in path:path=re.sub(r'\\(.)',r'\1',path)       # so schreibt das Terminal hineingezogene Dateien
    f=Path(path).expanduser()
    if not SERVER.is_file():raise Problem('In diesem Paket ist kein Spielserver')
    if f.suffix!='.py' or not f.is_file():raise Problem(f'Keine Regeldatei: {f}')
    env={**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1'};run=lambda *a:subprocess.run([sys.executable,*map(str,a)],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace',**HIDE)
    check=BASE/'Game128/sdk/pruefen.py'
    if check.is_file():
        r=run(check,f)
        if r.returncode:raise Problem('Die Regeldatei besteht die Prüfung nicht: '+(r.stdout.strip().splitlines() or ['keine Meldung'])[-1])
    where=SERVER.parent/'spiele';where.mkdir(exist_ok=True)
    load=lambda:run('-c','import sys;sys.path.insert(0,sys.argv[1]);import spiel;print(*spiel.load(sys.argv[2]))',SERVER.parent,where);before=load().stdout.splitlines()
    new=where/f.name;old=new.read_bytes() if new.is_file() else None
    if old is None or not new.samefile(f):shutil.copyfile(f,new)
    r=load();bad=next((l for l in r.stdout.splitlines() if ' nicht geladen: ' in l and (l not in before or l.startswith(f.name))),None)      # auch ein anderes Spiel mit derselben Kennung
    if r.returncode or bad:
        if old is None:new.unlink()
        else:new.write_bytes(old)
        raise Problem(bad or 'Der Spielserver startet damit nicht')
    print(f'{f.name} liegt jetzt im Spielserver.')
    if LINUX:
        if Path('/etc/systemd/system/c128-spiel.service').is_file():subprocess.run(['sudo','systemctl','restart','c128-spiel'])
        if Path('/etc/systemd/system/c128-offen.service').is_file():installer('offen')      # läuft aus einer Kopie
    elif call(b'regeln'):print('Er startet neu, das dauert einige Sekunden. Laufende Partien enden.')
OPEN='''Der öffentliche Spielserver nimmt auf TCP 6434 Mitspieler aus dem Internet an, sobald du diesen Port im
Router auf diesen Rechner freigibst. Nur diesen einen, nie 6431 bis 6433 und nie eine Webseite.
Namen, Chat und Züge gehen unverschlüsselt über das Netz, eine Anmeldung gibt es nicht.'''
def public(on):
    if on:
        if not ready():raise Problem('Erst einrichten')
        if not SERVER.is_file():raise Problem('In diesem Paket ist kein Spielserver')
        print(OPEN+('' if LINUX else '\nEr läuft hier mit den Rechten deines Benutzers. Sicherer ist ein Raspberry Pi, dort ist er abgeschottet.'))
    if LINUX:installer('offen' if on else 'offen-weg');return
    s=settings();s['oeffentlich']=on;keep(s);print('Öffentlicher Spielserver '+('an.' if on else 'aus.'))
    if call(b'status'):stop();start()
def remove():
    if call(b'status'):stop()
    if auto():autostart(False)
    CONTROL.unlink(missing_ok=True)
    print(f'Entfernt. Zum Schluss den Programmordner löschen:\n  {BASE}\nDie Dateien von Laufwerk 11 bleiben: {settings()["ordner"]}')

# -------------------------------------------------------------- Raspberry Pi
UNITS=['c128-remote','c128-netz','c128-spiel','c128-web','c128-tor']
def installer(*a):
    s=settings();env={**os.environ,'NETZ':s['ordner'],'SPIELE':'1' if s['spielserver'] else ''}
    if subprocess.run(['sh',str(BASE/'Pi128/install.sh'),*a],env=env).returncode:raise Problem('Nicht eingerichtet, der Grund steht darüber')
def systemctl(what):
    have=[u for u in UNITS if Path(f'/etc/systemd/system/{u}.service').is_file()]
    if not have:raise Problem('Noch nicht eingerichtet. Erst: einrichten')
    if what=='status':return subprocess.run(['systemctl','--no-pager','--plain','list-units','--all','c128-*'])
    if subprocess.run(['sudo','systemctl',what,*have]).returncode:raise Problem('Das hat nicht geklappt')
    print('Gestartet.' if what=='start' else 'Beendet. Nach einem Neustart des Raspberry Pi laufen sie wieder.')
def pi(op,rest):
    if op=='einrichten':
        setup(rest);installer('pruefen');installer()
        if not (Path.home()/'.c128-tor.json').is_file() and sys.stdin.isatty():subprocess.run([sys.executable,str(BASE/'Pi128/tor.py'),'passwort'])
        print(f'Webseite: http://{konfig.load()["server"]}:8087/')
    elif op=='web':print(f'Webseite: http://{konfig.load().get("server","<Adresse>")}:8087/')
    elif op=='entfernen':installer('weg')
    elif op=='autostart':autostart(True)
    else:systemctl(op)

# ---------------------------------------------------------------------- Menü
def do(op,rest):
    if op in('spiel','oeffentlich'):
        if op=='spiel' and rest:return rules(' '.join(rest))
        if rest not in(['an'],['aus']):raise Problem('Aufruf: spiel <Regeln.py> oder oeffentlich an | aus')
        return public(rest==['an'])
    if LINUX and op!='lauf':return pi(op,rest)
    if op=='einrichten':
        on=bool(call(b'status'));setup(rest)
        if on:stop();start()
    elif op=='start':return start()
    elif op=='stop':stop()
    elif op=='status':show(call(b'status'))
    elif op=='web':webbrowser.open(PAGE)
    elif op=='autostart':
        if rest not in(['an'],['aus']):raise Problem('autostart an oder autostart aus')
        autostart(rest==['an'])
    elif op=='entfernen':remove()
    elif op=='lauf':supervise()
def menu():
    print('Kung Fu Flash 2 MP · Dienste für den C128')
    if not ready():print('\nErste Einrichtung. Die Adresse des ESP32 zeigt das WLAN-Programm am Ende an.\n');do('einrichten',[]);LINUX or do('start',[]) and do('web',[])
    while True:
        items=[('Starten','start',[]),('Beenden','stop',[]),('Zustand anzeigen','status',[]),('Webseite öffnen','web',[]),('Einstellungen ändern','einrichten',[])]
        if not LINUX:on=auto();items.append((f'Autostart {"ausschalten" if on else "einschalten"}','autostart',['aus' if on else 'an']))
        if SERVER.is_file():
            on=Path('/etc/systemd/system/c128-offen.service').is_file() if LINUX else settings()['oeffentlich']
            items+=[('Eigenes Spiel in den Spielserver legen','spiel',[]),(f'Öffentlichen Spielserver {"ausschalten" if on else "einschalten"}','oeffentlich',['aus' if on else 'an'])]
        items.append(('Entfernen','entfernen',[]))
        print('\n'+'\n'.join(f' {i}  {t}' for i,(t,_,_) in enumerate(items,1))+'\n 0  Schließen, die Dienste laufen weiter')
        a=input('Auswahl: ').strip()
        if a in('0',''):return
        if not a.isdigit() or int(a)>len(items):continue
        _,op,rest=items[int(a)-1]
        if op=='entfernen' and not yes('Dienste beenden und entfernen?',False):continue
        if op=='spiel':rest=[input('Regeldatei (.py), auch hierher ziehen: ')]
        if rest==['an'] and op=='oeffentlich' and not yes('Nach einer Freigabe im Router ist er aus dem Internet erreichbar. Einschalten?',False):continue
        print()
        try:do(op,rest)
        except (Problem,konfig.Problem) as e:print(e)
def main(a):
    if not a:return menu()
    if a[0] not in('einrichten','start','stop','status','web','autostart','spiel','oeffentlich','entfernen','lauf'):return print(__doc__)
    if do(a[0],a[1:]) is False:sys.exit(1)
if __name__=='__main__':
    if sys.version_info<(3,9):sys.exit('Python 3.9 oder neuer fehlt')
    for f in (sys.stdout,sys.stderr):
        if f:f.reconfigure(errors='replace')
    try:main(sys.argv[1:])
    except (Problem,konfig.Problem) as e:sys.exit(str(e))
    except (KeyboardInterrupt,EOFError):print()
