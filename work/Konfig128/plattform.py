"""Was sich zwischen Mac, Linux und Windows unterscheidet: Befehlskanal, Ports, Dateinamen.

Der Befehlskanal ist auf Mac und Linux ein Unix-Socket, den nur der eigene Benutzer öffnen kann. Windows
kennt das in Python nicht. Dort ist es ein Port auf 127.0.0.1, und in der Datei stehen Port und ein
zufälliges Kennwort. Sie liegt im Benutzerordner, den andere Benutzer nicht lesen können."""
import hmac,os,re,secrets,socket,sys
from pathlib import Path
WINDOWS=sys.platform=='win32'
UNIX=not WINDOWS and os.environ.get('C128_KANAL')!='tcp'       # tcp: der Weg von Windows, für Tests
SIZE=32                                                         # Zeichen des Kennworts
def share(s):
    """Port nach einem Neustart gleich wieder nehmen. Unter Windows hieße dieselbe Option, dass ihn sich zwei Programme teilen."""
    if WINDOWS:s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
    else:s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
def connect(path,timeout=None):
    """Verbindung zum laufenden Dienst, sonst OSError"""
    if UNIX:
        s=socket.socket(socket.AF_UNIX)
        try:s.settimeout(timeout);s.connect(str(path));return s
        except BaseException:s.close();raise
    m=re.fullmatch(rb'(\d{1,5}) ([0-9a-f]{32})\s*',Path(path).read_bytes())
    if not m or not 0<int(m[1])<65536:raise ConnectionRefusedError('Kein Dienst')
    # Windows braucht für einen geschlossenen Port zwei Sekunden, so lange soll keine Anzeige warten.
    try:s=socket.create_connection(('127.0.0.1',int(m[1])),1)
    except OSError as e:raise ConnectionRefusedError('Kein Dienst') from e
    try:s.settimeout(timeout);s.sendall(m[2]);return s
    except BaseException:s.close();raise
class Listener:
    """Annehmen mit accept(), danach je Verbindung einmal known(). Das wartet und gehört deshalb in deren Thread."""
    def __init__(s,path):
        s.path=Path(path)
        try:connect(path,3).close()
        except (FileNotFoundError,ConnectionRefusedError):pass
        else:raise FileExistsError('Der Dienst läuft bereits')
        s.path.unlink(missing_ok=True);s.key=secrets.token_hex(SIZE//2).encode()
        if UNIX:
            s.sock=socket.socket(socket.AF_UNIX);mask=os.umask(0o177)
            try:s.sock.bind(str(path))
            finally:os.umask(mask)
        else:
            s.sock=socket.socket();share(s.sock);s.sock.bind(('127.0.0.1',0))
        s.sock.listen(8)
        if not UNIX:
            with os.fdopen(os.open(s.path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:f.write(b'%d '%s.sock.getsockname()[1]+s.key)
    def accept(s):return s.sock.accept()[0]
    def known(s,k):
        if UNIX:return True
        k.settimeout(5);b=b''
        try:
            while len(b)<SIZE:
                x=k.recv(SIZE-len(b))
                if not x:return False
                b+=x
        except OSError:return False
        k.settimeout(None);return hmac.compare_digest(b,s.key)
    def close(s):s.sock.close();s.path.unlink(missing_ok=True)
def name(n):
    """Dateiname, den dieses System annimmt. Unter Windows trennt \\ Ordner und : Laufwerk oder Datenstrom."""
    if not WINDOWS:return n
    n=re.sub(r'[<>:"/\\|?*\x00-\x1f]','-',n).rstrip(' .')
    return '_'+n if re.fullmatch(r'(?i)(con|prn|aux|nul|conin\$|conout\$|com[0-9]|lpt[0-9])\s*(\..*)?',n) else n
