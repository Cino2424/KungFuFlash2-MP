"""Batak für GAME128: Ihaleli Batak, vier Plätze, jeder gegen jeden, 52 Karten, 13 für jeden.

Karten sind Zahlen 0 bis 51: Farbe*13+Wert. Farben 0 Maca (Pik), 1 Kupa (Herz), 2 Sinek (Kreuz), 3 Karo.
Werte 0 = Zwei ... 8 = Zehn, 9 Bube, 10 Dame, 11 König, 12 As. Der nächste Platz ist (Platz+1)%4.
Eine Runde (start() bis fertig) ist einmal Geben mit 13 Stichen. Eine Partie sind 11 Runden, einstellbar.
255 heißt überall "keiner" oder "noch nichts". Gesamt sind immer die Punkte der laufenden Partie,
je Platz zwei Bytes, niedriges zuerst, Zweierkomplement.

Teilnehmer an Server
  1, Gebot                    bieten: 5 bis 13, 0 = passen
  2, Farbe                    Koz (Trumpf) wählen: 0 bis 3
  3, Karte                    Karte legen
  4, Rundenzahl               Länge der Partie: 3, 5, 7, 11 oder 13, nur solange deren erste Runde läuft
Server an Teilnehmer
  1, Runde, Rundenzahl, Geber, Gesamt*4                   neue Runde (an alle)
  2, Karte, Karte, ...                                    deine Hand, sortiert (geheim, nur an den Besitzer)
  3, Platz, Art, Mindestgebot                             am Zug (an alle), Art 1 bieten, 2 Koz wählen, 3 Karte legen
  4, Karte, Karte, ...                                    diese Karten darfst du legen (geheim, nur wer dran ist)
  5, Platz, Gebot                                         hat geboten, 0 = passt (an alle)
  6, Platz, Gebot, Farbe                                  spielt dieses Gebot mit diesem Koz (an alle)
  7, Platz, Gebot                                         alle haben gepasst, der Geber muss spielen (an alle)
  8, Platz, Karte                                         gelegt (an alle)
  9, Platz, Stiche*4                                      Stich gewonnen (an alle)
 10, Platz, Gebot, Sieger, Stiche*4, Punkte*4, Gesamt*4   Runde vorbei (an alle). Platz = Spieler mit dem Gebot,
                                                          Punkte dieser Runde je ein Byte Zweierkomplement,
                                                          Sieger = Bit je Platz nach der letzten Runde, sonst 0
 11, Platz, Rundenzahl                                    hat die Länge der Partie geändert (an alle)
 12, Runde, Rundenzahl, Geber, Spieler, Gebot, Koz, Gebote*4, Stiche*4, Tisch*4, Gesamt*4
                                                          ganzer offener Stand, danach folgen 2, 3, 4, 10 oder 13.
                                                          Gebote: 255 offen, 0 passt. Tisch: Karte je Platz
 13, Farbe                                                Vorschlag für Koz (geheim, nur wer wählt)
Gründe für abgelehnte Züge: 1 nicht am Zug, 2 unverständlich, 3 Gebot nicht möglich, 4 Karte nicht auf der Hand,
  5 Farbe bedienen, 6 höher spielen, 7 mit Koz stechen, 8 Rundenzahl jetzt nicht möglich"""
KEINER=255
LAENGEN=(3,5,7,11,13)
class Falsch(Exception):
    def __init__(self,grund):super().__init__(grund);self.grund=grund
def wort(l):
    return [b for v in l for b in (v&255,v>>8&255)]
class Tisch:
    spiel='BATAK'
    plaetze=(4,)
    def __init__(self,anzahl,zufall):
        self.anzahl,self.zufall=anzahl,zufall
        self.punkte=[0]*4               # über alle Runden und Partien
        self.gesamt=[0]*4               # nur die laufende Partie
        self.runde=0;self.runden=11;self.geber=0;self.fertig=True
        self.ende=None                  # Nachricht 10 der letzten Runde
        self._leer()
    def _leer(self):
        self.hand=[[] for _ in range(4)];self.laune=[0]*4
        self.art=0;self.dran=KEINER;self.gebote=[KEINER]*4;self.spieler=KEINER;self.gebot=0;self.koz=KEINER
        self.stiche=[0]*4;self._neuer_stich()
        self.gespielt=set()             # alle offen gelegten Karten
        self.blank=[set() for _ in range(4)]    # für alle erkennbar: Platz hat diese Farbe nicht mehr
    def _neuer_stich(self):
        self.tisch=[KEINER]*4;self.farbe=KEINER;self.beste=KEINER;self.vorn=KEINER;self.gestochen=False

    # ---- Runde ----
    def start(self,erster):
        if self.runde==0 or self.runde>=self.runden:self.runde=0;self.gesamt=[0]*4
        self.runde+=1;self._leer();self.ende=None
        karten=list(range(52));self.zufall.shuffle(karten)
        # Farbe aufsteigend, darin hohe Karten links
        self.hand=[sorted(karten[p*13:p*13+13],key=lambda k:(k//13,-k)) for p in range(4)]
        self.laune=[self.zufall.randrange(4) for _ in range(4)]     # Temperament der Computer beim Bieten
        self.geber=(erster-1)%4;self.dran=erster;self.art=1;self.fertig=False
        return [(None,bytes([1,self.runde,self.runden,self.geber,*wort(self.gesamt)])),
            *((p,bytes([2,*self.hand[p]])) for p in range(4)),*self._am_zug()]
    def _mindest(self):
        return self.gebot+1 if self.gebot else 5
    def _am_zug(self):
        out=[(None,bytes([3,self.dran,self.art,self._mindest() if self.art==1 else 0]))]
        if self.art==2:out.append((self.dran,bytes([13,self._bewerten(self.dran)[0]])))
        if self.art==3:out.append((self.dran,bytes([4,*self._erlaubt(self.dran)])))
        return out
    def zug(self,platz,daten):
        if self.fertig:raise Falsch(1)
        if len(daten)!=2 or not 1<=daten[0]<=4:raise Falsch(2)
        art,wert=daten
        if art==4:
            if self.runde!=1 or wert not in LAENGEN:raise Falsch(8)
            self.runden=wert;return [(None,bytes([11,platz,wert]))]
        if platz!=self.dran or art!=self.art:raise Falsch(1)
        return (self._bieten,self._waehlen,self._legen)[art-1](platz,wert)
    def _bieten(self,platz,wert):
        if wert and not self._mindest()<=wert<=13:raise Falsch(3)
        self.gebote[platz]=wert;out=[(None,bytes([5,platz,wert]))]
        if wert:self.gebot=wert;self.spieler=platz
        offen=[(platz+i)%4 for i in range(1,5) if self.gebote[(platz+i)%4]!=0]
        if not offen:
            self.spieler=self.geber;self.gebot=4;out.append((None,bytes([7,self.geber,4])))
        if self.gebot==13 or not offen or offen==[self.spieler]:self.art=2;self.dran=self.spieler
        else:self.dran=offen[0]
        return out+self._am_zug()
    def _waehlen(self,platz,wert):
        if wert>3:raise Falsch(2)
        self.koz=wert;self.art=3            # der Spieler spielt auch aus
        return [(None,bytes([6,platz,self.gebot,wert])),*self._am_zug()]
    def _legen(self,platz,karte):
        if karte not in self.hand[platz]:raise Falsch(4)
        if karte not in self._erlaubt(platz):
            f=self._pflicht(platz);raise Falsch(6 if karte//13==f else 5 if f==self.farbe else 7)
        # Erst ab hier ändert sich etwas.
        f=karte//13
        if self.farbe==KEINER:self.farbe=f
        elif f!=self.farbe:
            self.blank[platz].add(self.farbe)
            if f!=self.koz:self.blank[platz].add(self.koz)
        if self._schlaegt(karte):self.vorn=platz;self.beste=karte
        if f==self.koz!=self.farbe:self.gestochen=True
        self.tisch[platz]=karte;self.gespielt.add(karte);self.hand[platz].remove(karte)
        out=[(None,bytes([8,platz,karte]))];self.dran=(platz+1)%4
        if KEINER not in self.tisch:
            self.dran=self.vorn;self.stiche[self.vorn]+=1;out.append((None,bytes([9,self.vorn,*self.stiche])))
            self._neuer_stich()
            if not any(self.hand):return out+self._abrechnen()
        return out+self._am_zug()
    def _abrechnen(self):
        neu=[s if (s>=self.gebot if p==self.spieler else s) else -self.gebot for p,s in enumerate(self.stiche)]
        for p in range(4):self.gesamt[p]+=neu[p];self.punkte[p]+=neu[p]
        sieger=sum(1<<p for p in range(4) if self.gesamt[p]==max(self.gesamt)) if self.runde>=self.runden else 0
        self.fertig=True;self.dran=KEINER;self.art=0
        self.ende=bytes([10,self.spieler,self.gebot,sieger,*self.stiche,*(v&255 for v in neu),*wort(self.gesamt)])
        return [(None,self.ende)]

    # ---- Regeln ----
    def _schlaegt(self,karte):
        if self.beste==KEINER:return True
        if karte//13==self.beste//13:return karte>self.beste
        return karte//13==self.koz
    def _pflicht(self,platz):
        """Farbe, die dieser Platz spielen muss, sonst KEINER"""
        farben={k//13 for k in self.hand[platz]}
        if self.farbe==KEINER:return KEINER
        return self.farbe if self.farbe in farben else self.koz if self.koz in farben else KEINER
    def _erlaubt(self,platz):
        f=self._pflicht(platz)
        if f==KEINER:return list(self.hand[platz])
        passend=[k for k in self.hand[platz] if k//13==f]
        # Stichzwang, außer die bediente Farbe ist schon mit Koz gestochen
        hoeher=[k for k in passend if self._schlaegt(k)] if f==self.koz or not self.gestochen else []
        return hoeher or passend

    # ---- Computer: kennt nur die eigene Hand und was offen auf dem Tisch lag ----
    def _bewerten(self,platz):
        """(beste Trumpffarbe, höchstes Gebot), gerechnet in Viertelstichen"""
        hat=[{k%13 for k in self.hand[platz] if k//13==f} for f in range(4)];best=(-1,0)
        for t in range(4):
            v=0
            for f in range(4):
                h=hat[f];n=len(h)
                if f==t:
                    v+=(12 in h)*4+(11 in h)*(4 if n>1 else 2)+(10 in h)*(3 if n>2 else 1)+(9 in h and n>3)*2+max(0,n-3)*3
                else:
                    v+=(12 in h)*(4 if n<6 else 3)+(11 in h)*(1 if n==1 else 3 if n<6 else 2)+(10 in h and 2<n<6)
                    if len(hat[t])>3:v+=5 if n==0 else 3 if n==1 else 0
            if v>best[0]:best=(v,t)
        return best[1],min(13,(best[0]+self.laune[platz]+2)//4)
    def computer(self,platz):
        if self.fertig or platz!=self.dran:return None
        if self.art==1:
            n=self._mindest();return bytes([1,n if self._bewerten(platz)[1]>=n else 0])
        if self.art==2:return bytes([2,self._bewerten(platz)[0]])
        return bytes([3,max(self._erlaubt(platz),key=lambda k:self._wert(platz,k))])
    def _wert(self,platz,karte):
        hand=self.hand[platz];f,r=divmod(karte,13);koz=self.koz
        eigene=[sum(k//13==i for k in hand) for i in range(4)]
        weg=[sum(k//13==i for k in self.gespielt) for i in range(4)]
        fremde=13-weg[koz]-eigene[koz]                              # Trümpfe bei den anderen
        hoechste=all(k in self.gespielt or k in hand for k in range(karte+1,f*13+13))
        gefahr=f!=koz and fremde>0 and any(q!=platz and self.tisch[q]==KEINER and f in self.blank[q]
            and koz not in self.blank[q] for q in range(4))
        if self.farbe==KEINER:
            if f==koz:
                if not fremde:return 12
                if hoechste:return 62 if platz==self.spieler else 45
                return 30-r if eigene[koz]>fremde else 6-r
            if hoechste:return 66-2*(weg[f]+eigene[f])-45*gefahr
            return 24-r+5*(eigene[koz]>0 and eigene[f]<3)-10*(r==11 and eigene[f]>1)-4*gefahr
        if self._schlaegt(karte):
            v=70-r if self.tisch.count(KEINER)==1 else 64-r if hoechste and not gefahr else 48-r
            return v-2*(f==koz!=self.farbe)
        if f==koz:return 15-r
        return 30-r-10*hoechste+4*(eigene[f]==1 and eigene[koz]>0)-4*(r==11 and eigene[f]==2)

    # ---- Bild neu aufbauen ----
    def stand(self,platz):
        out=[bytes([12,self.runde,self.runden,self.geber,self.spieler,self.gebot,self.koz,*self.gebote,*self.stiche,
            *self.tisch,*wort(self.gesamt)]),bytes([2,*self.hand[platz]])]
        if self.fertig:return out+([self.ende] if self.ende else [])
        return out+[d for an,d in self._am_zug() if an in (None,platz)]
