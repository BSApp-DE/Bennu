# Demo — Externe Scoring-App mit der Liga verbinden

| | |
|---|---|
| **Rolle** | Nur der Trainer zeigt (Ligaleiter-Sicht), keine Aufgabe für die Teilnehmer |
| **Dauer** | 5–10 Minuten |
| **Ziel** | Die Teilnehmer sehen, wie eine externe App Treffer digital erfasst und an die Liga zurückmeldet. |

## Ausgangszustand

```bash
./training/gruppen.sh reset 6          # nur deine Demo-Gruppe, z. B. Gruppe 1: reset 6 1
```

Der Zustand ist derselbe wie vor Übung 6: Spielplan steht, noch keine Ergebnisse.

## Ablauf der Demo

1. **Zugangscode erzeugen** (als Ligaleiter): Öffne **Durchführung → Tag 1 → App-Zugangscode**
   und generiere den Code. Er ist bis 23:59 Uhr des Folgetages gültig und lässt sich
   jederzeit neu erzeugen oder widerrufen.
2. **Code an die App:** Gib den 6-stelligen Code in der externen App ein (oder scanne den
   QR-Code vom Schusszettel, sobald in der App ein URL-Template hinterlegt ist). Die App
   tauscht ihn gegen ein Bearer-Token — ohne Benutzername/Passwort, deshalb ohne MFA.
3. **Spielplan in der App:** Die App holt die Begegnungen des Tages und die Match-IDs.
4. **Ergebnisse erfassen:** Trage in der App für eine Begegnung Pfeilwerte ein. Die App
   schreibt sie ins Backend zurück.
5. **Ergebnis in der Liga:** Öffne in der Web-App **Durchführung → Tag 1** neu (F5): Die
   Begegnung ist ausgewertet, die Tabelle hat sich geändert.
6. **QR-Code auf dem Schusszettel:** Öffne das Schusszettel-PDF noch einmal. Erst nach
   hinterlegtem URL-Template (`{match_id}` als Platzhalter) erscheint dort ein QR-Code, der
   pro Begegnung direkt in die App führt; ohne Template bleibt der Zettel „sauber“.

## Sicherheit (kurz erwähnen)

- Der Code gilt nur für **einen** Wettkampftag.
- Fehlversuche beim Einlösen werden begrenzt (100 pro 15 Minuten und IP) — hoch gewählt,
  weil viele Nutzer am Wettkampftag über dieselbe Netzwerk-Adresse kommen.
- Die App kann Matches nur dieses Tages lesen und schreiben.

## Vorbereitung (vor der Schulung)

- [ ] App installiert und mit der URL der Demo-Gruppe erreichbar (gleiches WLAN, Port der Gruppe)
- [ ] Probelauf: Code erzeugen, einlösen, ein Ergebnis erfassen
- [ ] Danach `./training/gruppen.sh reset 6 <Gruppe>` oder neu starten

Technische Details der Schnittstelle: `FACHLICHKEIT.md`, Abschnitt „Externe App-API“.
