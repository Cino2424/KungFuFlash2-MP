Gib dem Spiel aus diesem Chat einen Titelbildschirm mit **Einzelspieler** und **Mehrspieler** und mach es mehrspielerfähig. Es ist für meinen echten Commodore 128 im C128-Modus gedacht. Andere spielen an ihrem eigenen C128 über das Internet oder im Browser im Heimnetz mit.

Im Anhang ist `GAME128-SDK.txt` aus dem Projekt Kung Fu Flash 2 MP, das du nicht kennst. Darin stehen eine Anleitung und alle nötigen Dateien. Lies zuerst die ANLEITUNG vollständig und halte dich daran. Fehlt der Anhang, sag es und fang nicht an. Die Anleitung sagt auch, was der Server heute **noch nicht** kann. Erfinde keine Funktionen dazu und schreib keinen eigenen Server.

Antworte auf Deutsch. Arbeite selbstständig und frag nur, wenn du ohne meine Antwort nicht weiterkommst.

**1. Bestandsaufnahme**

Sieh dir den letzten Stand des Spiels in diesem Chat an und sag mir kurz:
- In welcher Form gibt es das C128-Spiel: C (cc65), BASIC, Assembler, oder bisher nur als Entwurf oder Mockup, etwa als Webseite?
- Welche Spielregeln und welche Variante sind umgesetzt, und was fehlt noch?
- Ist der vollständige Quelltext hier? Wenn nicht, bitte mich darum und rate nicht.

Übernimm Regeln, Aussehen und Texte des vorhandenen Spiels. Wo eine Regel fehlt, nimm die übliche und nenne sie mir.

**2. Titelbildschirm**

Er ist in allen Spielen gleich und steckt fertig in `titel.c`. Benutz ihn unverändert:

- **Einzelspieler:** das vorhandene Spiel, allein gegen den Computer, ganz ohne Netzwerk.
- **Mehrspieler als Host:** Spielserver (IP oder Name), Port, eigener Name und ein Passwort, das der Host vorgibt. Damit eröffnet er einen Raum.
- **Mehrspieler als Client:** dieselben Angaben. Er sieht die offenen Räume und kommt mit dem Passwort des Hosts hinein.

Host heißt, dass jemand den Raum eröffnet. Der Spielserver selbst läuft immer auf einem Rechner im Heimnetz (Raspberry Pi, Mac oder Windows), nie auf dem C128.

**3. Was du baust**

1. **Regelklasse** `<spiel>.py` nach Abschnitt 3 der Anleitung. Im Mehrspieler mischt, verteilt, prüft und zählt nur der Server. Jeder bekommt nur zu sehen, was er sehen darf. Freie Plätze spielt der Computer.
2. **C128-Programm** `<spiel>.c` nach Abschnitt 2, für 80 Zeichen und Tastatur, mit dem Titelbildschirm aus `titel.h`, Einzelspieler, Mehrspieler, Chat und Revanche. Nimm `muster.c` als Gerüst. Der Einzelspieler hat Regeln und Computergegner im Programm. Gibt es dort noch keinen Computergegner, schreib einen einfachen und sag es mir. Gibt es bisher nur ein Mockup, ein BASIC- oder ein Assemblerprogramm, schreib dieses Programm neu in C und nimm das vorhandene als Vorlage. Reicht der Speicher nicht, geh nach „Wird der Platz knapp“ in Abschnitt 2 vor: Bank 1, Videospeicher oder ein zweiter Teil, den das Titelbild nachlädt. Gestartet wird immer nur ein Programm. Die REU darf helfen, aber nicht Bedingung sein. Fällt trotzdem etwas weg, sag es.
3. **Webseite** `<spiel>.html` nach Abschnitt 4, damit andere am Handy oder Mac im Heimnetz mitspielen können, auch mit Einzelspieler, Host und Client. Gibt es schon ein Mockup als Webseite, nimm dessen Aussehen.

Trenne Anzeige, Einzelspieler und Netzwerk. Beide Spielarten benutzen dieselbe Anzeige. Im Mehrspieler zeigen C128 und Webseite nur, was der Server schickt, und entscheiden keine Regeln selbst.

**4. Was geheim ist**

Entscheide, was geheim ist und was der Server prüfen muss. Bei Karten sind das zum Beispiel die Hände der anderen und der Stapel, bei einem Ratespiel die Lösung.

**5. Prüfen**

- Kannst du hier Programme ausführen, dann leg die Dateien aus dem Anhang einzeln ab (oben im Anhang steht wie), führ `python3 pruefen.py <spiel>.py` aus und bau das C128-Programm mit `sh build.sh <spiel>.c <NAME>`. Zeig mir die echte Ausgabe und behebe Fehler.
- Kannst du es nicht, etwa weil cc65 fehlt, dann schreib deutlich „nicht gebaut“ oder „nicht geprüft“. Gib nichts als getestet aus, was nicht lief.
- Prüf, dass der Einzelspieler keine `net_`-Funktion aufruft und dass jeder Weg aus dem Spiel zu `titel()` zurückführt.
- Prüf von Hand, dass keine Nachricht und kein `stand()` Geheimes an andere Plätze verrät.
- Spielen mit dem echten Server geht erst auf dem Gerät. Das mache ich danach selbst.

**6. Was ich von dir zurückbekomme**

Vollständige Dateien, keine Ausschnitte, am besten zusammen als ZIP:

| Datei | Inhalt |
|---|---|
| `<spiel>.py` | Regelklasse mit Nachrichtentabelle am Anfang |
| `<spiel>.c` und weitere eigene Quelldateien | C128-Programm |
| `<NAME>.prg` | nur wenn du wirklich gebaut hast |
| `<spiel>.html` | Webseite in einer Datei |
| `<spiel>-TEST.md` | Regeln und Variante, Bedienung, Testschritte mit erwartetem Ergebnis, was geprüft ist und was nicht, bekannte Lücken |

Die Dateien aus dem Anhang lässt du unverändert und schickst sie nicht zurück. Brauchst du daran eine Änderung, beschreib sie in `<spiel>-TEST.md`. Schreib keine Adressen, Passwörter, Codes oder persönlichen Daten in die Dateien, als Beispieladresse nimm `<SERVER-ADRESSE>`.

Reicht eine Antwort nicht aus, liefere in dieser Reihenfolge: Regelklasse, C128-Programm, Webseite, Testanleitung. Sag am Ende jeder Antwort, was noch fehlt.
