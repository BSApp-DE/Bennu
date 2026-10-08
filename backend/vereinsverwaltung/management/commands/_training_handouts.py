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

HANDOUTS = [
    {
        'nr': 1,
        'titel': 'Orientierung in der App',
        'rolle': 'Ligaleiter, danach Sportleiter',
        'logins': ['ligaleiter', 'sportleiter'],
        'dauer': '10 Minuten',
        'ziel': 'Du findest Dich in der App zurecht, kennst die öffentliche Sicht und weißt, '
                'wo die Hilfe liegt.',
        'material': [],
        'aufgaben': [
            'Öffne die Adresse Deiner Gruppe, ohne Dich anzumelden. Sieh Dir Startseite, '
            'Ligaübersicht und Vereine an. Welche Reiter hat die Liga? Warum sind Tabelle und '
            'Ergebnisse noch leer? Welche Schützen gehören zum SV Trainingsheim?',
            'Melde Dich als Ligaleiter an. Welche Punkte siehst Du in der Menüleiste? Öffne die '
            'Verwaltung und notiere die Bereiche. Warum ist die Durchführung noch leer?',
            'Öffne Dein Profil. Wechsle die Sprache (DE | EN) und wieder zurück.',
            'Öffne im Benutzermenü die Hilfe und finde den Arbeitsablauf „Veranstaltung '
            'aufsetzen“. Klicke auf einer Seite das Fragezeichen oben rechts.',
            'Melde Dich ab und als Sportleiter an. Vergleiche die Verwaltung mit der des '
            'Ligaleiters. Was fehlt, und warum?',
        ],
        'kontrolle': [
            'Ich kann erklären, was Ligaleiter und Sportleiter sehen und was nicht.',
            'Ich habe die Hilfe gefunden und das Fragezeichen benutzt.',
        ],
    },
    {
        'nr': 2,
        'titel': 'Verein und Schützen verwalten',
        'rolle': 'Sportleiter (SV Trainingsheim)',
        'logins': ['sportleiter'],
        'dauer': '10 Minuten',
        'ziel': 'Du pflegst die Mitglieder Deines Vereins, so wie Deine Sportleiter es täglich tun.',
        'material': [
            {
                'titel': 'Zwei neue Schützen',
                'kopf': ['Vorname', 'Nachname', 'Geburtsjahr', 'Nationalität', 'Mitgliedsnr.', 'Beitritt'],
                'zeilen': [
                    ['Sabine', 'Voigt', '1988', 'DE', '-06', 'heute'],
                    ['Tom', 'Lindner', '2001', 'DE', '-07', 'heute'],
                ],
            },
        ],
        'aufgaben': [
            'Öffne Verwaltung, Vereinsmitglieder. Wie viele Mitglieder siehst Du? Sortiere nach '
            'Nachname und suche nach „Anna“.',
            'Lege mit „Neues Mitglied“ beide Schützen aus der Tabelle an.',
            'Ändere bei Sabine Voigt das Geburtsjahr auf 1989 und speichere. Welche Angaben zum '
            'Geburtsdatum werden aus Datenschutzgründen nicht gespeichert?',
            'Lösche Tom Lindner wieder. Er war noch nie in einer Mannschaft: Was passiert?',
            'Öffne Verwaltung, Vereine und den SV Trainingsheim. Welche Bereiche gibt es?',
            'Prüfe die öffentliche Sicht: Vereine, SV Trainingsheim. Ist Sabine Voigt zu sehen?',
        ],
        'kontrolle': [
            'Sabine Voigt ist angelegt (Geburtsjahr 1989), Tom Lindner ist verschwunden.',
        ],
    },
    {
        'nr': 3,
        'titel': 'Liga pflegen und Veranstaltung aufsetzen',
        'rolle': 'Ligaleiter',
        'logins': ['ligaleiter'],
        'dauer': '15 Minuten',
        'ziel': 'Du legst eine Veranstaltung mit zwei Wettkampftagen an und trägst die Ausrichter ein.',
        'material': [
            {
                'titel': 'Veranstaltung',
                'kopf': ['Feld', 'Wert'],
                'zeilen': [
                    ['Bezeichnung', 'Trainingsliga Recurve (Jahr) (Übung)'],
                    ['Liga', 'Trainingsliga Recurve'],
                    ['Sportjahr', 'aktuelles Jahr'],
                    ['Meldedeadline', 'heute minus 7 Tage'],
                    ['Mannschaftsgröße', '4'],
                    ['Startgeld pro Wettkampftag', '20 €'],
                ],
            },
            {
                'titel': 'Wettkampftage',
                'kopf': ['Tag', 'Datum', 'Ort', 'Beginn', 'Ausrichter'],
                'zeilen': [
                    ['1', 'heute', 'SV Trainingsheim', '10:00', 'SV Trainingsheim'],
                    ['2', 'heute + 14 Tage', 'BSC Übungsplatz', '10:00', 'BSC Übungsplatz'],
                ],
            },
        ],
        'aufgaben': [
            'Öffne Verwaltung, Ligen und bearbeite die „Trainingsliga Recurve“. Ergänze die '
            'Beschreibung um einen Satz und speichere.',
            'Öffne Verwaltung, Veranstaltungen und lege die Veranstaltung aus der Tabelle an.',
            'Öffne die Veranstaltung zum Bearbeiten und füge die zwei Wettkampftage hinzu. '
            'Vergiss die Ausrichter nicht.',
            'Welche Phase hat die Veranstaltung? Lies die Hinweise zur Phasen-Schaltfläche, '
            'schalte aber noch nicht um.',
        ],
        'kontrolle': [
            'Die Veranstaltung hat Größe 4, zwei Wettkampftage mit Ausrichter und steht auf „Geplant“.',
        ],
    },
    {
        'nr': 4,
        'titel': 'Mannschaften melden und einschreiben',
        'rolle': 'Sportleiter, danach Ligaleiter',
        'logins': ['sportleiter', 'ligaleiter'],
        'dauer': '15 Minuten',
        'ziel': 'Der Sportleiter meldet eine Mannschaft samt Kader, der Ligaleiter schreibt alle '
                'vier Mannschaften in die Veranstaltung ein.',
        'material': [],
        'aufgaben': [
            'Sportleiter: Öffne Verwaltung, Vereine und den SV Trainingsheim. Wähle bei der '
            'Wettkampfklasse „Recurve“ und lege mit „Neue Mannschaft“ eine Mannschaft an.',
            'Sportleiter: Öffne die Mannschaft (Symbol „Personen“) und ordne vier Schützen mit den '
            'Rückennummern 1 bis 4 zu.',
            'Ligaleiter: Öffne Verwaltung, Mannschaften mit dem Filter „Pool (ohne Veranstaltung)“. '
            'Wie viele Mannschaften warten dort?',
            'Ligaleiter: Öffne Verwaltung, Veranstaltungen, Bearbeiten, „Gemeldete Mannschaften“. '
            'Klicke „Aus Pool einschreiben“, wähle eine Mannschaft und bestätige mit „Einschreiben“. '
            'Wiederhole das für alle vier.',
            'Melde eine Mannschaft wieder ab und schreibe sie erneut ein. Wann geht das nicht mehr?',
        ],
        'kontrolle': [
            'Die Veranstaltung zeigt „4 / 4 Teams gemeldet“.',
            'Ich kann erklären, warum die Meldung zweistufig ist.',
        ],
    },
    {
        'nr': 5,
        'titel': 'Wettkampftag vorbereiten',
        'rolle': 'Ligaleiter',
        'logins': ['ligaleiter'],
        'dauer': '15 Minuten',
        'ziel': 'Du startest die Veranstaltung, legst die Startaufstellung fest, erzeugst den '
                'Spielplan und öffnest die Unterlagen.',
        'material': [],
        'aufgaben': [
            'Öffne Verwaltung, Veranstaltungen, Bearbeiten und schalte die Phase mit „Laufend“ um. '
            'Lies die Abfrage genau. Was ist ab jetzt gesperrt, was bleibt möglich?',
            'Öffne die Durchführung und Tag 1 über den blauen Button „Durchführung“.',
            'Ordne die Mannschaften per Drag und Drop so, dass „SC Demobogen“ auf Platz 1 steht, '
            'und speichere die Startaufstellung.',
            'Klicke „Spielplan erstellen“. Wie viele Matches mit wie vielen Begegnungen entstehen? '
            'Wer spielt in Match 1 gegen wen?',
            'Öffne unter „Druckdaten“ den Schusszettel, die Setzliste, die Lizenzen und die '
            'Rückennummern. Öffne auch die Beamer-Ansicht in einem neuen Tab.',
        ],
        'kontrolle': [
            'Tag 1 zeigt Match 1 bis 6, jedes mit zwei Begegnungen (#1 und #2).',
            'Ich weiß, wer den Spielplan erstellt und wer später die Ergebnisse einträgt.',
        ],
    },
    {
        'nr': 6,
        'titel': 'Ergebnisse per Schusszettel eingeben',
        'rolle': 'Ausrichter',
        'logins': ['ausrichter'],
        'dauer': '15 Minuten',
        'ziel': 'Du trägst die Ergebnisse von zwei Begegnungen vom Papier-Schusszettel ein.',
        'material': [
            {
                'titel': 'Ausgefüllte Schusszettel (2 Seiten, liegen als Papier bei)',
                'kopf': ['Seite', 'Begegnung', 'Heim', 'Gast'],
                'zeilen': [
                    ['1', 'Match 1, Begegnung #1', 'SV Trainingsheim', 'SC Demobogen'],
                    ['2', 'Match 1, Begegnung #2', 'BSC Übungsplatz', 'Schützenverein Lehrgang'],
                ],
            },
        ],
        'aufgaben': [
            'Öffne die Durchführung und Tag 1 über den Button „Durchführung“. Was siehst Du hier, '
            'was ein Ligaleiter zusätzlich sähe?',
            'Öffne bei Match 1, Begegnung #1 den „Schusszettel“. Wähle bei beiden Mannschaften die '
            'Schützen Nr. 1, 2 und 3: Nummer im Feld „Nr.“ eintippen und mit Enter bestätigen, oder '
            'die Schützen der Reihe nach anklicken. Dann „Weiter zur Eingabe“.',
            'Tippe die Pfeilwerte vom Papier ein, Satz für Satz und Schütze für Schütze. Pro Schütze '
            'trägst Du zuerst den höheren, dann den niedrigeren Wert ein (also 9, 7 und nicht 7, 9). '
            'Ziffern 0 bis 9 tragen den Wert ein, die Taste + trägt eine 10 ein, die Taste − springt zur '
            'anderen Mannschaft. Nicht gespielte Sätze (grau auf dem Zettel) bleiben leer.',
            'Klicke „Ergebnisse speichern“ und vergleiche mit der Kontrolle unten.',
            'Mache dasselbe für Begegnung #2. Der Gast hat in Satz 2 einen Ringabzug von 10 Ringen: '
            'Trage 10 in der Zeile „Ringabz.“ unter Satz 2 ein.',
            'Sieh Dir danach die Tabelle auf der Tagesseite an.',
        ],
        'kontrolle': [
            'Match 1, Begegnung #1: Satzpunkte 1 : 7, Matchpunkte 0 : 2.',
            'Match 1, Begegnung #2: Satzpunkte 6 : 4, Matchpunkte 2 : 0.',
            'Tabelle: SC Demobogen und BSC Übungsplatz haben je 2 Matchpunkte, die anderen 0.',
        ],
    },
    {
        'nr': 7,
        'titel': 'Nachmeldung am Wettkampftag',
        'rolle': 'Ausrichter, danach Ligaleiter',
        'logins': ['ausrichter', 'ligaleiter'],
        'dauer': '10 Minuten',
        'ziel': 'Du meldest am Wettkampftag einen neuen Schützen nach und prüfst, wer darüber '
                'informiert wird.',
        'material': [
            {
                'titel': 'Meldezettel (liegt als Papier bei)',
                'kopf': ['Feld', 'Wert'],
                'zeilen': [
                    ['Mannschaft', 'Schützenverein Lehrgang 1'],
                    ['Name', 'Mira Brandt'],
                    ['Geburtsjahr', '1992'],
                    ['Nationalität', 'DE'],
                    ['Mitgliedsnummer', '-06'],
                    ['Beitrittsdatum', 'heute'],
                    ['Rückennummer', '5'],
                ],
            },
        ],
        'aufgaben': [
            'Ausrichter: Öffne die Durchführung, Tag 1. Klicke im Bereich „Nachmeldung“ auf „Schütze '
            'nachmelden“ und wähle die Mannschaft „Schützenverein Lehrgang 1“.',
            'Wähle „Neues Mitglied anlegen“, trage die Daten vom Meldezettel ein und speichere die '
            'Nachmeldung.',
            'Öffne die PDFs „Lizenzen“ und „Rückennummern“ neu. Ist Mira Brandt enthalten?',
            'Ligaleiter: Melde Dich neu an und öffne die Nachrichten. Welche Nachricht liegt dort, '
            'und von wem?',
            'Ligaleiter: Prüfe in der Veranstaltung unter „Gemeldete Mannschaften“ den Kader der '
            'Mannschaft.',
        ],
        'kontrolle': [
            'Mira Brandt gehört zum Schützenverein Lehrgang, Rückennummer 5.',
            'Beim Ligaleiter liegt eine Nachricht zur Nachmeldung.',
        ],
    },
    {
        'nr': 8,
        'titel': 'Tabelle und Auswertung',
        'rolle': 'Ligaleiter, danach öffentliche Sicht',
        'logins': ['ligaleiter'],
        'dauer': '10 Minuten',
        'ziel': 'Du liest Tabelle und Ergebnisse, prüfst die Statistiken und weißt, wie die '
                'Veranstaltung abgeschlossen wird.',
        'material': [],
        'aufgaben': [
            'Öffne Durchführung, Tag 1. Welche Mannschaft führt, mit wie vielen Matchpunkten und '
            'welcher Satzpunkt-Differenz? Was bedeutet die Angabe in Klammern hinter den '
            'Matchpunkten?',
            'Öffne in einem privaten Fenster (ohne Anmeldung) die Ligaübersicht und die '
            '„Trainingsliga Recurve“. Vergleiche Tabelle, Ergebnisse und Statistiken.',
            'Öffne ein Match: Welche Pfeilwerte siehst Du je Satz? Wie ist der Schnitt?',
            'Zwei Begegnungen enden 5 : 5. Wie viele Matchpunkte bekommt jede Mannschaft?',
            'Lies in der Veranstaltung die Abfrage zum Wechsel auf „Abgeschlossen“. Was ändert '
            'sich danach? Bestätige den Wechsel nicht.',
        ],
        'kontrolle': [
            'Platz 1: SC Demobogen, 8 Matchpunkte, +10. Platz 2: SV Trainingsheim, 7, 0.',
            'Platz 3: BSC Übungsplatz, 6, −2. Platz 4: Schützenverein Lehrgang, 3, −8.',
            'Die öffentliche Tabelle zeigt dieselben Werte.',
        ],
    },
]
