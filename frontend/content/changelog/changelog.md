---
title: 'Changelog'
---

<!--
  Pflege-Hinweis für KI-Agenten: siehe /feature-Workflow bzw. den `/changelog`-Skill
  (Issue #54). Neue Einträge IMMER unter "## Unreleased" ergänzen (ein Bullet pro
  fertiggestelltem Feature/Fix, kuratiert — nicht pro Commit). Die Umwandlung von
  "## Unreleased" in eine Versions-Sektion "## v<IID> - <Datum>" übernimmt der
  Agent selbst beim nächsten Feature-Start, nicht manuell hier eintragen.

  Historie unterhalb von "## 2026-09-09" (Issue #55, nachträglich aus Commits/Merges/
  Tickets rekonstruiert, vor Einführung dieses Changelogs): Sektionen tragen bewusst
  nur ein Datum statt "v<IID>", da sich die echten CI-Pipeline-Nummern dieser
  historischen main-Merges nicht mehr zuverlässig ermitteln lassen (keine Git-Tags,
  keine GitLab-Pipeline-Historie verfügbar). Mehrere main-Merges am selben Tag wurden
  zu einer Sektion zusammengefasst.
-->

## Unreleased

- Die Ergebnisse einer Liga sind jetzt übersichtlicher: Zu jedem Match gibt es eine eigene Karte, in der die Mannschaften jeder Begegnung untereinander stehen – so musst Du auf dem Handy nicht mehr seitlich scrollen. Satzpunkte und Matchpunkte sind als farbige Abzeichen hervorgehoben (Sieg grün, Niederlage rot), und ein Pfeil rechts neben jeder Begegnung führt zu den Details.
- Tabellen und Diagramme sehen auf allen öffentlichen Seiten und in der Verwaltung jetzt einheitlich aus: Sie stehen in Karten mit Titelzeile, wie Du es von der Vereinsseite kennst. Das betrifft unter anderem Ligatabelle, Statistiken, Tabellenverlauf, Wettkampfübersicht und die Listen in der Verwaltung.
- In „Nächste Wettkampftage“ auf der Startseite steht hinter jeder Liga jetzt der Landesverband, zum Beispiel „Landesliga“ mit „Baden“ oder „Württemberg“. So siehst Du bei gleichnamigen Ligen sofort, welche gemeint ist.

## v144 - 2026-11-22

- Die Trefferverteilung auf der Schützenseite ist jetzt ein Liniendiagramm mit weich verlaufender Linie von Ring 10 bis 0 statt eines Netzdiagramms und lässt sich dadurch leichter ablesen. Die Legende daneben entfällt; Anzahl und Anteil eines Rings zeigt der Hinweis beim Darüberfahren.
- Im Text der Einträge für „Über uns“ kannst Du jetzt Links einfügen: Text markieren, auf die Link-Schaltfläche in der Werkzeugleiste klicken und die Adresse eingeben (ohne „https://“ wird es automatisch ergänzt; erlaubt sind Web-Adressen und E-Mail-Adressen). Die Links erscheinen im Zeitstrahl anklickbar.
- Administratoren pflegen die Einträge des Zeitstrahls auf der Seite „Über uns“ jetzt selbst: Unter Verwaltung → „Über uns“ legst Du Einträge mit Datum, Titel und formatiertem Text an, bearbeitest oder löschst sie (mit Rückfrage). Wie genau das Datum im Zeitstrahl erscheint, ergibt sich automatisch aus den anderen Einträgen.
- Neue Seite „Über uns“, erreichbar über den Link im Fußbereich jeder Seite: Ein Zeitstrahl zeigt, woher wir kommen und was bisher passiert ist. Je nach Dichte der Einträge steht dort nur das Jahr, Monat und Jahr oder das genaue Datum. Der Fußbereich ist jetzt immer sichtbar.
- In der auf dem Handy installierten App (z. B. iPhone-Homescreen) kannst Du die aktuelle Seite jetzt aktualisieren, indem Du am Seitenanfang nach unten ziehst und loslässt – bisher gab es dort keine Möglichkeit, neu zu laden.
- Auf der Seite einer Begegnung bringt Dich der neue Button „Zurück“ oben genau dorthin zurück, wo Du hergekommen bist – zum Beispiel in die Ligaübersicht mit dem passenden Reiter. Rufst Du die Begegnung direkt über einen Link auf, führt er Dich zu den Ergebnissen der Liga. Dabei merkt sich die Liste der Ergebnisse die gewählte Saison und den Wettkampftag, sodass Du nach dem Zurückgehen am selben Tag weiterliest. Oben rechts springst Du außerdem mit „Vorheriges Match“ und „Nächstes Match“ durch die Begegnungen desselben Wettkampftags.
- Die Ligaübersicht zeigt alle Ligen jetzt als aufklappbaren Baum: Mit einem Klick öffnest Du eine Liga samt Unterligen (es bleibt immer nur ein Zweig offen), der Button „Details“ führt direkt zur Liga. Am Computer erscheint rechts daneben sofort die Detailansicht der gewählten Liga mit Überblick, Tabelle, Ergebnissen, Statistiken und Berichten; die Liste links lässt sich über einen Button zu einer schmalen Leiste einklappen. Auf dem Handy klappst Du Ligen auf und öffnest Blattligen direkt.
- Der Login-Code (Zwei-Faktor, wenn keine Authenticator-App eingerichtet ist) lässt sich im Profil wahlweise per E-Mail oder – bei verbundenem Telegram – per Telegram zustellen; der Wechsel verlangt Dein Passwort. Beim Anmelden kannst Du den Code jederzeit per E-Mail anfordern, falls Telegram nicht mehr verfügbar ist, und schlägt der Telegram-Versand fehl, geht er automatisch per E-Mail raus.
- Im Profil gibt es (sobald der Telegram-Kanal eingerichtet ist) die neue Karte „Benachrichtigungskanäle“: Mit je einem Schiebeschalter schaltest Du E-Mail und Telegram für Nachrichten-Benachrichtigungen unabhängig an oder aus (mindestens ein Kanal bleibt aktiv). Telegram verbindest Du nach Eingabe Deines Passworts per Link, der 10 Minuten gültig ist, und kannst die Verbindung jederzeit nach einer Rückfrage wieder trennen.
- Auf den öffentlichen Seiten einer Liga und eines Vereins gibt es die neue Schaltfläche „Per Telegram abonnieren“ (nur sichtbar, wenn der Telegram-Kanal eingerichtet ist): Nach einem Datenschutzhinweis – gespeichert wird nur die Chat-Kennung – öffnet sie den Bot, über den Du ohne Konto das Ergebnis eines abgeschlossenen Wettkampftags (Tabelle aktualisiert) und eine Erinnerung am Vortag erhältst. Hinweise zu jeder einzelnen Begegnung sind standardmäßig aus und lassen sich im Bot über /abos je Abo zuschalten.
- Auf der Seite einer Mannschaft in der Verwaltung gibt es den neuen Abschnitt „Aufstellung planen“: Du vergleichst bis zu drei Varianten aus je drei Schützen deines Kaders nach erwarteter Satzsumme und – optional gegen einen Gegner – nach der geschätzten Chance auf Sieg, Unentschieden und Niederlage; die beste Variante wird markiert. Alle Werte sind Schätzungen aus den bisherigen Pfeilwerten, nichts wird gespeichert.
- Im Tabelle-Reiter einer laufenden Liga zeigt der neue, eingeklappte Abschnitt „Prognose Saisonende (Schätzung)“ als Matrix, mit welcher Wahrscheinlichkeit jede Mannschaft welchen Endplatz erreicht, dazu Meister-Chance und erwarteten Endplatz – berechnet per Simulation aus den bisherigen Ergebnissen (mit Stand und Zahl der Simulationsläufe). Sind für die Saison Auf- und Abstiegsplätze festgelegt, zeigt er auch die Wahrscheinlichkeit auf Auf- und Abstieg.
- In der Veranstaltung (Verwaltung → Veranstaltungen) lässt sich jetzt die Anzahl der Aufstiegs- und Abstiegsplätze angeben – je Veranstaltung einzeln und jederzeit anpassbar (maximal so viele wie die Mannschaftsgröße). Die Werte sind die Grundlage für kommende Prognosen zu Auf- und Abstieg.
- Auf der Seite einer laufenden Begegnung zeigt die neue Karte „Nächster Satz“ (bzw. „Aktueller Satz“) den Zwischenstand (Ringe, fehlende Pfeile) und als Schätzung die Chancen auf Satzgewinn und Unentschieden (1:1) für beide Mannschaften; sie erscheint, sobald der erste Satz erfasst ist, aktualisiert sich zusammen mit den Ergebnissen und Pfeilwerten der ganzen Seite alle 30 Sekunden von selbst und verschwindet, wenn die Begegnung beendet ist.
- Im Reiter „Direkter Vergleich“ der Mannschaftsseite und auf der Seite jeder Begegnung zeigt die neue Matchprognose als Schätzung die Chancen auf Sieg, Unentschieden und Niederlage (Balken mit Prozentwerten) sowie das wahrscheinlichste Ergebnis in Satzpunkten (z. B. 6:2 oder 5:5) – berechnet aus den bisherigen Satzergebnissen der Saison (ab 10 Sätzen je Mannschaft).
- Auf der Mannschaftsseite gibt es zwei neue Reiter im Bereich „Statistiken“: „Knappe Ergebnisse“ zeigt die Bilanz knapper Sätze und Matches (Schwellen wählbar), „Comeback“ zählt gedrehte Rückstände und abgegebene Vorsprünge und listet die betroffenen Begegnungen mit Satzverlauf und Link.
- Auf der Mannschaftsseite zeigt der neue Reiter „Tabellenverlauf“ den Tabellenplatz und die Matchpunkte der Mannschaft nach jedem Wettkampftag als Liniendiagramm, dazu eine Tabelle mit einer Tagesbilanz (Siege, Unentschieden, Niederlagen, Matchpunkte und Satzpunkte des Tages); ein Klick auf den Tag zeigt alle Begegnungen mit Gegner und Link.
- Im Bereich „Auswertungen“ der Schützenseite zeigt der neue Reiter „Leistung nach Satz“ den Schnitt je Pfeil für Satz 1 bis 5 als Liniendiagramm mit Gesamtschnitt-Linie und Tabelle samt Zahl der Passen je Satz.
- Im Bereich „Auswertungen“ der Schützenseite zeigt der neue Reiter „Bestleistungen“ die beste Passe (höchster Satz, bis 20 Ringe) und das beste Match nach Schnitt je Pfeil – jeweils mit Datum, Gegner und Link zur Begegnung.
- Auf der Mannschaftsseite zeigt der neue Reiter „Ergebnisprofil“, wie gleichmäßig die Mannschaft schießt: Schnitt und Streuung der Satzergebnisse, die Einstufung „sehr konstant“, „konstant“ oder „schwankend“ (ab 10 Sätzen) sowie das beste und schlechteste Satzergebnis mit Link zur Begegnung.
- Auf der Mannschaftsseite gibt es im Bereich „Statistiken“ den neuen Reiter „Direkter Vergleich“: Du wählst einen Gegner derselben Saison und siehst alle Begegnungen der beiden Mannschaften mit Bilanz, Satzpunkten, Matchpunkten und Link zur Begegnung.
- Auf der Mannschaftsseite gibt es jetzt den Bereich „Statistiken“ (in Reitern) mit der Sieg- und Satzbilanz der Saison: Siege, Unentschieden und Niederlagen, gewonnene/unentschiedene/verlorene Sätze mit Anteil sowie Satzpunkte für:gegen mit Quote.
- Im Bereich „Auswertungen“ der Schützenseite zeigt die neue Formkurve (die Auswertungen sind in Reiter gegliedert) für die gewählte Saison den Schnitt je Wettkampftag, den gleitenden Schnitt über die letzten drei Tage und den Saisonschnitt als Liniendiagramm mit Tabelle.
- Im Bereich „Auswertungen“ der Schützenseite zeigt die neue Konstanz, wie gleichmäßig ein Schütze schießt: Schnitt, Standardabweichung, Minimum, Maximum und Median der Sätze und Pfeile sowie die Einstufung „sehr konstant“, „konstant“ oder „schwankend“ (ab 10 gewerteten Sätzen).
- Auf der Schützenseite gibt es jetzt den Bereich „Auswertungen“ mit Saison-Auswahl (jede Saison des Schützen oder „Alle Saisons“). Als erste Auswertung zeigt die Trefferverteilung als kompaktes Netzdiagramm in den Ringfarben der Scheibe (gelb, rot, blau, schwarz, weiß) mit Legende, wie oft welcher Ring (0–10) getroffen wurde.
- In der Durchführung eines Wettkampftags gibt es statt des App-Zugangscodes jetzt den Bereich „App-Verbindungen" (Ligaleiter/Admin): Du siehst alle verbundenen Apps mit Gerätename, Verbindungszeit und letzter Aktivität, kannst einzelne oder alle Apps trennen und erzeugst bei Bedarf einen neuen Einmal-PIN (30 Minuten gültig) — bestehende Verbindungen bleiben dabei bestehen.
- Für Entwickler externer Apps: Der 6-stellige Zugangscode ist jetzt ein Einmal-PIN (30 Minuten gültig, nur einmal einlösbar). Jede App bekommt beim Einlösen ihren eigenen Token (optional mit `geraetename`); mehrere Apps pro Wettkampftag sind parallel möglich, und ein neuer PIN lässt bestehende Verbindungen unberührt. Ligaleiter können einzelne oder alle Apps trennen — der Token ist dann sofort ungültig. Der QR-Link für Schusszettel bleibt dabei erhalten.
- Für Entwickler externer Anwendungen: Die öffentliche Daten-Schnittstelle (`/api/public/…`) liefert Feldnamen und Query-Parameter jetzt auf Englisch (z. B. `sport_year` statt `sportjahr`, `event_id` statt `veranstaltung_id`) — bestehende Abfragen müssen angepasst werden. Für Nutzer der App ändert sich nichts.

## v128 - 2026-11-17

- Die Beameransicht (und andere dauerhaft geöffnete öffentliche Seiten) bleibt nach einiger Zeit nicht mehr dauerhaft mit „Zu viele Anfragen“ gesperrt: Das Anfrage-Limit gilt jetzt zuverlässig je Minute und setzt sich danach von selbst zurück.
- Ligaleiter und Admins können unter „Verwaltung → Liga-Berichte“ Zeitungsberichte zu ihren Ligen anlegen, bearbeiten und löschen — mit Bild, Quelle, Link zum Original und Veröffentlichungsdatum (Berichte mit Datum in der Zukunft bleiben bis dahin unsichtbar). Alle Verantwortlichen und Co-Verantwortlichen einer Liga dürfen deren Berichte pflegen, die Verwaltung zeigt, wer zuletzt bearbeitet hat. Mit dem Speichern bestätigst Du, dass keine Urheberrechte Dritter verletzt werden und Du die redaktionelle Verantwortung übernimmst.
- Zeitungsberichte der Ligen sind jetzt öffentlich lesbar: unter „Berichte“ findest du alle veröffentlichten Berichte, in jeder Liga gibt es einen eigenen Reiter „Berichte“, und auf der Startseite kann ein Bereich „Liga-Berichte“ die neuesten Berichte zeigen (Anzahl legt der Admin in der Startseiten-Konfiguration fest). Ein Bericht zeigt Bild, Quelle und — falls angegeben — einen Link zum Originalartikel.
- Zu jedem Liga-Bericht kannst Du jetzt einen kurzen Teaser-Text (bis 250 Zeichen) hinterlegen. Er erscheint auf den Berichtskarten auf der Startseite, unter „Berichte“ und im Reiter „Berichte“ einer Liga; ohne Teaser wird wie bisher der Anfang des Berichts gezeigt.
- Beim Schreiben eines Liga-Berichts kannst Du Dir jetzt einen Entwurf von der KI erstellen lassen (Button „KI-Entwurf“ neben dem Text, sofern die Funktion eingerichtet ist). Du wählst Wettkampftag, Stil und Umfang und kannst eigene Hinweise ergänzen; die KI nutzt nur öffentlich sichtbare Ergebnisse und liefert Überschrift, Bericht und Teaser. Der Entwurf wird nie automatisch veröffentlicht — Du prüfst und bearbeitest ihn vor dem Speichern. Pro Person gibt es dafür ein begrenztes Budget je Zeitraum.
- Zu jedem Liga-Bericht ist jetzt ein Autor Pflicht — die Person, die für den Inhalt redaktionell verantwortlich ist. Der Autor wird öffentlich unter dem Bericht genannt („Von …“); ein Benutzername wird nie automatisch eingesetzt. Ältere Berichte bleiben ohne Autor veröffentlicht, beim nächsten Speichern musst Du einen angeben.
- Die Startseite zeigt die nächsten Wettkampftage jetzt nach Datum gruppiert: Die Termine stehen in einer Tabelle, das Datum gilt jeweils für alle Zeilen des Tages; je Tag siehst Du sofort die ersten zwei Termine und klappst den Rest über „weitere Termine anzeigen“ auf; fehlt der gesuchte Tag noch, lädt der Button „Nächste Termintage anzeigen“ unter der Tabelle weitere nach. So bleiben auch bei vielen Ligen am selben Datum die folgenden Termintage sichtbar. Die Einstellung „Anzahl“ in der Startseiten-Konfiguration zählt jetzt Termintage statt einzelner Termine.

## v119 - 2026-11-14

- Du kannst „BSApp - Bennu“ jetzt auf den Startbildschirm deines Handys legen (iPhone: „Zum Home-Bildschirm“, Android: „App installieren“). Dafür gibt es das passende App-Symbol und ein scharfes Favicon in allen Browsern; die Anleitung steht unter „Der Startbildschirm“ in der Hilfe.

## v116 - 2026-11-13

- Die App heißt jetzt „BSApp - Bennu“ und hat ein neues Logo — in der Navigation, in den Seitentiteln und in den E-Mails. Große Bilder in News-Artikeln werden auf höchstens 300 × 300 Pixel verkleinert dargestellt, das Seitenverhältnis bleibt erhalten. Auf der Startseite zeigt „Nächste Wettkampftage“ jetzt auch auf dem Handy alle Spalten (Ort, Beginn, Ausrichter); die Tabelle lässt sich seitlich wischen.

## v111 - 2026-11-11

- Auf den Rückennummern steht jetzt der Mannschaftsname (Verein mit Mannschaftsnummer, z. B. „Aachener SV 2“) statt nur des Vereinsnamens. So sind Schützen mehrerer Mannschaften desselben Vereins sofort zuzuordnen.

## v107 - 2026-11-10

- Die öffentliche Ligaübersicht hat jetzt Reiter pro Disziplin (z. B. Recurve, Compound). So siehst du je Landesverband nur noch eine oberste Liga; Recurve ist voreingestellt. Die Suche findet weiterhin Ligen aller Disziplinen.
- Ligaleiter müssen beim Anlegen einer Liga jetzt eine übergeordnete Liga angeben und können dafür nur Ligen wählen, für die sie selbst zuständig sind. Ligen ganz oben in der Hierarchie legen weiterhin nur Admins an.
- Die Beamer-Ansicht bleibt jetzt auch nach mehreren Stunden Dauerbetrieb stabil: Sie aktualisiert alle 5 Sekunden, zeigt bei Verbindungsproblemen weiter den letzten Stand mit einem Warnhinweis und lädt sich nach längerem Ausfall selbst neu.

## v85 - 2026-11-06

- Sind unter „Verwaltung → Vereine“ oder „Verwaltung → Vereinsmitglieder“ noch keine Einträge vorhanden, dreht sich nicht mehr endlos ein Ladekreis. Stattdessen siehst du einen Hinweis, dass noch nichts angelegt ist, und – mit entsprechender Berechtigung – direkt einen Button zum Anlegen.

## v82 - 2026-10-26

- Hast du mehrere Rollen (zum Beispiel Sportleiter und Ausrichter), wählst du jetzt oben in der Navigation neben dem Sprachwechsler, in welcher Rolle du gerade arbeitest. Dann gelten nur die Rechte und Zuständigkeiten dieser einen Rolle, die Seite lädt neu, und beim nächsten Login ist deine zuletzt gewählte Rolle wieder aktiv. Admins können so zum Testen auf Ligaleiter, Sportleiter oder Ausrichter umschalten.
- Neu: dunkles Farbschema. Über den neuen Umschalter in der Navigation (neben dem Sprachwechsler) wählst du Hell, Dunkel oder System; bei „System“ folgt die App der Einstellung deines Geräts. Das gilt für alle Seiten, die Beamer-Ansicht und die Diagramme, deine Wahl bleibt im Browser gespeichert, und Logos bleiben auf einer weißen Fläche gut erkennbar. Gedruckte Dokumente und PDFs bleiben unverändert hell.

## v79 - 2026-10-25

- Als Ligaleiter kannst du jetzt auch die Details von Mannschaften im Pool aufrufen, sofern der Verein in deiner Region liegt. Vorher erschien dafür eine Fehlermeldung.
- Nach längerer Inaktivität erscheint nicht mehr die Fehlermeldung „Invalid token". Die App meldet dich im Hintergrund wieder an, auch bei Datei-Uploads wie Logos und Fotos, und du musst die Seite nicht mehr neu laden.
- Beim Ausdrucken eines Schusszettels zu einer bereits geschossenen Begegnung stehen jetzt auch die Satzpunkte je Satz (0, 1 oder 2) im Ergebnisraster, nicht mehr nur die Summe und die Matchpunkte.
- Neues Druckdokument „Aushang“ im Bereich Druckdaten der Durchführung (für Ligaleiter, Admins und Ausrichter): ein Blatt mit Liga, Logo, Wettkampftag, Datum, Beginn, Ort, Ausrichter und einem QR-Code, der direkt zur aktuellen Ligatabelle führt. Die Vorlage lässt sich wie die anderen Dokumente in den Druckvorlagen anpassen und pro Veranstaltung als Standardvorlage festlegen.
- Leere Eingabefelder mit Platzhalter (zum Beispiel „10:00“ bei Beginn eines Wettkampftags) sind jetzt deutlicher erkennbar: Der Platzhalter ist kursiv und grau, das Feld hat einen gestrichelten Rand. Sobald du etwas einträgst, sieht das Feld wieder normal aus.

## v76 - 2026-10-24

- Sicherheit: Ligaleiter, Sportleiter und Ausrichter können nur noch Daten ändern, für die sie zuständig sind (Ligen, Veranstaltungen, Wettkampftage, Spielpläne, Mannschaften und Kaderübernahme). Den App-Zugangscode für die digitale Treffererfassung sehen nur noch die zuständigen Ligaleiter und Admins, nicht mehr der Ausrichter. Den Hauptverantwortlichen einer Liga kann ein Co-Ligaleiter nicht mehr ersetzen.
- Beim Speichern von Schusszetteln werden Ringzahlen (0–10 je Pfeil), Sätze (1–5) und Strafpunkte (0–60 je Satz) geprüft, und ein fehlgeschlagenes Speichern lässt bereits erfasste Pfeilwerte unverändert stehen.
- Die öffentlichen Seiten begrenzen sehr viele Anfragen von einer einzelnen Adresse, damit die App am Wettkampftag erreichbar bleibt.

## v70 - 2026-10-23

- Wenn du Sportleiter und zugleich Ausrichter bist, kannst du Schützen für die Mannschaft deines eigenen Vereins wieder jederzeit nachmelden. Vorher erschien fälschlich die Meldung „Nachmeldungen nur am Wettkampftag möglich", obwohl nur der Wettkampftag-Zeitraum für fremde Mannschaften gilt.

## v67 - 2026-10-11

- Neu: News auf der Startseite. Administratoren legen unter „Verwaltung → News" kleine Beiträge mit Titel, Text, Veröffentlichungsdatum und optionalem Artikelbild an, ändern und löschen sie; liegt das Datum in der Zukunft, erscheint der Beitrag erst ab diesem Tag. Besucher sehen die neuesten Beiträge im Bereich „News" der Startseite (die Anzahl legst du unter „Startseiten-Konfiguration" fest, 1 bis 20), alle Beiträge unter „Alle News anzeigen" und jeden Artikel mit Bild auf einer eigenen Seite. Ohne Bild erscheint das BSApp Logo.
- Bei „Als Verein registrieren" zeigt die App unter der Regionsauswahl jetzt die komplette Einordnung der gewählten Region an (z. B. „Deutschland › Württemberg › Stuttgart"). So erkennst du auch bei gleichnamigen Regionen sicher die richtige.
- Neu: Wer Ligaleiter werden soll, aber noch kein Konto hat, kann jetzt über den Link „Zugang als Ligaleiter anfragen" auf der Anmeldeseite eine Anfrage an die Administratoren schicken — mit Name, E-Mail, optional Telefon, Region, übergeordneter Liga und einer Nachricht. Die Administratoren erhalten sie als Nachricht in der App und melden sich per E-Mail. Das funktioniert auch ohne Login und bei ausgeschalteter Registrierung.

## v65 - 2026-10-10

- Der Vorteil (Stern) bei Gleichstand wirkt jetzt über mehrere Wettkampftage: Ein an Tag N gesetzter Vorteil erscheint in der öffentlichen Tabelle (auch wenn der Folgetag schon angelegt ist) und fließt in die Tabelle vor dem Spielplan sowie in die Sortierung des Spielplans von Tag N+1 ein. Der Tabellenverlauf eines Vereins zeigt je Wettkampftag den Platz mit dem Vorteil, der an diesem Tag galt.

## v62 - 2026-10-08

- Bereits gelöschte (DSGVO-anonymisierte) Vereinsmitglieder lassen sich jetzt in einem zweiten Schritt vollständig anonymisieren: Auf der Mitgliedsseite überschreibt „Vollständig anonymisieren" Vor- und Nachname mit „Anonym [DSGVO-gelöscht]" — in Ergebnislisten, Statistiken und Mannschaften. Eine Abfrage weist darauf hin, dass der Schritt nicht rückgängig zu machen ist. Gelöschte Mitglieder sind danach nur noch lesbar, und der Filter „Anonymisierte anzeigen" erkennt sie zuverlässig.
- Bei Vereinsmitgliedern wird aus Gründen der Datensparsamkeit nur noch das Geburtsjahr statt des vollständigen Geburtsdatums erfasst. Beim Anlegen, Bearbeiten und Nachmelden trägst du das Jahr vierstellig ein; bei bestehenden Mitgliedern wurde das Jahr automatisch übernommen, Tag und Monat werden nicht mehr gespeichert.

## v57 - 2026-10-03

- Beim Aufheben der Zuweisung eines Benutzers zu einem Verein fragt die Vereinsverwaltung jetzt vorher nach. Die Abfrage nennt Benutzername, Rollen und Verein und weist darauf hin, dass nur die Zuordnung entfernt wird — Benutzerkonto und Rollen bleiben bestehen.
- Administratoren sehen in der Benutzerverwaltung jetzt eine Änderungshistorie: wer hat wann einen Benutzer einem Verein zugeordnet oder davon entfernt, Rollen oder den Status geändert, Benutzer angelegt oder gelöscht. Du kannst die Historie über alle Benutzer durchsuchen (auch gelöschte) und nach Aktion filtern oder per „Historie" in der Benutzerzeile nur einen einzelnen Benutzer ansehen.
- Beim Umschalten einer Veranstaltung auf „Laufend" oder „Abgeschlossen" fragt die App jetzt vorher nach, nennt die Auswirkungen und weist darauf hin, dass sich der Schritt nicht mehr rückgängig machen lässt. Die Phasen lassen sich außerdem nur noch Schritt für Schritt vorwärts schalten.
- Neue Vereine können sich jetzt selbst registrieren: Über „Als Verein registrieren" legst du deinen Verein mit Vereinsname, Region und Vereinsnummer an und wirst automatisch als Sportleiter zugeordnet. Der zuständige Ligaleiter wird per Nachricht informiert; Vereine, die schon in der App sind, erreichst du weiterhin über die Einladung des Sportleiters.
- Bei einem Wettkampftag kannst du den ausrichtenden Verein jetzt eintragen, ohne ihm die Durchführung zu überlassen: Mit dem Häkchen „Ausrichter ist für die Durchführung berechtigt" legst du fest, ob dessen Benutzer den Tag durchführen dürfen. Ohne Häkchen bleibt der Verein als Austragungsort sichtbar und du übernimmst die Durchführung selbst.
- Die Registrierung „Als Verein registrieren“ schützt sich jetzt automatisch im Hintergrund vor Spam-Bots — ohne Rätsel zum Lösen, ohne externen Dienst und ohne Cookies. Du merkst davon höchstens ein kurzes „Sicherheitsprüfung läuft…“ beim Absenden.

## v53 - 2026-09-20

- Beim Anlegen einer neuen Mannschaft wählst du jetzt direkt die Wettkampfklasse (z.B. Recurve, Compound) aus. Die Mannschaftsübersicht zeigt die Wettkampfklasse in einer eigenen Spalte an, und beim Einschreiben aus dem Pool werden dir nur noch Mannschaften der passenden Wettkampfklasse zur Auswahl angeboten.
- In der Mannschaftsübersicht kannst du jetzt gezielt nach „Pool (ohne Veranstaltung)" filtern, um auf einen Blick zu sehen, welche gemeldeten Mannschaften noch keiner Veranstaltung zugeordnet sind.
- Der gedruckte Schusszettel zeigt jetzt zusätzlich den Veranstaltungsnamen an — bei mehreren parallel laufenden Veranstaltungen lässt er sich dadurch eindeutig zuordnen.
- Für Ligen im KO-System kannst du bei der Wettkampftag-Durchführung jetzt einen Finalbaum ausdrucken: der komplette Turnierbaum (Viertelfinale/Halbfinale/Finale/Spiel um Platz 3) zum handschriftlichen Mitschreiben, mit bereits bekannten Mannschaftsnamen vorgedruckt.
- Ein Fehler wurde behoben, durch den du in seltenen Fällen beim schnellen Navigieren zwischen Seiten fälschlich ausgeloggt werden konntest, obwohl deine Sitzung noch gültig war.

## v50 - 2026-09-20

- Im KO-System werden die Halbfinal-Paarungen jetzt korrekt aus dem Viertelfinale gebildet: Sieger der ersten Begegnung trifft auf Sieger der zweiten, Sieger der dritten auf Sieger der vierten — statt der bisherigen Über-Kreuz-Zuordnung.
- Für Ligen im KO-System kannst du jetzt auf der Veranstaltungsseite einen abweichenden Turnierbaum hinterlegen: Setzliste, Scheibenzuordnung und Halbfinal-/Finalpaarungen lassen sich für einen einzelnen Wettkampftag individuell anpassen — bisher war das nur für Ligen im Satzsystem möglich.
- Ein Fehler wurde behoben, durch den Nutzer mit den Rollen Sportleiter und Ausrichter gleichzeitig den Menüpunkt „Mannschaften" unter „Verwaltung" nicht mehr sahen, obwohl ihre Sportleiter-Rolle dazu berechtigt.
- Im öffentlichen Turnierbaum einer KO-Liga werden die Verbindungslinien zwischen den Runden jetzt ausgeblendet und durch einen Hinweis ersetzt, wenn für die Veranstaltung ein abweichender Turnierbaum hinterlegt wurde — bisher zeigten die Linien in diesem Fall eine falsche Paarung an.

## v48 - 2026-09-11

- Ein Fehler beim Wiederherstellen älterer Datensicherungen wurde behoben: Backups, die vor einer zwischenzeitlichen Programmaktualisierung erstellt wurden, ließen sich bisher nicht zuverlässig zurückspielen.

## v46 - 2026-09-11

- Unter „Hilfe" findest du jetzt einen Changelog: eine laufend gepflegte Übersicht, welche Neuerungen und Verbesserungen zuletzt dazugekommen sind, inklusive Anzeige der aktuell laufenden Version.
- Erinnerungs-Mails zu ungelesenen Nachrichten melden jetzt so lange alle noch ungelesenen Nachrichten, bis du sie liest — vorher wurde eine Nachricht nach der ersten Erinnerung nicht mehr erwähnt. Wer lieber beim alten Verhalten (nur einmalige Meldung) bleiben möchte, kann das in den Profil-Einstellungen wieder abschalten.

## 2026-09-09

- Offene Einladungen an neue Vereinsmitarbeiter kannst du jetzt einsehen und bei Bedarf widerrufen; ungültige E-Mail-Adressen werden beim Einladen direkt abgefangen.
- Eine Sicherheitslücke beim Bearbeiten von Mannschaftsmitgliedern wurde geschlossen.

## 2026-09-08

- Neuer Hilfebereich direkt in der App unter „Hilfe": alle bisherigen Anleitungen sind jetzt hier zu finden, übersichtlich nach Rollen sortiert in der Seitenleiste.
- Kontextsensitives Hilfe-Icon in der Navigation öffnet direkt die passende Anleitung zur aktuellen Seite.
- Neue Arbeitsablauf-Anleitungen, die mehrere Seiten und Rollen zusammenhängend erklären — etwa „Wettkampftag: Planung bis Durchführung", „Veranstaltung aufsetzen" oder „Verein und Mitglieder verwalten".
- Die Navigationsleiste bleibt beim Scrollen oben sichtbar.

## 2026-09-06

- Mannschaften können jetzt auch während einer laufenden Veranstaltung nachgemeldet werden; der zuständige Ligaleiter wird automatisch benachrichtigt.
- Neue Übersichtsseite unter Verwaltung → Mannschaften.
- Das Liga-Logo erscheint jetzt korrekt auf gedruckten Vorlagen.
- Mehrere Sicherheitslücken bei Berechtigungen geschlossen (u. a. Ligaleiter-Zuständigkeit bei Vereinsmitgliedern, Passwortbestätigung bei sensiblen Kontoänderungen, Rechteausweitung in der Benutzerverwaltung).

## 2026-08-27

- Hochgeladene Logos werden jetzt automatisch verkleinert und platzsparender gespeichert.
- DSGVO-anonymisierte Mitglieder werden in Listen standardmäßig ausgeblendet.
- Abgelaufene Einladungslinks werden beim erneuten Einladen jetzt korrekt erneuert.
- Benutzernamen bei der Registrierung sind jetzt unabhängig von Groß-/Kleinschreibung und ohne Leerzeichen.
- Zwei Sicherheitslücken geschlossen (Zugriff auf eine interne Debug-Funktion, unsichere Datei-Uploads).

## 2026-08-17

- Ein Anzeigefehler in der Regionsliste nach dem Neuladen der Seite wurde behoben.
- Bestätigungs-Dialoge hängen sich nicht mehr auf, wenn man sie schnell hintereinander öffnet und schließt.
- Bei mehreren gleichzeitig offenen Tabs kam es gelegentlich zu Anmeldeproblemen — das ist behoben.

## 2026-08-14

- Neue Druckvorlage: Mannschaftsschilder für eine ganze Veranstaltung gesammelt als PDF (A4 quer).
- Neue Druckvorlage: Startgeld-Abrechnung, gruppiert nach Verein.
- Der Mannschaftsschilder-Download steht jetzt auch Ausrichtern direkt in der Durchführung zur Verfügung.

## 2026-08-09

- Ligen können jetzt zusätzlich zum Hauptverantwortlichen einen oder mehrere Co-Ligaleiter haben, die die Liga mitverwalten dürfen.
- Das separate Ligaleiter-Feld im Veranstaltungs-Formular entfällt — die Zuständigkeit ergibt sich automatisch aus der zugeordneten Liga.

## 2026-07-29

- Die Wiederherstellung eines Backups läuft jetzt im Hintergrund statt die Anfrage zu blockieren, und funktioniert zuverlässiger.

## 2026-07-23

Erste dokumentierte Ausbaustufe der App:

- Login mit Zwei-Faktor-Authentifizierung (Authenticator-App oder E-Mail-Code).
- Rollen- und Rechtesystem für Admin, Ligaleiter, Sportleiter und Ausrichter.
- Vereins-, Mitglieder- und Ligaverwaltung.
- Öffentliche Seiten ganz ohne Login: Ligaübersicht, Tabellen, Ergebnisse sowie Profilseiten für Vereine, Mannschaften und Schützen mit Statistiken.
- Durchführung von Wettkampftagen: Startaufstellung, Spielplan-Erstellung, Schusszettel-Eingabe.
- KO-System mit Turnierbaum und Stechen bei Gleichstand.
- Nachmeldungen direkt am Wettkampftag.
- Druckvorlagen (Rückennummern, Lizenzen, Setzliste, Bogenkontrollliste, Meldezettel, Ergebnisliste, Urkunden) frei gestaltbar und direkt im Browser druckbar.
- Beamer-Ansicht für Live-Tabellen bei Veranstaltungen.
- Internes Nachrichtensystem mit individuellen Benachrichtigungseinstellungen.
- Externe Schnittstelle für digitale Treffererfassung.
- Backup- und Wiederherstellungs-System.
- Selbstständige Passwort-Zurücksetzung.
- Benutzer-Einladungssystem per E-Mail.
- Zahlreiche Sicherheits-Härtungen (Rate-Limiting, XSS-Schutz, sichere Datei-Uploads).
