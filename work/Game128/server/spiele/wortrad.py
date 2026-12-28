"""Wortrad 128, Regelklasse für den Spielserver. Drei Plätze, freie Plätze spielt der Computer.

Ein Spiel (= eine Runde des Servers, von start() bis fertig) hat vier Rätsel und danach das Finale.
Geheim ist nur die Lösung. Bis das Rätsel vorbei ist, gehen hinaus: Kategorie, Lage der Buchstabenfelder
(also Länge und Wortgrenzen), Bindestriche, aufgedeckte und schon geratene Buchstaben und ob noch
Konsonanten verdeckt sind (das sagt auch das vorhandene Spiel an).

Buchstaben sind ASCII 65 bis 90, Umlaute stehen als AE, OE, UE, ß als SS. Geld ist Hi, Lo (höchstens 65535).
Die Wand hat 48 Felder, 4 Zeilen zu 12. Eine Maske sind 6 Bytes, Feld 0 ist Bit 7 im ersten Byte.
Segmente des Rades 0 bis 11: 500, 100, 300, 800, Bankrott, 200, 600, Extradreh, 1000, 250, Aussetzen, 400 Euro

Teilnehmer an Server
  1                              Rad drehen
  2, Buchstabe                   nach dem Drehen ein Konsonant, sonst ein Vokal (kaufen), im Finale die Auswahl
  3, Text                        Lösungsversuch, 1 bis 47 Zeichen A-Z, Leerzeichen, Bindestrich; es zählen nur
                                 die Buchstaben. Im Finale heißt "kein Text": aufgeben
  4, 0 oder 1                    Extradreh einsetzen: nein oder ja
Server an Teilnehmer (alle Nachrichten gehen an alle, keine enthält Geheimes)
  1, Rätsel, Anzahl, Beginner, Neu   neues Rätsel, Rätsel = Anzahl+1 ist das Finale. Neu 0: nur Wiederaufbau
  2, Kategorie, Maske Buchstaben, Maske Bindestriche     die verdeckte Wand (14 Bytes)
  3, Buchstabe, Feld, Feld, ...  geraten, steht auf diesen Feldern (kein Feld: kommt nicht vor)
  4, Platz, Phase, Zusatz        dieser Platz ist dran. Phase
                                   1 drehen, Vokal kaufen oder lösen. Zusatz 1: noch Konsonanten verdeckt,
                                     0: nur noch Vokale, sie sind dann gratis, gedreht wird nicht mehr
                                   2 Konsonant nennen (oder lösen), Zusatz = Segment
                                   3 Extradreh einsetzen, ja oder nein
                                   4 Finale, Buchstaben wählen, Zusatz = fehlende Konsonanten + 16, wenn Vokal fehlt
                                   5 Finale, lösen
  5, Platz, Segment              das Rad ist auf diesem Segment stehen geblieben
  6, 3 x Extradrehs, 3 x Rundengeld, 3 x Spielstand      (16 Bytes)
  7, Platz, Richtig, Text        Lösungsversuch dieses Platzes, im Wortlaut
  8, Platz                       setzt einen Extradreh ein und bleibt dran
  9, Platz, Gewinn               Rätsel vorbei, Gewinn 0: Finale nicht geschafft
  10, Buchstaben                 die ganze Lösung, in der Reihenfolge der Buchstabenfelder (erst wenn vorbei)
  11, Sieger, 3 x Spielstand, 3 x Geld aller Spiele in diesem Raum (je 3 Bytes)     Spiel vorbei (17 Bytes)
  12, Platz, Buchstabe           im Finale gewählt, noch nicht aufgedeckt
Gründe für abgelehnte Züge: 1 nicht am Zug, 2 unverständlich, 3 jetzt nicht möglich, 4 schon geraten,
  5 Vokal kostet 250 Euro, 6 erst drehen, 7 nach dem Drehen ein Konsonant, 8 nur noch Vokale offen,
  9 nur drei Konsonanten, 10 nur ein Vokal"""
import re
KATEGORIEN=('BEGRIFF','BERUF','ESSEN','FILM','GEGENSTAND','HOBBY','ORT','REDEWENDUNG','SPRICHWORT','TIER')
BANKROTT,AUSSETZEN,EXTRADREH=-1,-2,-3
RAD=(500,100,300,800,BANKROTT,200,600,EXTRADREH,1000,250,AUSSETZEN,400)
VOKALE='AEIOU'
RAETSEL=4               # danach kommt das Finale
VOKALPREIS,MINDESTGEWINN,FINALPREIS=250,500,5000
DREHEN,KONSONANT,FRAGE,WAHL,FINALE=1,2,3,4,5
# Kategorie|Zeile/Zeile/...  mit höchstens vier Zeilen zu zwölf Zeichen
WOERTER='''\
REDEWENDUNG|DAS KIND MIT/DEM BADE/AUSSCHUETTEN
REDEWENDUNG|JEMANDEM DIE/DAUMEN/DRUECKEN
REDEWENDUNG|AUF DEM/HOLZWEG SEIN
REDEWENDUNG|EINEN KATER/HABEN
REDEWENDUNG|DIE KATZE IM/SACK KAUFEN
REDEWENDUNG|MIT DEM/FALSCHEN/FUSS/AUFSTEHEN
REDEWENDUNG|OEL INS/FEUER/GIESSEN
REDEWENDUNG|DIE NASE/VOLL HABEN
REDEWENDUNG|IM SIEBTEN/HIMMEL
REDEWENDUNG|EINE/EXTRAWURST/BRATEN
REDEWENDUNG|DA LIEGT DER/HUND/BEGRABEN
REDEWENDUNG|JEMANDEM/EINEN BAEREN/AUFBINDEN
REDEWENDUNG|TOMATEN AUF/DEN OHREN
REDEWENDUNG|DIE KIRCHE/IM DORF/LASSEN
REDEWENDUNG|ZWEI FLIEGEN/MIT EINER/KLAPPE
REDEWENDUNG|HALS- UND/BEINBRUCH
REDEWENDUNG|DAS BLAUE/VOM HIMMEL
REDEWENDUNG|AUF ZACK/SEIN
REDEWENDUNG|NUR BAHNHOF/VERSTEHEN
REDEWENDUNG|DEN FADEN/VERLIEREN
SPRICHWORT|WER ZULETZT/LACHT LACHT/AM BESTEN
SPRICHWORT|ALLER ANFANG/IST SCHWER
SPRICHWORT|LUEGEN HABEN/KURZE BEINE
SPRICHWORT|OHNE FLEISS/KEIN PREIS
SPRICHWORT|DER APFEL/FAELLT NICHT/WEIT VOM/STAMM
SPRICHWORT|REDEN IST/SILBER/SCHWEIGEN/IST GOLD
SPRICHWORT|ENDE GUT/ALLES GUT
SPRICHWORT|UEBUNG MACHT/DEN MEISTER
SPRICHWORT|GETEILTE/FREUDE IST/DOPPELTE/FREUDE
SPRICHWORT|WAS DU HEUTE/KANNST/BESORGEN
SPRICHWORT|STILLE/WASSER SIND/TIEF
SPRICHWORT|HUNDE DIE/BELLEN/BEISSEN/NICHT
SPRICHWORT|KOMMT ZEIT/KOMMT RAT
SPRICHWORT|AUS DEN/AUGEN AUS/DEM SINN
SPRICHWORT|DER KLUEGERE/GIBT NACH
SPRICHWORT|NEUE BESEN/KEHREN GUT
ESSEN|SCHWARZ-/WAELDER/KIRSCHTORTE
ESSEN|KARTOFFEL-/SALAT
ESSEN|BRATWURST/MIT SENF
ESSEN|LEBKUCHEN
ESSEN|SAUERBRATEN
ESSEN|PFANNKUCHEN
ESSEN|ERBSENSUPPE
ESSEN|ROTE GRUETZE
ESSEN|BIENENSTICH
ESSEN|LAUGENBREZEL
ESSEN|FISCH-/BROETCHEN
ESSEN|GULASCHSUPPE
ESSEN|SPAGHETTI/BOLOGNESE
ESSEN|APFELKUCHEN
ESSEN|MAULTASCHEN
ESSEN|KARTOFFEL-/PUFFER
ESSEN|STRAMMER MAX
ESSEN|WIENER/SCHNITZEL
ESSEN|SCHOKOLADEN-/PUDDING
TIER|NILPFERD
TIER|GOLDFISCH
TIER|ELEFANT
TIER|SCHMETTER-/LING
TIER|MEER-/SCHWEINCHEN
TIER|KROKODIL
TIER|PINGUIN
TIER|FLEDERMAUS
TIER|REGENWURM
TIER|GIRAFFE
TIER|SEEPFERDCHEN
TIER|MARIENKAEFER
TIER|EISBAER
TIER|WASCHBAER
TIER|KAENGURU
TIER|SCHILDKROETE
TIER|DROMEDAR
TIER|HAMSTER
BERUF|SCHORNSTEIN-/FEGER
BERUF|FEUERWEHR-/MANN
BERUF|BAECKER-/MEISTERIN
BERUF|TIERARZT
BERUF|BRIEF-/TRAEGERIN
BERUF|LOKFUEHRER
BERUF|ZAHNAERZTIN
BERUF|KAPITAEN
BERUF|ASTRONAUTIN
BERUF|GAERTNER
BERUF|DACHDECKER
BERUF|POLIZISTIN
BERUF|FRISEUR
BERUF|KONDITOR
BERUF|ARCHITEKTIN
BERUF|PROGRAM-/MIERER
ORT|BRANDEN-/BURGER TOR
ORT|SCHLOSS NEU-/SCHWANSTEIN
ORT|BODENSEE
ORT|HAMBURGER/HAFEN
ORT|ZUGSPITZE
ORT|INSEL RUEGEN
ORT|SCHWARZWALD
ORT|EIFFELTURM
ORT|KOELNER DOM
ORT|LUENEBURGER/HEIDE
ORT|FREIZEITPARK
ORT|BAHNHOF
ORT|SPIELPLATZ
ORT|WOCHENMARKT
ORT|LEUCHTTURM
ORT|SCHWIMMBAD
GEGENSTAND|REGENSCHIRM
GEGENSTAND|STAUBSAUGER
GEGENSTAND|TASCHENLAMPE
GEGENSTAND|KAFFEE-/MASCHINE
GEGENSTAND|SCHREIB-/MASCHINE
GEGENSTAND|FERN-/BEDIENUNG
GEGENSTAND|WAESCHE-/KLAMMER
GEGENSTAND|KORKENZIEHER
GEGENSTAND|SCHAUKEL-/STUHL
GEGENSTAND|DISKETTEN-/LAUFWERK
GEGENSTAND|JOYSTICK
GEGENSTAND|ZAHNBUERSTE
GEGENSTAND|SANDUHR
GEGENSTAND|GARTENZWERG
GEGENSTAND|NAEHMASCHINE
GEGENSTAND|HEIMCOMPUTER
HOBBY|MODELL-/EISENBAHN
HOBBY|ANGELN AM/SEE
HOBBY|SCHACH/SPIELEN
HOBBY|FAHRRAD/FAHREN
HOBBY|KREUZWORT-/RAETSEL
HOBBY|GITARRE/SPIELEN
HOBBY|BERGWANDERN
HOBBY|PUZZLE LEGEN
HOBBY|KUCHEN/BACKEN
HOBBY|SEGELFLIEGEN
HOBBY|TAUCHEN
HOBBY|FOTO-/GRAFIEREN
HOBBY|STRICKEN
HOBBY|ZEICHNEN
HOBBY|TISCHTENNIS
HOBBY|VIDEOSPIELE
FILM|DAS BOOT
FILM|LOLA RENNT
FILM|METROPOLIS
FILM|NOSFERATU
FILM|DIE/UNENDLICHE/GESCHICHTE
FILM|DER SCHUH/DES MANITU
FILM|GOOD BYE/LENIN
FILM|DAS WUNDER/VON BERN
FILM|DIE/FEUERZANGEN-/BOWLE
FILM|EMIL UND DIE/DETEKTIVE
FILM|DAS/FLIEGENDE/KLASSEN-/ZIMMER
FILM|DAS DOPPELTE/LOTTCHEN
BEGRIFF|SOMMERFERIEN
BEGRIFF|GEBURTSTAGS-/FEIER
BEGRIFF|WEIHNACHTS-/MARKT
BEGRIFF|FEUERWERK
BEGRIFF|REGENBOGEN
BEGRIFF|SONNEN-/FINSTERNIS
BEGRIFF|STERN-/SCHNUPPE
BEGRIFF|HITZEWELLE
BEGRIFF|SCHNEEBALL-/SCHLACHT
BEGRIFF|LOTTOGEWINN
BEGRIFF|HOCHZEITS-/TORTE
BEGRIFF|TASCHENGELD
BEGRIFF|HAUSAUFGABEN
BEGRIFF|FRUEHJAHRS-/PUTZ
BEGRIFF|KAFFEE-/KLATSCH
BEGRIFF|FEIERABEND
REDEWENDUNG|JETZT GEHT/ES UM DIE/WURST
REDEWENDUNG|DEN KOPF IN/DEN SAND/STECKEN
REDEWENDUNG|WIE AUS/EIMERN/GIESSEN
REDEWENDUNG|DAS FUENFTE/RAD AM WAGEN
REDEWENDUNG|MIT KANONEN/AUF SPATZEN
REDEWENDUNG|EIN BRETT/VOR DEM KOPF
REDEWENDUNG|PERLEN VOR/DIE SAEUE
REDEWENDUNG|SCHNEE VON/GESTERN
REDEWENDUNG|UEBER DEN/WOLKEN/SCHWEBEN
REDEWENDUNG|LEERES STROH/DRESCHEN
REDEWENDUNG|AUF GROSSEM/FUSS LEBEN
REDEWENDUNG|DIE FLINTE/INS KORN/WERFEN
REDEWENDUNG|DEN BRATEN/RIECHEN
REDEWENDUNG|GRUENE WELLE/HABEN
SPRICHWORT|VIELE KOECHE/VERDERBEN/DEN BREI
SPRICHWORT|KLEINVIEH/MACHT AUCH/MIST
SPRICHWORT|WO EIN WILLE/IST IST EIN/WEG
SPRICHWORT|SCHERBEN/BRINGEN/GLUECK
SPRICHWORT|DER TON/MACHT DIE/MUSIK
SPRICHWORT|GUT DING/WILL WEILE/HABEN
SPRICHWORT|GLEICH UND/GLEICH/GESELLT SICH
ESSEN|ZWETSCHGEN-/KNOEDEL
ESSEN|GRUENKOHL/MIT PINKEL
ESSEN|LINSEN MIT/SPAETZLE
ESSEN|MARMORKUCHEN
ESSEN|HIMBEEREIS
ESSEN|LABSKAUS
ESSEN|RUEHREI MIT/SPECK
TIER|MAULWURF
TIER|WILDSCHWEIN
TIER|KLAPPER-/SCHLANGE
TIER|ROTKEHLCHEN
TIER|BERNHARDINER
TIER|GRASHUEPFER
BERUF|OPTIKERIN
BERUF|BALLON-/FAHRERIN
BERUF|GEIGENBAUER
BERUF|TANZLEHRERIN
BERUF|STEUERMANN
ORT|INSEL SYLT
ORT|SPREEWALD
ORT|ALTE/WINDMUEHLE
ORT|BURG HOHEN-/ZOLLERN
ORT|DACHBODEN
ORT|TEUTOBURGER/WALD
GEGENSTAND|SCHNEEKUGEL
GEGENSTAND|PLATTEN-/SPIELER
GEGENSTAND|WASSERWAAGE
GEGENSTAND|HOLLYWOOD-/SCHAUKEL
GEGENSTAND|NUSSKNACKER
HOBBY|DRACHEN/STEIGEN/LASSEN
HOBBY|PILZE/SAMMELN
HOBBY|SCHLITTSCHUH/LAUFEN
HOBBY|MUENZEN/SAMMELN
FILM|DER BLAUE/ENGEL
FILM|DAS LEBEN/DER ANDEREN
FILM|FACK JU/GOEHTE
FILM|DREI/HASELNUESSE
BEGRIFF|MUSKELKATER
BEGRIFF|KLASSENFAHRT
BEGRIFF|NORDLICHT
BEGRIFF|POLTERABEND
BEGRIFF|FLOHMARKT'''
def wand(zeilen):
    """Die 48 Felder: höchstens zwei Zeilen stehen in der Mitte, jede Zeile ist zentriert"""
    f=[' '*12]*4;oben=0 if len(zeilen)>2 else 1
    for i,z in enumerate(zeilen):f[oben+i]=(' '*((12-len(z))//2)+z).ljust(12)
    return ''.join(f)
LISTE=[(KATEGORIEN.index(k),wand(z.split('/'))) for k,z in (w.split('|') for w in WOERTER.split('\n') if w)]
def nur(text):return ''.join(c for c in text if 'A'<=c<='Z')
def maske(felder):
    n=sum(1<<(47-f) for f in felder);return n.to_bytes(6,'big')
class Falsch(Exception):
    def __init__(self,grund):super().__init__(grund);self.grund=grund
class Tisch:
    spiel='WORTRAD'
    plaetze=(3,)
    def __init__(self,anzahl,zufall):
        self.anzahl,self.zufall=anzahl,zufall;self.punkte=[0]*anzahl;self.fertig=True
        self.stapel=[]                                  # noch nicht gespielte Rätsel, kein Begriff zweimal im selben Raum
        self.start_leer()
    def start_leer(self):
        n=self.anzahl
        self.geld=[0]*n;self.stand_=[0]*n;self.extra=[0]*n
        self.nr=self.beginner=self.dran=self.phase=self.segment=0
        self.kat=0;self.text=' '*48;self.geraten='';self.wahl='';self.ende=None
    # ---- Nachrichten
    def m_raetsel(self,neu):return bytes([1,self.nr,RAETSEL,self.beginner,neu])
    def m_wand(self):
        return bytes([2,self.kat])+maske(i for i,c in enumerate(self.text) if 'A'<=c<='Z')+maske(i for i,c in enumerate(self.text) if c=='-')
    def m_buchstabe(self,b):return bytes([3,ord(b),*(i for i,c in enumerate(self.text) if c==b)])
    def m_dran(self):
        z=0
        if self.phase==DREHEN:z=int(self.konsonanten())
        elif self.phase==KONSONANT:z=self.segment
        elif self.phase==WAHL:z=3-self.zahl_k()+(0 if any(b in VOKALE for b in self.wahl) else 16)
        return bytes([4,self.dran,self.phase,z])
    def m_geld(self):return bytes([6,*self.extra])+b''.join(g.to_bytes(2,'big') for g in self.geld+self.stand_)
    def m_ende(self):
        return bytes([11,self.dran])+b''.join(g.to_bytes(2,'big') for g in self.stand_)+b''.join(min(p,0xffffff).to_bytes(3,'big') for p in self.punkte)
    def m_vorbei(self,gewinn):
        self.ende=gewinn;return [bytes([9,self.dran])+gewinn.to_bytes(2,'big'),b'\x0a'+nur(self.text).encode()]
    # ---- Hilfen
    def offen(self):return [c for c in self.text if 'A'<=c<='Z' and c not in self.geraten]
    def konsonanten(self):return any(c not in VOKALE for c in self.offen())
    def zahl_k(self):return sum(b not in VOKALE for b in self.wahl)
    def neues_raetsel(self,beginner):
        if not self.stapel:self.stapel=list(range(len(LISTE)));self.zufall.shuffle(self.stapel)
        self.kat,self.text=LISTE[self.stapel.pop()]
        self.nr+=1;self.beginner=self.dran=beginner;self.phase=DREHEN;self.geraten=self.wahl='';self.ende=None
        self.geld=[0]*self.anzahl
        out=[self.m_raetsel(1),self.m_wand(),self.m_geld()]
        if self.nr>RAETSEL:
            self.phase=WAHL;self.geraten='ENRSTL'
            out+=[self.m_buchstabe(b) for b in self.geraten]
        return out+[self.m_dran()]
    def naechster(self):
        """Der Zug ist verloren. Mit Extradreh wird erst gefragt"""
        if self.extra[self.dran]:self.phase=FRAGE
        else:self.dran=(self.dran+1)%self.anzahl;self.phase=DREHEN
    def gutschrift(self,gewinn):
        self.stand_[self.dran]=min(65535,self.stand_[self.dran]+gewinn);self.punkte[self.dran]+=gewinn
    # ---- Schnittstelle
    def start(self,erster):
        self.start_leer();self.fertig=False;self.erster=erster
        return [(None,d) for d in self.neues_raetsel(erster)]
    def zug(self,platz,daten):
        if self.fertig or platz!=self.dran:raise Falsch(1)
        if not daten or daten[0] not in (1,2,3,4):raise Falsch(2)
        out=(self.z_drehen,self.z_buchstabe,self.z_loesen,self.z_extra)[daten[0]-1](daten[1:])
        return [(None,d) for d in out]
    def z_drehen(self,rest):
        if rest:raise Falsch(2)
        if self.phase==KONSONANT:raise Falsch(7)
        if self.phase!=DREHEN:raise Falsch(3)
        if not self.konsonanten():raise Falsch(8)
        self.segment=self.zufall.randrange(12);wert=RAD[self.segment];out=[bytes([5,self.dran,self.segment])]
        if wert>0:self.phase=KONSONANT
        elif wert==EXTRADREH:self.extra[self.dran]=min(9,self.extra[self.dran]+1)
        else:
            if wert==BANKROTT:self.geld[self.dran]=0
            self.naechster()
        if wert<0:out.append(self.m_geld())
        return out+[self.m_dran()]
    def z_buchstabe(self,rest):
        if len(rest)!=1 or not 65<=rest[0]<=90:raise Falsch(2)
        b=chr(rest[0]);vokal=b in VOKALE
        if self.phase==WAHL:return self.waehlen(b,vokal)
        if self.phase not in (DREHEN,KONSONANT):raise Falsch(3)
        if b in self.geraten:raise Falsch(4)
        preis=0
        if self.phase==KONSONANT:
            if vokal:raise Falsch(7)
        else:
            if not vokal:raise Falsch(6 if self.konsonanten() else 8)
            if self.konsonanten():
                preis=VOKALPREIS
                if self.geld[self.dran]<preis:raise Falsch(5)
        self.geld[self.dran]-=preis;self.geraten+=b;n=self.text.count(b)
        if n:
            if not vokal:self.geld[self.dran]=min(65535,self.geld[self.dran]+n*RAD[self.segment])
            self.phase=DREHEN
        out=[self.m_buchstabe(b),self.m_geld()]
        if not n:self.naechster()
        return out+[self.m_dran()]
    def waehlen(self,b,vokal):
        if b in self.geraten or b in self.wahl:raise Falsch(4)
        if vokal and any(w in VOKALE for w in self.wahl):raise Falsch(10)
        if not vokal and self.zahl_k()==3:raise Falsch(9)
        self.wahl+=b;out=[bytes([12,self.dran,ord(b)])]
        if len(self.wahl)==4:
            self.geraten+=self.wahl;out+=[self.m_buchstabe(w) for w in self.wahl];self.phase=FINALE
        return out+[self.m_dran()]
    def z_loesen(self,rest):
        if self.phase not in (DREHEN,KONSONANT,FINALE):raise Falsch(3)
        if len(rest)>47 or any(not (65<=c<=90 or c in b' -') for c in rest):raise Falsch(2)
        text=nur(rest.decode('ascii'))
        if not text and (rest or self.phase!=FINALE):raise Falsch(2)
        finale=self.phase==FINALE;richtig=text==nur(self.text)
        out=[bytes([7,self.dran,richtig])+rest[:45]]
        if not richtig and not finale:
            self.naechster();return out+[self.m_dran()]
        gewinn=0
        if richtig:gewinn=FINALPREIS if finale else max(MINDESTGEWINN,self.geld[self.dran])
        self.gutschrift(gewinn);self.geld=[0]*self.anzahl
        out+=self.m_vorbei(gewinn);out.append(self.m_geld())
        if finale:self.fertig=True;return out+[self.m_ende()]
        if self.nr==RAETSEL:beginner=self.stand_.index(max(self.stand_))        # ins Finale kommt, wer vorn liegt
        else:beginner=(self.erster+self.nr)%self.anzahl
        return out+self.neues_raetsel(beginner)
    def z_extra(self,rest):
        if len(rest)!=1 or rest[0]>1:raise Falsch(2)
        if self.phase!=FRAGE:raise Falsch(3)
        if rest[0]:
            self.extra[self.dran]-=1;self.phase=DREHEN
            return [bytes([8,self.dran]),self.m_geld(),self.m_dran()]
        self.dran=(self.dran+1)%self.anzahl;self.phase=DREHEN
        return [self.m_dran()]
    def computer(self,platz):
        """Sieht nur, was alle sehen: die Wand mit den offenen Feldern und die geratenen Buchstaben. Er kennt die
        Begriffe des Spiels wie ein geübter Spieler und löst erst, wenn genau einer passt und wenig fehlt."""
        if self.fertig or platz!=self.dran:return None
        if self.phase==FRAGE:return b'\x04\x01'
        sicht=''.join('?' if 'A'<=c<='Z' and c not in self.geraten else c for c in self.text)
        zu=sicht.count('?');würfel=(zu*7+len(self.geraten)*13+self.nr*5+self.geld[platz]//50+platz)%100
        if self.phase==WAHL:
            reihe='DHGCMBFKWZPVJYXQ' if self.zahl_k()<3 else 'AIOU'
            return bytes([2,ord(next(b for b in reihe if b not in self.wahl))])
        konsonanten=self.konsonanten()
        if zu<=(6 if self.phase==FINALE else 3) or not konsonanten and zu<=5:
            passt=[t for k,t in LISTE if k==self.kat and all(s==c if s!='?' else 'A'<=c<='Z' and c not in self.geraten for s,c in zip(sicht,t))]
            if len(passt)==1:return b'\x03'+' '.join(passt[0].split()).encode()
        if self.phase==FINALE:return b'\x03'
        frei=lambda reihe:[b for b in reihe if b not in self.geraten]
        k,v=frei('NRSTHDLGCMBFKWZPVJYXQ'),frei('EAIUO')
        if self.phase==KONSONANT:return bytes([2,ord(k[würfel%2 if len(k)>1 else 0])])
        if konsonanten and not (v and self.geld[platz]>=VOKALPREIS and würfel%3==0):return b'\x01'
        return bytes([2,ord(v[0])])
    def stand(self,platz):
        out=[self.m_raetsel(0),self.m_wand(),*(self.m_buchstabe(b) for b in self.geraten),self.m_geld()]
        if self.phase==WAHL:out+=[bytes([12,self.dran,ord(b)]) for b in self.wahl]
        if self.fertig:
            return [*out,*([] if self.ende is None else [bytes([9,self.dran])+self.ende.to_bytes(2,'big'),b'\x0a'+nur(self.text).encode(),self.m_ende()])]
        return out+[self.m_dran()]
