"""Okey für vier Plätze. Regeln, Wertung und Computergegner nach dem Einzelspieler (okey/src/logic.c).

Steine 0 bis 103: Nummer/2 = (Zahl-1)*4 + Farbe, Farbe 0 Rot 1 Gelb 2 Blau 3 Schwarz. 104 und 105 sind falsche Okeys.
Der Okey ist die nächste Zahl der Farbe des Gösterge, nach 13 kommt 1. 255 = kein Stein oder kein Platz.
Teilnehmer an Server
  1                              Stein vom Stapel nehmen
  2                              Stein von der Ablage links nehmen
  3, Stein                       abwerfen
  4, Stein                       Runde beenden, dieser Stein ist der Schlussstein
  5                              Gösterge zeigen (nur am Zug und vor dem ersten eigenen Abwurf)
Server an Teilnehmer
  1, Beginner, Gösterge, Steine im Stapel, Runde, Punkte x4      neue Runde (an alle)
  2, Stein, ...                  deine Steine, ungeordnet (geheim, nur an den Besitzer)
  3, Platz, Quelle, Steine im Stapel, Stein      genommen (an alle). Quelle 0 Stapel, dann Stein 255.
                                 Quelle 1 Ablage links, dann der Stein, der dort jetzt oben liegt
  4, Stein                       dieser Stein kam zu dir (geheim, nur an den Besitzer)
  5, Platz, Stein                abgeworfen (an alle)
  6, Platz, Phase                am Zug (an alle). Phase 0 Stein nehmen, 1 abwerfen oder beenden
  7, Platz, Punkte x4            Gösterge gezeigt (an alle)
  8, Sieger, Art, Okey, Schlussstein, Partie vorbei, Punkte x4   Runde vorbei (an alle). Sieger 255: Stapel leer,
                                 Art 1 Reihen und Gruppen, 2 sieben Paare. Okey 1: Schlussstein war der Okey
  9, Stein x14                   Steine des Siegers (an alle)
 10, oberster Stein x4           Ablagen (nur beim Wiedereinstieg)
Punkte sind Bytes mit Vorzeichen, jeder beginnt mit 20. Nach „Partie vorbei“ beginnt die nächste Runde neu bei 20.
Gründe für abgelehnte Züge: 1 nicht am Zug, 2 unverständlich, 3 diesen Stein hast du nicht, 4 zuerst einen Stein nehmen,
5 du hast schon einen genommen, 6 dort liegt keiner, 7 die übrigen 14 gehen nicht auf, 8 Gösterge geht nicht"""
import random
class Falsch(Exception):
    def __init__(self,grund):super().__init__(grund);self.grund=grund
class Loeser:
    """Zerlegt eine Hand in Reihen und Gruppen, Vorgehen wie solve() in logic.c"""
    def __init__(self,cnt,okeys,genau,knoten=400):
        self.c=list(cnt);self.okeys=okeys;self.genau=genau;self.rest=knoten;self.best=1 if genau else 255
        self.lost=15;self.saetze=[];self.st=[];self.tot=set();self.geh(0,0,okeys)
    def geh(self,p,lost,jk):
        c=self.c
        if self.genau:
            k=(p,jk,tuple(c))
            if k in self.tot or not self.best:return
            self.tot.add(k)
        else:
            self.rest-=1
            if self.rest<0:return
        while True:
            while p<52 and not c[p]:p+=1
            kosten=lost if self.genau else lost*4+3*(self.okeys-jk)
            if kosten>=self.best:return
            if p>=52:
                lost+=sum(c[:4]);kosten=lost if self.genau else lost*4+3*(self.okeys-jk)
                if kosten<self.best:self.best=kosten;self.lost=lost;self.saetze=[list(s) for s in self.st]
                return
            if p<48:                                    # Reihe ab p, längste zuerst, None = Okey
                reihe=[];fehlt=0
                for q in range(p,56,4):
                    i=q%52
                    if c[i]:c[i]-=1;reihe.append(i)
                    elif fehlt<jk:fehlt+=1;reihe.append(None)
                    else:break
                while reihe:
                    if len(reihe)>2 and (reihe[-1] is not None or len(reihe)==3):
                        self.st.append(list(reihe));self.geh(p,lost,jk-fehlt);self.st.pop()
                    i=reihe.pop()
                    if i is None:fehlt-=1
                    else:c[i]+=1
            elif jk and c[p-48]:                        # (12)-13-1
                c[p]-=1;c[p-48]-=1;self.st.append([None,p,p-48]);self.geh(p,lost,jk-1);self.st.pop();c[p]+=1;c[p-48]+=1
            ende=(p&~3)+4
            for m in range(7,-1,-1):                    # Gruppe, p ist die kleinste Farbe darin
                g=[p+1+i for i in range(3) if m>>i&1]
                if any(q>=ende or not c[q] for q in g):continue
                g=[p]+g;fehlt=max(0,3-len(g))
                if fehlt>jk:continue
                for q in g:c[q]-=1
                self.st.append(g+[None]*fehlt);self.geh(p,lost,jk-fehlt);self.st.pop()
                for q in g:c[q]+=1
            if p>3:lost+=c[p]
            p+=1
class Tisch:
    spiel='OKEY'
    plaetze=(4,)
    def __init__(self,anzahl,zufall):
        self.zufall=zufall;self.punkte=[20]*4;self.runde=0;self.fertig=True;self.schluss=None
        self.hand=[[] for _ in range(4)];self.ablage=[[] for _ in range(4)];self.stapel=[];self.frisch=[False]*4;self.dran=0;self.phase=0;self.gost=0
    def zahlen(self):return [p&255 for p in self.punkte]
    def art(self,stein):
        """None = echter Okey, der falsche zählt als dessen Wert"""
        if stein>103:return self.okey
        return None if stein>>1==self.okey else stein>>1
    def zaehl(self,steine):
        c=[0]*52;j=0
        for s in steine:
            a=self.art(s)
            if a is None:j+=1
            else:c[a]+=1
        return c,j
    def aufgehen(self,steine):
        """0 nein, 1 Reihen und Gruppen, 2 sieben Paare"""
        c,j=self.zaehl(steine);einzeln=sum(n&1 for n in c);k=min(j,einzeln)
        if sum(n>>1 for n in c)+k+(j-k>>1)==7:return 2
        return int(Loeser(c,j,True).lost==0)
    def start(self,erster):
        if min(self.punkte)<=0:self.punkte=[20]*4;self.runde=0
        steine=list(range(106));self.zufall.shuffle(steine)
        i=max(i for i,s in enumerate(steine) if s<104);self.gost=steine.pop(i);self.okey=(self.gost//2+4)%52
        self.hand=[[steine.pop() for _ in range(14)] for _ in range(4)];self.hand[erster].append(steine.pop())
        self.stapel=steine;self.ablage=[[] for _ in range(4)];self.frisch=[True]*4;self.dran=erster;self.phase=1
        self.runde=min(255,self.runde+1);self.erster=erster;self.fertig=False;self.schluss=None
        return [(None,self.kopf()),*((p,bytes([2,*self.hand[p]])) for p in range(4)),(None,bytes([6,erster,1]))]
    def kopf(self):return bytes([1,self.erster,self.gost,len(self.stapel),self.runde,*self.zahlen()])
    def ende(self,sieger,art=0,okey=0,stein=255):
        self.fertig=True;l=[bytes([8,sieger,art,okey,stein,min(self.punkte)<=0,*self.zahlen()])]
        if sieger<4:l.append(bytes([9,*self.hand[sieger]]))
        self.schluss=l;return [(None,d) for d in l]
    def zug(self,platz,daten):
        if self.fertig or platz!=self.dran:raise Falsch(1)
        if not daten or len(daten)!={1:1,2:1,3:2,4:2,5:1}.get(daten[0]):raise Falsch(2)
        art=daten[0];hand=self.hand[platz]
        if art<3:
            links=self.ablage[platz-1]
            if self.phase:raise Falsch(5)
            if art==2 and not links:raise Falsch(6)
            quelle=links if art==2 else self.stapel;stein=quelle.pop();hand.append(stein);self.phase=1
            oben=links[-1] if art==2 and links else 255
            return [(None,bytes([3,platz,art-1,len(self.stapel),oben])),(platz,bytes([4,stein])),(None,bytes([6,platz,1]))]
        if art==5:
            if not self.zeigbar(platz):raise Falsch(8)
            self.frisch=[False]*4
            for p in range(4):self.punkte[p]-=p!=platz
            return [(None,bytes([7,platz,*self.zahlen()]))]
        stein=daten[1]
        if stein not in hand:raise Falsch(3)
        if not self.phase:raise Falsch(4)
        if art==4:
            rest=[s for s in hand if s!=stein];wie=self.aufgehen(rest)
            if not wie:raise Falsch(7)
            self.hand[platz]=rest;okey=self.art(stein) is None
            for p in range(4):self.punkte[p]-=(p!=platz)*(2<<(wie==2)<<okey)
            return self.ende(platz,wie,okey,stein)
        hand.remove(stein);self.ablage[platz].append(stein);self.frisch[platz]=False;out=[(None,bytes([5,platz,stein]))]
        if not self.stapel:return out+self.ende(255)
        self.dran=(platz+1)%4;self.phase=0
        return out+[(None,bytes([6,self.dran,0]))]
    def zeigbar(self,platz):return self.frisch[platz] and self.gost^1 in self.hand[platz]
    def stand(self,platz):
        l=[self.kopf(),bytes([2,*self.hand[platz]]),bytes([10,*(a[-1] if a else 255 for a in self.ablage)])]
        return l+(self.schluss if self.fertig and self.schluss else [bytes([6,self.dran,self.phase])])
    # ------------------------------------------------ Computergegner, Stärke „Mittel“, kennt eigene Steine und Ablagen
    def computer(self,platz):
        if self.fertig or platz!=self.dran:return None
        hand=self.hand[platz];w=random.Random(bytes(hand)+bytes([len(self.stapel)]))
        if self.zeigbar(platz):return b'\5'
        if not self.phase:return b'\2' if self.will(platz,w) else b'\1'
        gesehen=set()
        for s in sorted(hand,key=lambda s:self.art(s) is not None):         # der Okey als Schlussstein zählt doppelt
            a=self.art(s)
            if a in gesehen:continue
            gesehen.add(a)
            if self.aufgehen([x for x in hand if x!=s]):return bytes([4,s])
        return bytes([3,self.wurf(hand,w)])
    @staticmethod
    def paare(c,j):return j+sum(n>>1 for n in c)>4
    def will(self,platz,w):
        links=self.ablage[platz-1]
        if not links:return False
        a=self.art(links[-1])
        if a is None:return True
        if w.random()<.25:return False
        c,j=self.zaehl(self.hand[platz])
        if self.paare(c,j):return c[a]==1
        alt=Loeser(c,j,False).best;c[a]+=1
        return Loeser(c,j,False).best<=alt
    def wurf(self,hand,w):
        c,j=self.zaehl(hand);paar=self.paare(c,j);frei=[max(0,2-n) for n in c];h=list(c)
        if not paar:
            for satz in Loeser(c,j,False).saetze:
                for a in satz:
                    if a is not None:h[a]-=1
        def drei(a,b):
            if h[a]:return 12 if h[b] else frei[b]*4
            if h[b]:return frei[a]*4
            return int(bool(frei[a] and frei[b]))
        def nutzen(k):
            n=k>>2;f=k&3;x,y,z=((k&~3)|(f+i&3) for i in (1,2,3));v=drei(x,y)+drei(x,z)+drei(y,z)
            for s,m in [(s,n) for s in range(max(0,n-2),min(n,11)+1)]+([(11,13)] if not n else []):
                v+=drei(*(((s+i)%13)*4+f for i in range(3) if s+i!=m))
            return v
        best=None
        for s in hand:
            k=self.art(s)
            if k is None:continue
            if paar:v=200 if h[k]>1 else 10+frei[k]*8
            elif h[k]:v=nutzen(k)>>(h[k]>1)
            else:v=200
            if v<200:v+=w.randrange(8)
            if best is None or v<best[0]:best=v,s
        return best[1] if best else hand[0]
