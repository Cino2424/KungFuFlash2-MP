# GAME128: Kurzanleitung für Spiele aus anderen Chats

Ein C128 (Commodore 128, nativer Modus) spielt über WLAN mit Browsern und anderen C128. Der C128 hat dafür ein Steckmodul (Kung Fu Flash 2) mit einem ESP32. Auf einem Rechner im Heimnetz läuft der Spielserver `spiel.py` (Python, nur Standardbibliothek). Er verwaltet Räume, Namen, Chat und Wiederverbindung.

## 1. Was es gibt und was nicht

| Funktion | Stand |
|---|---|
| Titelbild mit Einzelspieler und Mehrspieler, Host und Client | **vorhanden**, `titel.h`, im Emulator geprüft |
| Raum mit Passwort, das der Host vorgibt | vorhanden, im Emulator geprüft. Braucht einen Spielserver mit Stand ab 27.12.2026 abends |
| Räume, Namen, Chat, Revanche, Wiederverbindung ohne verlorene Nachrichten | vorhanden. Züge und Wiederverbindung am echten C128 geprüft, Räume und Chat bisher nur im Emulator |
| 2 bis 8 Teilnehmer in einem Raum | vorhanden, im Emulator mit vier Plätzen geprüft. Verlässt einer den Raum, endet ohne Regelklasse die Runde für alle |
| Mehrere verschiedene Spiele gleichzeitig | vorhanden, die Kennung trennt sie |
| Geheime Karten, Steine oder Wörter | **mit Regelklasse vorhanden**, im Emulator geprüft |
| Server mischt, verteilt, prüft Züge | **mit Regelklasse vorhanden**, im Emulator geprüft |
| Computer auf freien Plätzen, Übernahme eines verlassenen Platzes | **mit Regelklasse vorhanden**, im Emulator geprüft |
| Eigene Webseite je Spiel | **mit Regelklasse vorhanden** |
| Mitspieler aus dem Internet: Adresse oder Name, Port und Einladung | vorhanden, nur im Emulator geprüft |
| Highscores, Profile | fehlt und ist hier kein Thema |

Die vier Punkte mit „**mit Regelklasse vorhanden**“ erledigt der Server **im Hauptprojekt**. Dafür braucht es von dir eine Regelklasse nach Abschnitt 3 und eine Webseite nach Abschnitt 4. Ändere und liefere keinen eigenen Server.

## 2. C128-Seite

`titel.h` und `net.h` beschreiben alle Funktionen, `muster.c` ist ein vollständiges kleines Spiel mit Titelbild, Einzelspieler und Mehrspieler. Es zeigt die Betriebsart ohne Regelklasse, in der Spieler einander direkt schreiben. **Mit Regelklasse ist manches anders, siehe unten.**

### Titelbild, für jedes Spiel gleich

Schreib keine eigenen Seiten für Adresse, Namen oder Räume, `titel.c` hat sie alle:

1. **Titelbild:** `1` Einzelspieler, `2` Mehrspieler, `Q` Ende
2. **Mehrspieler:** `H` Host oder `C` Client
3. **Angaben:** Spielserver (IP oder Name), Port, eigener Name, Passwort, Einladung. Der Host gibt das Passwort vor und eröffnet damit einen Raum. Der Client sieht die offenen Räume, wählt einen aus und kommt nur mit dem Passwort des Hosts hinein. Ohne Passwort ist der Raum für alle offen.

```c
int main(void){
    byte m;
    titel_an();                                     /* Adresse aus C128.TXT, 80 Zeichen, 1 MHz */
    while((m=titel("OKEY","OKEY",4))!=TITEL_ENDE){  /* Anzeigename, Kennung, Plätze */
        if(m==TITEL_ALLEIN)allein();                /* ohne Netz, keine net_-Funktion aufrufen */
        else online();                              /* schon im Raum: gleich net_poll(), zuerst kommt NET_PLAYER */
    }
    titel_aus();
    return 0;
}
```

- `online()` und `allein()` kehren einfach zurück, wenn der Spieler aufhört. `titel()` trennt die Verbindung und stellt Bild, Farben und Zeichensatz wieder her. Mit `titel_meldung="..."` vorher erscheint dort eine Zeile, zum Beispiel warum die Partie zu Ende ist.
- `net_config`, `net_find`, `net_open`, `net_host`, `net_enter`, `net_rooms` und `net_close` ruft `titel.c` auf, das Spiel nicht. `titel_name` ist der eigene Name, `titel_raum` der Raum, `titel_passwort` das Passwort. Zeig dem Host beim Warten den Raumnamen: Heißen zwei gleich, hängt der Server eine Zahl an.
- **Einzelspieler läuft ganz ohne Netz**, auch ohne ESP32. Er braucht deshalb Regeln und Computergegner im C128-Programm. Ist das vorhandene Spiel schon ein Einzelspieler, bleibt es dort, wie es ist.
- Schreibt das Spiel als Einzelspieler selbst in den VDC, vorher `titel_bild(1)` aufrufen. Die Fernsteuerung wartet dann, bis `titel()` wieder läuft.
- Das Passwort gilt nur für diesen Raum und geht ohne Einladung unverschlüsselt über die Leitung. Niemand soll ein echtes Passwort nehmen. Es hat höchstens 12 Zeichen, Groß- und Kleinschreibung zählt nicht. Nach acht falschen Versuchen ist fünf Minuten Pause.

### Bibliothek

- Gebaut wird mit cc65: `sh build.sh muster.c MUSTER` oder `sh build.sh <spiel>.c <NAME>`. Es entsteht ein BASIC-startbares PRG ab `$1C01`, nur für den C128-Modus. Mit einem dritten Wort `c64` entsteht ein PRG für den C64 mit FujiNet am seriellen Bus, dann ohne `titel.h` und mit eigener Abfrage der Adresse.
- **Keine Adresse fest einbauen.** `titel_an()` holt sie aus dem laufenden REMOTE128 oder aus `C128.TXT` auf der Karte, der Spieler kann sie ändern.
- Die Kennung hat bis 8 Großbuchstaben oder Ziffern und ist dieselbe wie in der Regelklasse.
- `net_poll()` ständig in der Hauptschleife aufrufen, es liefert ein Ereignis je Aufruf. Nie in `cgetc()` warten, sondern `cbm_k_getin()` nehmen. Ein Aufruf spricht jedes Mal mit dem ESP32. Rechne vorsichtig mit einigen Hundertstelsekunden (Schätzung, nicht gemessen), beim erneuten Einwählen mit mehreren Sekunden. Am echten C128 dauerte die langsamste Bestätigung eines Zuges 0,55 bis 0,68 s. Das reicht für Spiele mit Zügen, nicht für Action.
- `NET_OFFLINE` und `NET_AWAY`: nur anzeigen und warten. `NET_ONLINE` und `NET_BACK`: es geht weiter, Versäumtes kommt von selbst nach. `NET_LEFT`: dieser Teilnehmer ist endgültig weg. `NET_ENDED`: zurück zu `titel()`.
- `net_send(daten,n)`: 1 bis 48 Bytes, kommt genau einmal und in der richtigen Reihenfolge an. 0 heißt: zu viel unbestätigt, später noch einmal.
- `titel_aus()` vor jedem Programmende aufrufen, auch bei Fehlern. Es trennt auch die Verbindung.

**Mit Regelklasse** (die Bibliothek bleibt dabei gleich):

- `net_send()` geht nur an den Server. Er prüft den Zug und schickt jedem, was er sehen darf. Diese Nachrichten kommen als `NET_DATA` mit `net_from==255`.
- Den eigenen Zug erst zeichnen, wenn die Antwort da ist. Beginnt sie mit 255, war der Zug nicht erlaubt, das zweite Byte ist der Grund.
- `net_again()` in einem wartenden Raum füllt die freien Plätze mit Computern und beginnt. Nach einer Runde meldet es wie bisher bereit.
- Geht jemand, kommt `NET_LEFT` und danach `NET_PLAYER` für denselben Platz mit dem Namen des Computers. Die Runde läuft weiter.
- `NET_REFUSED` mitten im Spiel: Die Regelklasse hatte einen Fehler, der Raum ist geschlossen. Zurück zu `titel()`.

**Speicher und Technik:**

- Platz von `$1C01` bis `$BFFF`, davon 2 KB Stapel, rund 40 KB. Bibliothek und Titelbild brauchen zusammen rund 15 KB, es bleiben etwa 25 KB.
- Tabu für das Spiel: `$1300` bis `$1BFF`, `$0C00` bis `$0DFF`, `$03E4` bis `$03EE`, die Vektoren `$0316`, `$0328`, `$0A00` und `$DE00` bis `$DFFF`, davon ausgenommen die REU-Register `$DF00` bis `$DF1F`. Dort sitzen die Fernsteuerung REMOTE128 und das Steckmodul. `$FA` bis `$FE` benutzt die Bibliothek. Lädt das Spiel Dateien nach, bleiben auch `$0B00` bis `$0BFF` und `$FB00` bis `$FEFF` in Bank 0 frei: Dort sitzt das Laufwerk des KFF2, wenn das Spiel ab Firmware 2.T8 aus dessen Menü startet.
- **Wird der Platz knapp**, in dieser Reihenfolge. Diese drei gibt es an jedem C128DCR:
  1. Grafik und Daten in RAM-Bank 1 ab `$2000` laden (KERNAL `SETBNK`) und von dort holen.
  2. Den Videospeicher nutzen, im C128DCR 64 KB.
  3. Das Spiel in Programme teilen. Der Mitspieler startet trotzdem nur eines, und das Titelbild lädt den gewählten Teil nach. So macht es Okey: Titelbild mit Einzelspieler in einem Teil, Mehrspieler im anderen. `titel_ab=1` lässt dann die erste Seite von `titel()` weg.
- **REU:** Sie darf ab KFF2-Firmware 2.T7 eingeschaltet sein und auch während des Mehrspielers benutzt werden, mit `reu.h` (`reu_there()`, `reu()`). Sie ist freiwillig: Nicht jeder Mitspieler hat eine, ohne sie muss das Spiel genauso laufen, höchstens langsamer. Eigene Routinen übertragen nur bei 1 MHz und mit gesperrten Interrupts. Mit älterer Firmware muss die REU aus sein, sonst fehlt das Netz.
- Musik und Daten unter `$1C00` liegen oft im Bereich der Fernsteuerung. Wer den Platz trotzdem braucht, muss REMOTE128 vorher mit `SYS 4867` abmelden und `$1300` bis `$1BFF` am Ende wiederherstellen.
- Im Mehrspieler ist die Fernsteuerung getrennt, danach wählt sie sich von selbst wieder ein. Es gibt nur eine Verbindung.
- Eigene Interrupt-Routine: erst einhängen, wenn `titel()` zurück ist, an die alte weiterreichen (sonst steht die Uhr `$A0` bis `$A2`, an der die Bibliothek ihre Zeiten misst) und vor dem nächsten `titel()` oder `titel_aus()` wieder aushängen.
- Eigene VDC-Zugriffe nur im Mehrspieler oder nach `titel_bild(1)`. Sonst `conio.h` oder KERNAL, weil REMOTE128 den VDC im Interrupt liest.
- Text ist PETSCII, die Bibliothek wandelt Namen, Räume und Chat um. `net_data` in `NET_DATA` bleibt roh. Keine Umlaute und keine türkischen Sonderzeichen auf dem C128, also ae, oe, ue, ss und s, g, i, c. Der Server verschluckt das türkische ı in Namen, vorher in i umwandeln.

**Andere Ausgangslage:** Für BASIC 7.0 gibt es keine Anbindung. Assembler geht nur, wenn sich der Code mit ca65 und der cc65-Laufzeit linken lässt. Auf dem C64 geht die Bibliothek nur mit einem FujiNet am seriellen Bus, bisher nur im Emulator geprüft. Für BASIC und fremden Assembler ist ein neues C-Programm für den C128 mit denselben Regeln der sichere Weg.

## 3. Regelklasse für den Server

`regeln_beispiel.py` ist ein vollständiges Muster mit geheimen Karten. `python3 pruefen.py <spiel>.py` spielt damit viele Partien und meldet Verstöße gegen diese Regeln.

```python
class Tisch:
    spiel='OKEY'          # Kennung wie bei net_open
    plaetze=(4,)          # erlaubte Teilnehmerzahlen
    def __init__(self,anzahl,zufall)   # zufall: random.Random, einzige Quelle für Zufall
    def start(self,erster)             # neue Runde -> Nachrichten
    def zug(self,platz,daten)          # Zug eines Teilnehmers -> Nachrichten, sonst raise Falsch(grund)
    def computer(self,platz)           # Zug für diesen Platz als bytes, None wenn er nicht dran ist
    def stand(self,platz)              # Nachrichten (nur bytes), mit denen dieser Platz sein Bild neu aufbaut
    fertig                             # True, wenn die Runde vorbei ist
    punkte                             # Liste, Gesamtpunkte je Platz über alle Runden
```

- „Nachrichten“ ist eine Liste aus `(an, daten)`. `an` ist ein Platz ab 0 oder `None` für alle, `daten` sind 1 bis 48 Bytes.
- Das erste Byte nennt die Art der Nachricht, 1 bis 254. 255 gehört dem Server für abgelehnte Züge. Schreib alle Nachrichten in beide Richtungen als Tabelle an den Dateianfang.
- **Geheimes geht nur an den, der es sehen darf.** Auch Kartenzahlen, Reihenfolgen und `stand()` darauf prüfen. Der Server schickt nie mehr, als die Klasse ihm gibt.
- `zug()` glaubt dem Teilnehmer nichts: Platz an der Reihe, Länge, Wertebereich, Besitz der Karte, Regeln. Bei `Falsch(grund)` (Zahl 0 bis 255) darf sich nichts geändert haben.
- `computer()` benutzt nur, was dieser Platz wissen darf, und ändert den Spielstand nicht. Sein Zug geht danach durch `zug()`.
- Keine Dateien, kein Netz, keine Uhr, kein Warten, keine Fremdpakete. Ein Aufruf bleibt deutlich unter 0,2 s, der Server läuft auf einem Raspberry Pi.
- Zeitlimits je Zug sind nicht vorgesehen. Gleichzeitige Züge mehrerer Teilnehmer sind erlaubt, `zug()` entscheidet in der Reihenfolge des Eintreffens.

## 4. Webseite für Mitspieler am Mac, Handy oder Tablet

Eine einzige HTML-Datei. Liegt `index.html` von Vier gewinnt bei, ist sie das Muster. Ohne sie gibt es außer dem Computer nur andere C128 als Gegner.

- Alles steht in der Datei: CSS und JavaScript in `<style>` und `<script>`. Der Server erlaubt keine Bilder, Schriften oder Skripte von außen und auch keine `data:`-Bilder. Grafik mit CSS, eingebettetem SVG oder Canvas. Fremden Text nur mit `textContent` einsetzen.
- `%TOKEN%` ersetzt der Server. Jeder Aufruf ist ein `POST` mit JSON (höchstens 1000 Bytes) und der Kopfzeile `X-Token`.

| Aufruf | Inhalt | Antwort |
|---|---|---|
| `/open` | `{game,name}` | `{id,name}` |
| `/poll` | `{id,n}`, n = Zahl der schon erhaltenen Ereignisse | Liste neuer Ereignisse, wartet bis zu 8 s |
| `/do` | `{id,kind,...}` | `{}` |

- `kind`: `V` Raumliste (mit `data:'1'` auch Räume mit Passwort), `H` Raum eröffnen und `K` Raum betreten, beide mit `size`, `data` (Raumname) und `passwort` (leer: keins), `J` mit `data:'*'` allein gegen Computer, `D` Zug mit `data` als Zahlenliste, `C` Chat mit `data` als Text, `R` bereit, `L` Raum verlassen, `Z` Ende.
- Ereignisse sind `[Art, Platz, Daten]`: `V` Raum (Platz = Zahl der Teilnehmer, 128 mehr mit Passwort, Daten = Name), `E` Ende der Liste, `N` Name eines Platzes, `S` Start (eigener Platz, `[Beginner, Zufallszahl, Größe]`), `D` Nachricht als Zahlenliste, `C` Chat, `O` abwesend, `B` zurück, `L` gegangen, `X` abgelehnt, Platz ist der Grund: 1 voll, 2 nicht möglich, 3 Fehler in der Regelklasse, 4 Passwort falsch, 5 Raum gibt es nicht mehr, 6 zu viele Versuche.
- Auch hier beginnt das Spiel mit Einzelspieler und Mehrspieler, danach Host und Client mit Passwort wie auf dem C128. Adresse und Port entfallen, die Seite kommt ja vom Server. Einzelspieler ist hier `J` mit `*`.
- Status 410 heißt: Der Server kennt die Sitzung nicht mehr, neu anmelden.
- Mit Regelklasse gilt dasselbe wie am C128: Nachrichten des Servers kommen mit Platz 255, `data[0]` ist die Art.

## 5. Voraussetzungen am Gerät

Steckmodul ab Firmware 2.T1 im Modus F6, für `C128.TXT` ab 2.T6. Die REU darf ab 2.T7 an bleiben, davor muss sie aus sein. Dazu ein ESP32 mit angemeldetem WLAN. Ohne Einladung läuft alles unverschlüsselt, im Heimnetz und über das Internet. Die Webseite gibt es nur im Heimnetz.
