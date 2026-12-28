"""Anmeldung vor den Webseiten auf dem Raspberry Pi. SDWeb und Spielserver bleiben auf 127.0.0.1.

    python3 tor.py passwort                 Passwort festlegen (fragt danach)
    python3 tor.py --bind 192.168.0.10     Seiten 8087 und 8090 im Heimnetz anbieten

Ohne Verschlüsselung, also nur fürs eigene Heimnetz. Nie im Router freigeben."""
import argparse,getpass,hashlib,hmac,html,http.client,ipaddress,json,os,re,secrets,socket,sys,threading,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs
SECRET=Path.home()/'.c128-tor.json'
WEB,GAME,OPEN=8087,8090,8091              # innen auf 127.0.0.1 und außen dieselben Ports. 8088 ist auf dem Pi belegt.
INSIDE,FILE=8088,'/run/c128-offen/web'   # der öffentliche Server hat keinen Zugang zu 127.0.0.1, seine Seite kommt über diese Datei
DAYS=30
ROUNDS=300000
PAGES=('/','/status')          # hier erscheint ohne Anmeldung die Passwortabfrage, danach geht es dort weiter
TRIES,PAUSE=5,60                # so viele Fehlversuche je Gerät, dann so viele Sekunden Pause
HOME=[ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')]
LOGIN='''<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Kung Fu Flash 2 MP · Anmeldung</title>
<style>:root{color-scheme:light dark}body{font:17px system-ui;display:grid;place-items:center;min-height:90vh}form{display:grid;gap:12px;width:260px}input,button{font:inherit;padding:10px}</style>
<form method="post" action="/anmelden?nach=%s"><label for="p">Passwort für den C128</label><input id="p" name="passwort" type="password" autocomplete="current-password" autofocus required><button>Anmelden</button><div role="alert">%s</div></form></html>'''
def digest(text,salt,rounds):return hashlib.pbkdf2_hmac('sha256',text.encode(),salt,rounds)
def store(text,path=SECRET):
    if len(text)<8:raise ValueError('Mindestens 8 Zeichen')
    salt=secrets.token_bytes(16);tmp=path.with_name(path.name+'.neu')
    fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w') as f:json.dump(dict(salt=salt.hex(),rounds=ROUNDS,hash=digest(text,salt,ROUNDS).hex()),f)
    os.replace(tmp,path)

class Gate:
    """Passwort und Anmeldungen, gemeinsam für beide Seiten"""
    def __init__(s,path=SECRET):s.path=path;s.sessions={};s.failed={};s.lock=threading.Lock();s.mark=None
    def login(s,text,who):
        with s.lock:                    # eine Prüfung zur Zeit, sie kostet Rechenzeit
            now=time.monotonic();n,since=s.failed.get(who,(0,0))
            if n>=TRIES and now-since<PAUSE:return None,'Zu viele Versuche. Bitte eine Minute warten.'
            try:d=json.loads(s.path.read_text())
            except (OSError,ValueError):return None,'Auf dem Pi ist noch kein Passwort festgelegt.'
            if not hmac.compare_digest(digest(text,bytes.fromhex(d['salt']),d['rounds']).hex(),d['hash']):
                s.failed[who]=(1 if n>=TRIES else n+1,now)
                print('falsches Passwort von',who,flush=True);return None,'Das Passwort stimmt nicht.'
            s.failed.pop(who,None);s.fresh()
            t=secrets.token_urlsafe(32);s.sessions[t]=now+DAYS*86400
            s.sessions=dict(list(s.sessions.items())[-50:]);return t,''
    def fresh(s):
        """Ein neues Passwort beendet alle Anmeldungen."""
        try:m=s.path.stat().st_mtime_ns
        except OSError:m=None
        if m!=s.mark:s.mark=m;s.sessions={}
    def valid(s,cookie):
        m=re.search(r'(?:^|;\s*)c128=([\w-]{43})(?:;|$)',cookie or '')
        with s.lock:s.fresh();return bool(m) and s.sessions.get(m[1],0)>time.monotonic()

class Inner(http.client.HTTPConnection):
    """Seite über eine Socket-Datei"""
    def __init__(s,path):super().__init__('127.0.0.1',timeout=180);s.path=path
    def connect(s):s.sock=socket.socket(socket.AF_UNIX);s.sock.settimeout(s.timeout);s.sock.connect(s.path)

class Page(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.0';timeout=60
    def log_message(s,*a):pass
    def answer(s,code,body=b'',kind='text/html; charset=utf-8',**more):
        s.send_response(code)
        for k,v in {'Content-Type':kind,'Content-Length':str(len(body)),'Cache-Control':'no-store','X-Frame-Options':'DENY','X-Content-Type-Options':'nosniff',
            'Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'",**more}.items():s.send_header(k,v)
        s.end_headers();s.wfile.write(body)
    def ask(s,text='',code=200,to='/'):s.answer(code,(LOGIN%(to,html.escape(text))).encode())
    def handle_any(s):
        srv=s.server;who=s.client_address[0]
        if not any(ipaddress.ip_address(who) in n for n in srv.allowed):return s.answer(403)
        host=s.headers.get('Host','').lower()
        # Nur eigene Namen, sonst könnte eine fremde Webseite unter ihrem Namen hierher zeigen.
        if host not in srv.names:return s.answer(403)
        post=s.command=='POST';size=s.headers.get('Content-Length') or '0'
        if not re.fullmatch(r'\d{1,10}',size) or 'Transfer-Encoding' in s.headers:return s.answer(400)
        size=int(size)
        if post and s.headers.get('Origin')!='http://'+host:return s.answer(403)
        if not post and size:return s.answer(400)
        path,_,query=s.path.partition('?')
        if post and path=='/anmelden':
            to=parse_qs(query).get('nach',['/'])[0];to=to if to in PAGES else '/'
            if size>1000:return s.answer(413)
            text=parse_qs(s.rfile.read(size).decode('utf-8','replace')).get('passwort',[''])[0]
            t,why=srv.gate.login(text,who)
            if not t:return s.ask(why,403,to)
            return s.answer(303,Location=to,**{'Set-Cookie':f'c128={t}; Path=/; Max-Age={DAYS*86400}; HttpOnly; SameSite=Strict'})
        if not srv.gate.valid(s.headers.get('Cookie')):
            return s.ask(code=200 if path=='/' else 401,to=path) if s.command=='GET' and path in PAGES else s.answer(401)
        s.forward(size,host)
    def forward(s,size,host):
        port=s.server.behind;file=isinstance(port,str);inner=f'127.0.0.1:{INSIDE if file else port}'
        k=Inner(port) if file else http.client.HTTPConnection('127.0.0.1',port,timeout=180)
        try:
            try:
                k.putrequest(s.command,s.path,skip_host=True,skip_accept_encoding=True);k.putheader('Host',inner)
                for n,v in s.headers.items():
                    if n.lower()=='content-type' or n.lower().startswith('x-'):k.putheader(n,v)
                if s.command=='POST':k.putheader('Origin','http://'+inner);k.putheader('Content-Length',str(size))
                k.endheaders()
            except OSError:return s.answer(502,'Der Dienst dahinter läuft gerade nicht.'.encode(),'text/plain; charset=utf-8')
            while size:
                b=s.rfile.read(min(65536,size))
                if not b:return
                try:k.send(b)
                except OSError:break            # abgelehnt, die Antwort sagt warum
                size-=len(b)
            try:r=k.getresponse()
            except (OSError,http.client.HTTPException):return s.answer(502)
            body=None
            if s.path=='/services':
                # SDWeb nennt die Spielseite auf dem eigenen Gerät, hier führt der Weg über diese Anmeldung.
                body=r.read().replace(b'http://127.0.0.1:8088/',f"http://{host.rpartition(':')[0]}:{GAME}/".encode())
            s.send_response(r.status)
            for n,v in r.getheaders():
                if n.lower() in('connection','server','date','transfer-encoding') or body is not None and n.lower()=='content-length':continue
                s.send_header(n,v)
            if body is not None:s.send_header('Content-Length',str(len(body)))
            s.end_headers()
            if body is not None:s.wfile.write(body);return
            while b:=r.read(65536):s.wfile.write(b)
        finally:k.close()
    def do_GET(s):
        try:s.handle_any()
        except (ConnectionError,TimeoutError):s.close_connection=True
    do_POST=do_GET

def server(gate,bind,port,behind,allowed,names=()):
    x=ThreadingHTTPServer((bind,port),Page);x.daemon_threads=True;x.gate=gate;x.behind=behind;x.allowed=allowed
    port=x.server_address[1];x.names={f'{n.lower()}:{port}' for n in (bind,*names)};return x
def main():
    if sys.argv[1:]==['passwort']:
        while True:
            a=getpass.getpass('Neues Passwort für die Webseite (mindestens 8 Zeichen, beim Tippen unsichtbar): ')
            if len(a)<8:print('NICHT gespeichert: Das waren nur',len(a),'Zeichen. Bitte noch einmal.');continue
            if a!=getpass.getpass('Dasselbe noch einmal: '):print('NICHT gespeichert: Die beiden stimmen nicht überein. Bitte noch einmal.');continue
            store(a);return print('GESPEICHERT. Jetzt die Webseite neu laden und anmelden.')
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter);p.add_argument('--bind',required=True);p.add_argument('--offen',action='store_true',help='auch die Seite des öffentlichen Spielservers, 8091');a=p.parse_args()
    if not any(ipaddress.ip_address(a.bind) in n for n in HOME):p.error('Nur eine Adresse im Heimnetz')
    gate=Gate();name=socket.gethostname().split('.')[0];near=[ipaddress.ip_network(a.bind+'/24',strict=False)]
    all_=[server(gate,a.bind,n,FILE if n==OPEN else n,near,(name,name+'.local')) for n in (WEB,GAME,*[OPEN]*a.offen)]
    print(f'http://{a.bind}:{WEB}/',flush=True)
    for x in all_[1:]:threading.Thread(target=x.serve_forever,daemon=True).start()
    try:all_[0].serve_forever()
    except KeyboardInterrupt:pass
if __name__=='__main__':main()
