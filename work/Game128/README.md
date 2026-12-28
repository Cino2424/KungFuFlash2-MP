# Spielserver und Baukasten

`server/spiel.py` verwaltet Räume, Namen, Chat und Wiederverbindung für Mehrspieler-Spiele am C128. Gestartet wird er mit den anderen Diensten, siehe [Anleitung](../../ANLEITUNG.md).

**Räume:** Ein Raum ist eine Partie, an der sich mehrere treffen. Es gibt keine feste Liste. Wer im Spiel „Host“ wählt, eröffnet einen Raum, die anderen treten ihm bei. Jeder Raum gehört zu einem Spiel, deshalb können verschiedene Spiele gleichzeitig laufen.

**Welche Spiele gehen:** Die Regeln für Vier gewinnt (`server/vier.py`), Okey, Batak und Wortrad (`server/spiele/`) sind schon im Server. Die Spiele selbst liegen hier nicht bei. Wer in `wortrad.py` schaut, sieht die Lösungswörter.

## Ein eigenes Spiel auf Mehrspieler umbauen

Alles Nötige liegt in `sdk/`, in einem Ordner. Gebaut wird mit [cc65](https://cc65.github.io/).

1. **[sdk/ANLEITUNG.md](sdk/ANLEITUNG.md) lesen** und `sh build.sh muster.c MUSTER` ausführen. Das Muster ist ein kleines vollständiges Spiel mit Titelbild, Einzelspieler, Host und Client.
2. **Entscheiden, wer die Regeln kennt.**
   - Zwei Spieler ohne Geheimnisse, zum Beispiel ein Brettspiel: Die C128 schicken sich die Züge direkt, am Server ist nichts zu tun. Jedes Programm prüft die Züge selbst.
   - Karten, verdeckte Steine, Computergegner auf freien Plätzen: Dazu kommt eine Regelklasse in Python wie `regeln_beispiel.py`. `python3 pruefen.py <spiel>.py` testet sie mit vielen Partien.
3. **Titelbild benutzen.** `titel()` erledigt Adresse, Name, Host, Client und Passwort. Danach kommen im Spiel nur noch `net_poll()` für Ereignisse und `net_send()` für eigene Züge.
4. **Regelklasse einlegen,** falls es eine gibt: nach `server/spiele/`, dann den Server neu starten.

Für den Umbau mit einer KI: `sdk/GAME128-SDK.txt` an den Chat anhängen und den Text aus [KI-AUFTRAG.md](sdk/KI-AUFTRAG.md) schicken.

Das Spiel muss in C oder Assembler mit cc65 gebaut sein. Für BASIC gibt es keine Anbindung. Es bleiben etwa 25 KB für das eigene Programm. Regelklassen sind normale Python-Programme mit allen Rechten des Servers, also nur welche einlegen, die man gelesen hat.
