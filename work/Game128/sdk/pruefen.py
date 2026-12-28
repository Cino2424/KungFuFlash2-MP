"""Prüft eine Regelklasse: python3 pruefen.py okey.py
Spielt Partien nur mit computer() und schickt dazwischen Unsinn. Ob Geheimes geheim bleibt, kann das
Programm nicht wissen: Es zeigt am Ende eine Runde aus Sicht jedes Platzes, das bitte lesen."""
import importlib.util,random,sys,time
def main(path,runden=60,grenze=5000):
    spec=importlib.util.spec_from_file_location('regeln',path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    T,Falsch=m.Tisch,m.Falsch;langsam=0;abgelehnt=0;zuege=0
    assert 1<=len(T.spiel)<=8 and T.spiel.isascii() and T.spiel.isalnum() and T.spiel==T.spiel.upper(),'spiel: 1 bis 8 Großbuchstaben oder Ziffern'
    assert T.plaetze and all(2<=n<=8 for n in T.plaetze),'plaetze: 2 bis 8'
    def uhr(f,*a):
        nonlocal langsam
        t=time.perf_counter()
        try:return f(*a)
        finally:langsam=max(langsam,time.perf_counter()-t)
    def gut(l,n):
        assert isinstance(l,list),'Nachrichten müssen eine Liste sein'
        for an,d in l:
            assert an is None or type(an) is int and 0<=an<n,f'Empfänger {an!r}'
            assert isinstance(d,bytes) and 1<=len(d)<=48 and 1<=d[0]<=254,f'Nachricht {d!r}: 1 bis 48 Bytes, erstes 1 bis 254'
        return l
    def bild(t,n):
        out=[t.stand(p) for p in range(n)]
        for l in out:gut([(None,d) for d in l],n)
        return out,t.fertig,list(t.punkte)
    def partie(n,saat,stoeren):
        nonlocal abgelehnt,zuege
        t=T(n,random.Random(saat));wuerfel=random.Random(saat+1);log=[]
        for runde in range(3):
            log+=gut(uhr(t.start,(saat+runde)%n),n);assert not t.fertig,'nach start() schon fertig'
            for schritt in range(grenze):
                if t.fertig:break
                assert len(t.punkte)==n,'punkte: ein Wert je Platz'
                if stoeren:
                    vorher=bild(t,n)
                    for _ in range(2):
                        p=wuerfel.randrange(n);d=bytes(wuerfel.choice((wuerfel.randrange(8),wuerfel.randrange(256))) for _ in range(wuerfel.randrange(6)))
                        try:l=t.zug(p,d)
                        except Falsch as e:
                            assert type(e.grund) is int and 0<=e.grund<=255,'grund: 0 bis 255'
                            assert bild(t,n)==vorher,f'abgelehnter Zug {d!r} hat etwas geändert';abgelehnt+=1
                        else:log+=gut(l,n);vorher=bild(t,n)     # zufällig erlaubt
                        if t.fertig:break
                    if t.fertig:break
                    ruhe=bild(t,n)
                d=None
                for p in range(n):
                    d=uhr(t.computer,p)
                    if d is not None:break
                assert d is not None,'niemand kann ziehen, die Runde hängt'
                assert isinstance(d,bytes) and 1<=len(d)<=48,f'computer(): {d!r}'
                if stoeren:assert bild(t,n)==ruhe,'computer() hat den Spielstand geändert'
                try:l=uhr(t.zug,p,d)
                except Falsch as e:raise AssertionError(f'Zug des Computers {d!r} abgelehnt, Grund {e.grund}')
                log+=gut(l,n);zuege+=1
            assert t.fertig,f'nach {grenze} Zügen kein Ende';bild(t,n)
        return log
    ende=time.time()+50;gespielt=0
    for saat in range(runden):
        for n in T.plaetze:
            partie(n,saat,True);gespielt+=1
            if saat<3:assert partie(n,saat,False)==partie(n,saat,False),'gleiche Saat, anderer Verlauf: Zufall nur aus self.zufall'
        if time.time()>ende:break
    n=max(T.plaetze);t=T(n,random.Random(1));l=t.start(0)
    print(f'{T.spiel}, was die Plätze nach dem Start sehen:')
    for p in range(n):print(f'  Platz {p}:',*(d.hex(' ') for an,d in l if an in (None,p)),sep='  ')
    print(f'PASS {gespielt} Partien zu je drei Runden, {zuege} Züge, {abgelehnt} unerlaubte abgelehnt, langsamster Aufruf {langsam*1000:.0f} ms')
    if langsam>.2:print('WARNUNG: zu langsam für den Raspberry Pi')
if __name__=='__main__':
    if len(sys.argv)!=2:sys.exit(__doc__)
    main(sys.argv[1])
