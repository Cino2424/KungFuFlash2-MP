"""Muster für eine Regelklasse: Hohe Karte. Jeder hat drei geheime Karten (1 bis 52) und legt reihum eine,
die höchste gewinnt den Stich. Nach drei Stichen ist die Runde vorbei.

Teilnehmer an Server
  1, Karte                    Karte legen
Server an Teilnehmer
  1, Beginner                 neue Runde (an alle)
  2, Karte, Karte, ...        deine Karten (geheim, nur an den Besitzer)
  3, Platz, Karte             gelegt (an alle)
  4, Platz                    dieser Platz ist am Zug (an alle)
  5, Platz, Punkte je Platz   Stich gewonnen (an alle)
  6, Punkte je Platz          Runde vorbei (an alle)
Gründe für abgelehnte Züge: 1 nicht am Zug, 2 unverständlich, 3 Karte nicht auf der Hand"""
class Falsch(Exception):
    def __init__(self,grund):super().__init__(grund);self.grund=grund
class Tisch:
    spiel='HOCH'
    plaetze=(2,3,4)
    def __init__(self,anzahl,zufall):
        self.anzahl,self.zufall=anzahl,zufall;self.punkte=[0]*anzahl;self.fertig=True
        self.hand=[[] for _ in range(anzahl)];self.tisch=[];self.dran=0
    def start(self,erster):
        karten=list(range(1,53));self.zufall.shuffle(karten)
        self.hand=[sorted(karten[i*3:i*3+3]) for i in range(self.anzahl)]
        self.tisch=[];self.dran=erster;self.fertig=False
        return [(None,bytes([1,erster])),*((p,bytes([2,*self.hand[p]])) for p in range(self.anzahl)),(None,bytes([4,erster]))]
    def zug(self,platz,daten):
        if self.fertig or platz!=self.dran:raise Falsch(1)
        if len(daten)!=2 or daten[0]!=1:raise Falsch(2)
        if daten[1] not in self.hand[platz]:raise Falsch(3)
        # Erst ab hier ändert sich etwas.
        self.hand[platz].remove(daten[1]);self.tisch.append((daten[1],platz));out=[(None,bytes([3,platz,daten[1]]))]
        self.dran=(platz+1)%self.anzahl
        if len(self.tisch)==self.anzahl:
            self.dran=max(self.tisch)[1];self.punkte[self.dran]+=1;self.tisch=[]
            out.append((None,bytes([5,self.dran,*(p&255 for p in self.punkte)])))
            if not any(self.hand):
                self.fertig=True;return out+[(None,bytes([6,*(p&255 for p in self.punkte)]))]
        return out+[(None,bytes([4,self.dran]))]
    def computer(self,platz):
        """Kennt nur die eigene Hand und die offenen Karten"""
        if self.fertig or platz!=self.dran:return None
        hoch=max((k for k,_ in self.tisch),default=0);besser=[k for k in self.hand[platz] if k>hoch]
        return bytes([1,min(besser or self.hand[platz])])
    def stand(self,platz):
        return [bytes([2,*self.hand[platz]]),*(bytes([3,p,k]) for k,p in self.tisch),
            bytes([6,*(p&255 for p in self.punkte)]) if self.fertig else bytes([4,self.dran])]
