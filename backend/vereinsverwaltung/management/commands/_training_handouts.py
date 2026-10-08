"""
Inhalt der Teilnehmerblätter (`training/teilnehmer/`) — eine Quelle für Markdown und PDF.

Bewusst ohne Technik: keine Befehle, keine Reset-/Seed-Hinweise, keine Trainer-Lösungen.
Die ausführlichen Trainer-Unterlagen liegen getrennt in `training/uebungen/`.
Reine Daten, kein Django-Import.
"""

LOGINS = {
    'ligaleiter': 'training_ligaleiter',
    'sportleiter': 'training_sportleiter',
    'ausrichter': 'training_ausrichter',
}

HANDOUTS = [{'nr': 1,
  'titel': 'Orientierung in der App',
  'rolle': 'Ligaleiter, danach Sportleiter',
  'logins': ['ligaleiter', 'sportleiter'],
  'dauer': '10 Minuten',
  'ziel': 'Du findest dich in der App zurecht, kennst die öffentliche Sicht und weißt, wo die '
          'Hilfe liegt.',
  'material': [],
  'aufgaben': ['Öffne die Adresse deiner Gruppe, ohne dich anzumelden. Sieh dir Startseite, '
               'Ligaübersicht und Vereine an. Welche Reiter hat die Liga? Warum sind Tabelle und '
               'Ergebnisse noch leer? Welche Schützen gehören zum SV Trainingsheim?',
               'Melde dich als Ligaleiter an. Welche Punkte siehst du in der Menüleiste? Öffne die '
               'Verwaltung und notiere die Bereiche. Warum ist die Durchführung noch leer?',
               'Öffne dein Profil. Wechsle die Sprache (DE | EN) und wieder zurück.',
               'Öffne im Benutzermenü die Hilfe und finde den Arbeitsablauf „Veranstaltung '
               'aufsetzen“. Klicke auf einer Seite das Fragezeichen oben rechts.',
               'Melde dich ab und als Sportleiter an. Vergleiche die Verwaltung mit der des '
               'Ligaleiters. Was fehlt, und warum?'],
  'kontrolle': ['Ich kann erklären, was Ligaleiter und Sportleiter sehen und was nicht.',
                'Ich habe die Hilfe gefunden und das Fragezeichen benutzt.']},
 {'nr': 2,
  'titel': 'Verein und Schützen verwalten',
  'rolle': 'Sportleiter (SV Trainingsheim)',
  'logins': ['sportleiter'],
  'dauer': '10 Minuten',
  'ziel': 'Du pflegst die Mitglieder deines Vereins, so wie deine Sportleiter es täglich tun.',
  'material': [{'titel': 'Zwei neue Schützen',
                'kopf': ['Vorname',
                         'Nachname',
                         'Geburtsjahr',
                         'Nationalität',
                         'Mitgliedsnr.',
                         'Beitritt'],
                'zeilen': [['Sabine', 'Voigt', '1988', 'DE', '-06', 'heute'],
                           ['Tom', 'Lindner', '2001', 'DE', '-07', 'heute']]}],
  'aufgaben': ['Öffne Verwaltung → Vereinsmitglieder. Wie viele Mitglieder siehst du? Sortiere '
               'nach Nachname und suche nach „Anna“.',
               'Lege mit „Neues Mitglied“ beide Schützen aus der Tabelle an.',
               'Ändere bei Sabine Voigt das Geburtsjahr auf 1989 und speichere. Welche Angaben zum '
               'Geburtsdatum werden aus Datenschutzgründen nicht gespeichert?',
               'Lösche Tom Lindner wieder. Er war noch nie in einer Mannschaft: Was passiert?',
               'Öffne Verwaltung → Vereine und dort den SV Trainingsheim. Welche Bereiche gibt es?',
               'Prüfe die öffentliche Sicht unter Vereine → SV Trainingsheim. Ist Sabine Voigt zu '
               'sehen?'],
  'kontrolle': ['Sabine Voigt ist angelegt (Geburtsjahr 1989), Tom Lindner ist verschwunden.']},
 {'nr': 3,
  'titel': 'Liga pflegen und Veranstaltung aufsetzen',
  'rolle': 'Ligaleiter',
  'logins': ['ligaleiter'],
  'dauer': '15 Minuten',
  'ziel': 'Du legst eine Veranstaltung mit zwei Wettkampftagen an und trägst die Ausrichter ein.',
  'material': [{'titel': 'Veranstaltung',
                'kopf': ['Feld', 'Wert'],
                'zeilen': [['Bezeichnung', 'Trainingsliga Recurve [Jahr] Übung'],
                           ['Liga', 'Trainingsliga Recurve'],
                           ['Sportjahr', 'aktuelles Jahr'],
                           ['Meldedeadline', 'heute minus 7 Tage'],
                           ['Mannschaftsgröße', '4'],
                           ['Startgeld pro Wettkampftag', '20 €']]},
               {'titel': 'Wettkampftage',
                'kopf': ['Tag', 'Datum', 'Ort', 'Beginn', 'Ausrichter'],
                'zeilen': [['1', 'heute', 'SV Trainingsheim', '10:00', 'SV Trainingsheim'],
                           ['2',
                            'heute + 14 Tage',
                            'BSC Übungsplatz',
                            '10:00',
                            'BSC Übungsplatz']]}],
  'aufgaben': ['Öffne Verwaltung → Ligen und bearbeite die „Trainingsliga Recurve“. Ergänze die '
               'Beschreibung um einen Satz und speichere.',
               'Öffne Verwaltung → Veranstaltungen und lege die Veranstaltung aus der Tabelle an.',
               'Öffne die Veranstaltung zum Bearbeiten und füge die zwei Wettkampftage hinzu. '
               'Vergiss die Ausrichter nicht.',
               'Welche Phase hat die Veranstaltung? Lies die Hinweise zur Phasen-Schaltfläche, '
               'schalte aber noch nicht um.'],
  'kontrolle': ['Die Veranstaltung hat Größe 4, zwei Wettkampftage mit Ausrichter und steht auf '
                '„Geplant“.']},
 {'nr': 4,
  'titel': 'Mannschaften melden und einschreiben',
  'rolle': 'Sportleiter, danach Ligaleiter',
  'logins': ['sportleiter', 'ligaleiter'],
  'dauer': '15 Minuten',
  'ziel': 'Der Sportleiter meldet eine Mannschaft samt Kader, der Ligaleiter schreibt alle vier '
          'Mannschaften in die Veranstaltung ein.',
  'material': [],
  'aufgaben': ['Sportleiter: Öffne Verwaltung → Vereine und dort den SV Trainingsheim. Wähle bei '
               'der Wettkampfklasse „Recurve“ und lege mit „Neue Mannschaft“ eine Mannschaft an.',
               'Sportleiter: Öffne die Mannschaft (Symbol „Personen“) und ordne vier Schützen mit '
               'den Rückennummern 1 bis 4 zu.',
               'Ligaleiter: Öffne Verwaltung → Mannschaften und wähle den Filter „Pool (ohne '
               'Veranstaltung)“. Wie viele Mannschaften warten dort?',
               'Ligaleiter: Öffne Verwaltung → Veranstaltungen, klicke bei der Veranstaltung auf '
               '„Bearbeiten“ und scrolle zu „Gemeldete Mannschaften“. Klicke dort auf „Aus Pool '
               'einschreiben“, wähle eine Mannschaft und bestätige mit „Einschreiben“. Wiederhole '
               'das für alle vier.',
               'Melde eine Mannschaft wieder ab und schreibe sie erneut ein. Wann geht das nicht '
               'mehr?'],
  'kontrolle': ['Die Veranstaltung zeigt „4 / 4 Teams gemeldet“.',
                'Ich kann erklären, warum die Meldung zweistufig ist.']},
 {'nr': '4b',
  'titel': 'Mannschaften aus dem Vorjahr übernehmen',
  'rolle': 'Ligaleiter',
  'logins': ['ligaleiter'],
  'dauer': '20 Minuten',
  'ziel': 'Du übernimmst Mannschaften aus der Vorsaison, regelst dabei Auf- und Abstieg und '
          'probierst den Schalter „Schützen mit übernehmen“ aus.',
  'material': [{'titel': 'Vorsaison: Wer soll in die neue Saison?',
                'kopf': ['Liga', 'Platz', 'Mannschaft', 'Was passiert?'],
                'zeilen': [['Liga darüber',
                            '4',
                            'TSV Gipfelstürmer',
                            'steigt zu uns ab, mit Schützen'],
                           ['Eigene Liga', '1', 'SC Demobogen', 'steigt auf, nicht übernehmen'],
                           ['Eigene Liga', '2', 'SV Trainingsheim', 'bleibt, ohne Schützen'],
                           ['Eigene Liga', '3', 'BSC Übungsplatz', 'bleibt, ohne Schützen'],
                           ['Eigene Liga',
                            '4',
                            'Schützenverein Lehrgang',
                            'steigt ab, nicht übernehmen'],
                           ['Liga darunter',
                            '1',
                            'ASV Feldmark',
                            'steigt zu uns auf, mit Schützen']]}],
  'aufgaben': ['Öffne Verwaltung → Veranstaltungen, bearbeite die aktuelle Veranstaltung und '
               'klicke „Aus Vorjahr übernehmen“. Sieh dir die drei Abschnitte an: Liga darüber, '
               'Eigene Liga, Liga darunter.',
               'Übernimm die Mannschaften auf Platz 2 und 3 der eigenen Liga bei ausgeschaltetem '
               'Schalter „Schützen mit übernehmen“. Wie viele Mitglieder haben sie danach?',
               'Übernimm noch einmal, jetzt bei eingeschaltetem Schalter, den Absteiger der Liga '
               'darüber und den Aufsteiger der Liga darunter. Wie viele Schützen haben diese '
               'Mannschaften?',
               'Überlege: Wann lässt du den Schalter aus, wann schaltest du ihn ein? Was '
               'unterscheidet diesen Weg vom Pool-Weg aus Übung 4?'],
  'kontrolle': ['„4 / 4 Teams gemeldet“ (SV Trainingsheim, BSC Übungsplatz, TSV Gipfelstürmer, ASV '
                'Feldmark), Mitglieder: 0, 0, 4 und 5.',
                'Ich kann erklären, wann ich Mannschaften aus dem Vorjahr übernehme und wann sie '
                'über den Pool kommen.']},
 {'nr': 5,
  'titel': 'Wettkampftag vorbereiten',
  'rolle': 'Ligaleiter',
  'logins': ['ligaleiter'],
  'dauer': '15 Minuten',
  'ziel': 'Du startest die Veranstaltung, legst die Startaufstellung fest, erzeugst den Spielplan '
          'und öffnest die Unterlagen.',
  'material': [],
  'aufgaben': ['Öffne Verwaltung → Veranstaltungen, klicke auf „Bearbeiten“ und schalte die Phase '
               'mit „Laufend“ um. Lies die Abfrage genau. Was ist ab jetzt gesperrt, was bleibt '
               'möglich?',
               'Öffne die Durchführung und Tag 1 über den blauen Button „Durchführung“.',
               'Ordne die Mannschaften per Drag und Drop so, dass „SC Demobogen“ auf Platz 1 '
               'steht, und speichere die Startaufstellung.',
               'Klicke „Spielplan erstellen“. Wie viele Matches mit wie vielen Begegnungen '
               'entstehen? Wer spielt in Match 1 gegen wen?',
               'Öffne unter „Druckdaten“ den Schusszettel, die Setzliste, die Lizenzen und die '
               'Rückennummern. Öffne auch die Beamer-Ansicht in einem neuen Tab.'],
  'kontrolle': ['Tag 1 zeigt Match 1 bis 6, jedes mit zwei Begegnungen (#1 und #2).',
                'Ich weiß, wer den Spielplan erstellt und wer später die Ergebnisse einträgt.']},
 {'nr': 6,
  'titel': 'Ergebnisse per Schusszettel eingeben',
  'rolle': 'Ausrichter',
  'logins': ['ausrichter'],
  'dauer': '15 Minuten',
  'ziel': 'Du trägst die Ergebnisse von zwei Begegnungen vom Papier-Schusszettel ein.',
  'material': [{'titel': 'Ausgefüllte Schusszettel (2 Seiten, liegen als Papier bei)',
                'kopf': ['Seite', 'Begegnung', 'Heim', 'Gast'],
                'zeilen': [['1', 'Match 1, Begegnung #1', 'SV Trainingsheim', 'SC Demobogen'],
                           ['2',
                            'Match 1, Begegnung #2',
                            'BSC Übungsplatz',
                            'Schützenverein Lehrgang']]}],
  'aufgaben': ['Öffne die Durchführung und Tag 1 über den Button „Durchführung“. Was fehlt hier im '
               'Vergleich zum Ligaleiter?',
               'Öffne bei Match 1, Begegnung #1 den „Schusszettel“. Wähle bei beiden Mannschaften '
               'die Schützen Nr. 1, 2 und 3: Tippe die Nummer in das Feld „Nr.“ ein und bestätige '
               'mit Enter, oder klicke die Schützen der Reihe nach an. Dann „Weiter zur Eingabe“.',
               'Tippe die Pfeilwerte vom Papier ein, Satz für Satz und Schütze für Schütze. Pro '
               'Schütze trägst du zuerst den höheren, dann den niedrigeren Wert ein (also 9, 7 und '
               'nicht 7, 9). Die Ziffern 0 bis 9 tragen den Wert ein, die Taste + trägt eine 10 '
               'ein, die Taste − springt zur anderen Mannschaft. Sätze, die nicht mehr gespielt '
               'wurden (auf dem Zettel leer), bleiben leer.',
               'Klicke „Ergebnisse speichern“ und vergleiche mit der Kontrolle unten.',
               'Mache dasselbe für Begegnung #2. Der Gast hat in Satz 2 einen Ringabzug von 10 '
               'Ringen: Trage 10 in der Zeile „Ringabz.“ unter Satz 2 ein.',
               'Sieh dir danach die Tabelle auf der Tagesseite an.'],
  'kontrolle': ['Match 1, Begegnung #1: Satzpunkte 1 : 7, Matchpunkte 0 : 2.',
                'Match 1, Begegnung #2: Satzpunkte 6 : 4, Matchpunkte 2 : 0.',
                'Tabelle: SC Demobogen und BSC Übungsplatz haben je 2 Matchpunkte, die anderen '
                '0.']},
 {'nr': 7,
  'titel': 'Nachmeldung am Wettkampftag',
  'rolle': 'Ausrichter, danach Ligaleiter',
  'logins': ['ausrichter', 'ligaleiter'],
  'dauer': '10 Minuten',
  'ziel': 'Du meldest am Wettkampftag einen neuen Schützen nach und prüfst, wer darüber informiert '
          'wird.',
  'material': [{'titel': 'Meldezettel (liegt als Papier bei)',
                'kopf': ['Feld', 'Wert'],
                'zeilen': [['Mannschaft', 'Schützenverein Lehrgang 1'],
                           ['Name', 'Mira Brandt'],
                           ['Geburtsjahr', '1992'],
                           ['Nationalität', 'DE'],
                           ['Mitgliedsnummer', '-06'],
                           ['Beitrittsdatum', 'heute'],
                           ['Rückennummer', '5']]}],
  'aufgaben': ['Ausrichter: Öffne Durchführung → Tag 1. Klicke im Bereich „Nachmeldung“ auf '
               '„Schütze nachmelden“ und wähle die Mannschaft „Schützenverein Lehrgang 1“.',
               'Wähle „Neues Mitglied anlegen“, trage die Daten vom Meldezettel ein und speichere '
               'die Nachmeldung.',
               'Öffne die PDFs „Lizenzen“ und „Rückennummern“ neu. Ist Mira Brandt enthalten?',
               'Ligaleiter: Melde dich neu an und öffne die Nachrichten. Welche Nachricht liegt '
               'dort, und von wem?',
               'Ligaleiter: Prüfe in der Veranstaltung unter „Gemeldete Mannschaften“ den Kader '
               'der Mannschaft.'],
  'kontrolle': ['Mira Brandt gehört zum Schützenverein Lehrgang, Rückennummer 5.',
                'Beim Ligaleiter liegt eine Nachricht zur Nachmeldung.']},
 {'nr': 8,
  'titel': 'Tabelle und Auswertung',
  'rolle': 'Ligaleiter, danach öffentliche Sicht',
  'logins': ['ligaleiter'],
  'dauer': '15 Minuten',
  'ziel': 'Du liest Tabelle und Ergebnisse, entscheidest einen Gleichstand mit dem Stern, prüfst '
          'die Statistiken und weißt, wie die Veranstaltung abgeschlossen wird.',
  'material': [],
  'aufgaben': ['Öffne Durchführung → Tag 1. Welche Mannschaft führt, mit wie vielen Matchpunkten '
               'und welcher Satzpunkt-Differenz? Was bedeutet die Angabe in Klammern hinter den '
               'Matchpunkten?',
               'Zwei Mannschaften liegen gleichauf, bei beiden steht ein Stern. Welche sind es, '
               'und was haben sie gemeinsam? Wer steht vorne, wenn niemand den Stern setzt?',
               'Klicke den Stern bei der Mannschaft auf Platz 3. Was ändert sich in der Tabelle? '
               'Entferne den Stern danach wieder.',
               'Öffne in einem privaten Fenster (ohne Anmeldung) die Ligaübersicht und die '
               '„Trainingsliga Recurve“. Vergleiche Tabelle, Ergebnisse und Statistiken und öffne '
               'ein Match: Welche Pfeilwerte siehst du je Satz?',
               'Eine Begegnung endet 5 : 5. Wie viele Matchpunkte bekommt jede Mannschaft?',
               'Lies in der Veranstaltung die Abfrage zum Wechsel auf „Abgeschlossen“. Was ändert '
               'sich danach? Bestätige den Wechsel nicht.'],
  'kontrolle': ['Platz 1: SC Demobogen, 9 Matchpunkte, +12. Platz 4: Schützenverein Lehrgang, 3, '
                '−8.',
                'Platz 2 und 3 liegen gleichauf: SV Trainingsheim und BSC Übungsplatz, je 6 '
                'Matchpunkte, −2.',
                'Mit gesetztem Stern rückt die markierte Mannschaft auf Platz 2.']}]
