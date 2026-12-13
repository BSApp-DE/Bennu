"""Management-Command: python manage.py seed_druckvorlagen

Seedet System-Standard-Druckvorlagen (ist_standard=True, sichtbarkeit=oeffentlich, owner=None).
Idempotent: kann beliebig oft ausgeführt werden.

Jedes WP (#75-#82) ergänzt einen Eintrag `dokument_typ -> Callable[[], dict]`, der das
pdfme-Template-JSON für die jeweilige Standard-Vorlage konstruiert.
"""
import json
from typing import Callable

from django.core.management.base import BaseCommand

from wettkampf.models import DruckVorlage

# Wortwörtlich @pdfme/common's BLANK_PDF-Konstante — ein leeres A4-Blatt als PDF-Grundlage.
# Nicht von Hand nachbauen: eine frühere, manuell abgetippte Version fehlte das
# `/Filter /FlateDecode` am xref-Stream-Objekt, wodurch der strikte PDF-Parser im
# Designer (`@pdfme/converter`, WASM-basiert) mit "Failed to load PDF page 1" scheiterte —
# pdf-lib beim Merge/Generate tolerierte den Defekt stillschweigend, daher fiel es dort nicht auf.
_BASE_A4_PDF = (
    'data:application/pdf;base64,JVBERi0xLjcKJeLjz9MKNSAwIG9iago8PAovRmlsdGVyIC9G'
    'bGF0ZURlY29kZQovTGVuZ3RoIDM4Cj4+CnN0cmVhbQp4nCvkMlAwUDC1NNUzMVGwMDHUszRSKErl'
    'CtfiyuMK5AIAXQ8GCgplbmRzdHJlYW0KZW5kb2JqCjQgMCBvYmoKPDwKL1R5cGUgL1BhZ2UKL01l'
    'ZGlhQm94IFswIDAgNTk1LjQ0IDg0MS45Ml0KL1Jlc291cmNlcyA8PAo+PgovQ29udGVudHMgNSAw'
    'IFIKL1BhcmVudCAyIDAgUgo+PgplbmRvYmoKMiAwIG9iago8PAovVHlwZSAvUGFnZXMKL0tpZHMg'
    'WzQgMCBSXQovQ291bnQgMQo+PgplbmRvYmoKMSAwIG9iago8PAovVHlwZSAvQ2F0YWxvZwovUGFn'
    'ZXMgMiAwIFIKPj4KZW5kb2JqCjMgMCBvYmoKPDwKL3RyYXBwZWQgKGZhbHNlKQovQ3JlYXRvciAo'
    'U2VyaWYgQWZmaW5pdHkgRGVzaWduZXIgMS4xMC40KQovVGl0bGUgKFVudGl0bGVkLnBkZikKL0Ny'
    'ZWF0aW9uRGF0ZSAoRDoyMDIyMDEwNjE0MDg1OCswOScwMCcpCi9Qcm9kdWNlciAoaUxvdmVQREYp'
    'Ci9Nb2REYXRlIChEOjIwMjIwMTA2MDUwOTA5WikKPj4KZW5kb2JqCjYgMCBvYmoKPDwKL1NpemUg'
    'NwovUm9vdCAxIDAgUgovSW5mbyAzIDAgUgovSUQgWzwyODhCM0VENTAyOEU0MDcyNERBNzNCOUE0'
    'Nzk4OUEwQT4gPEY1RkJGNjg4NkVERDZBQUNBNDRCNEZDRjBBRDUxRDlDPl0KL1R5cGUgL1hSZWYK'
    'L1cgWzEgMiAyXQovRmlsdGVyIC9GbGF0ZURlY29kZQovSW5kZXggWzAgN10KL0xlbmd0aCAzNgo+'
    'PgpzdHJlYW0KeJxjYGD4/5+RUZmBgZHhFZBgDAGxakAEP5BgEmFgAABlRwQJCmVuZHN0cmVhbQpl'
    'bmRvYmoKc3RhcnR4cmVmCjUzMgolJUVPRgo='
)


def _rueckennummern_template() -> dict:
    """Vorlage für die Rückennummer-Karte: Kopfzeile mit Liga-Logo/-Name/Saison, darunter
    dominant die Rückennummer (wichtigste Information), darunter eng zusammenstehend Name
    und Verein des Schützen. Bewusst kein Pixel-perfektes Abbild der alten WeasyPrint-Karte —
    inhaltlich/optisch gleichwertig, kann von Ligaleitern über den Designer weiter verfeinert
    werden.

    Wichtigste Vorgabe aus der alten Lösung: die Karte wird auf A4 gedruckt und in der Mitte
    gefaltet (siehe Vorgänger-Template in `print_views`) — der gesamte Inhalt muss daher in der
    oberen Hälfte des A4-Blatts bleiben (0-148,5mm von 297mm). Alle Positionen unten enden
    spätestens bei y=147mm, mit einem "— HIER FALTEN —"-Hinweis kurz davor.

    Text-Felder sind `readOnly` mit `{platzhalter}`-Ausdruck im `content` (pdfme's eingebaute
    Merge-Syntax) statt eines editierbaren Felds, dessen Name auf einen Merge-Daten-Key passen
    muss — so lässt sich derselbe Platzhalter beliebig oft und auch innerhalb von Fließtext
    wiederverwenden (z.B. "{nachname}, {vorname}" in einem Feld). Rein statischer Text
    (Falz-Hinweis) ist ebenfalls readOnly, aber ohne `{}`-Ausdruck — pdfme rendert den Content
    dann unverändert. Das Bild-Feld (`liga_logo_b64`) bleibt bewusst nicht-readOnly: pdfme
    wertet `{ausdruck}`-Syntax nur bei Text-Typen aus, ein Bild-Platzhalter braucht stattdessen
    einen Feldnamen, der exakt einem Merge-Daten-Key entspricht.
    """
    return {
        'basePdf': _BASE_A4_PDF,
        'schemas': [[
            {
                'name': 'liga_logo_b64', 'type': 'image',
                'position': {'x': 15, 'y': 8}, 'width': 22, 'height': 22,
            },
            {
                'name': 'liga_name', 'type': 'text', 'content': '{liga_name}', 'readOnly': True,
                'position': {'x': 42, 'y': 10}, 'width': 145, 'height': 8,
                'fontSize': 13, 'alignment': 'left',
            },
            {
                'name': 'saison', 'type': 'text', 'content': 'Saison {saison}', 'readOnly': True,
                'position': {'x': 42, 'y': 18}, 'width': 145, 'height': 6,
                'fontSize': 9, 'alignment': 'left', 'fontColor': '#555555',
            },
            {
                # Wichtigste Information der Karte — dominiert die Fläche zwischen Kopfzeile
                # und Name/Verein, doppelt so groß wie eine erste Iteration (100pt).
                'name': 'rueckennummer', 'type': 'text', 'content': '{rueckennummer}', 'readOnly': True,
                'position': {'x': 20, 'y': 32}, 'width': 170, 'height': 86,
                'fontSize': 200, 'alignment': 'center', 'verticalAlignment': 'middle',
            },
            {
                'name': 'name', 'type': 'text', 'content': '{nachname}, {vorname}', 'readOnly': True,
                'position': {'x': 20, 'y': 120}, 'width': 170, 'height': 10,
                'fontSize': 18, 'alignment': 'center',
            },
            {
                'name': 'mannschaft_name', 'type': 'text', 'content': '{mannschaft_name}', 'readOnly': True,
                'position': {'x': 20, 'y': 130}, 'width': 170, 'height': 7,
                'fontSize': 11, 'alignment': 'center', 'fontColor': '#444444',
            },
            {
                'name': 'falz_hinweis', 'type': 'text', 'content': '— HIER FALTEN —', 'readOnly': True,
                'position': {'x': 20, 'y': 141}, 'width': 170, 'height': 6,
                'fontSize': 7, 'alignment': 'center', 'fontColor': '#bbbbbb',
            },
        ]],
    }


def _lizenzen_template() -> dict:
    """Vorlage für die Startlizenz: Kopfzeile mit Lizenznummer, Nachname/Vorname/Verein/
    Mannschaft-Grid, eine dynamische Tabelle "Nachweis der Teilnahme" (eine Zeile pro
    Wettkampftag der Veranstaltung — 4, 6 oder 8, je nach `Veranstaltung.groesse`) sowie
    Unterschriftsblöcke für Schütze und Ligaleiter. Orientiert sich am bisherigen
    WeasyPrint-Layout (siehe Issue #76), kein Pixel-perfektes Abbild.

    Das `table`-Schema (`wettkampftage`) ist pdfme's dynamischer Layout-Typ: seine tatsächliche
    Höhe wird zur Generierungszeit aus der Zeilenanzahl der Merge-Daten berechnet, nachfolgende
    Elemente (Unterschriftsblöcke) werden von pdfme automatisch nach unten verschoben, falls die
    Tabelle größer ausfällt als hier deklariert — daher keine Notwendigkeit, Platz für den
    ungünstigsten Fall (8 Wettkampftage) manuell freizuhalten.

    Wichtig: dieses automatische Verschieben nachfolgender Elemente ("dynamic template
    reflow") funktioniert bei pdfme **nur**, wenn `basePdf` im Blank-Objekt-Format
    (`{width, height, padding}`) vorliegt — nicht bei einem eingebetteten PDF-Byte-String wie
    `_BASE_A4_PDF` (das bei Tabellen/Listen-Schemas zur Laufzeit die Warnung "cannot use
    features such as page breaks or re-layout of other elements" auslöst und Folgeelemente
    bei mehr Zeilen überlappen ließe). Der äußere Rahmen wird daher komplett über das
    `rectangle`-Schema gezeichnet statt über eine Hintergrund-PDF-Seite.
    """
    return {
        'basePdf': {'width': 210, 'height': 297, 'padding': [0, 0, 0, 0]},
        'schemas': [[
            {
                'name': 'rahmen', 'type': 'rectangle', 'readOnly': True,
                'position': {'x': 10, 'y': 10}, 'width': 190, 'height': 277,
                'borderWidth': 1.5, 'borderColor': '#111111', 'color': '',
            },
            {
                'name': 'titel', 'type': 'text', 'content': 'STARTLIZENZ', 'readOnly': True,
                'position': {'x': 20, 'y': 20}, 'width': 110, 'height': 10,
                'fontSize': 20,
            },
            {
                'name': 'untertitel', 'type': 'text', 'content': '{liga_name} · Sportjahr {sportjahr}',
                'readOnly': True,
                'position': {'x': 20, 'y': 31}, 'width': 110, 'height': 6,
                'fontSize': 10, 'fontColor': '#555555',
            },
            {
                'name': 'lizenznummer_label', 'type': 'text', 'content': 'LIZENZNUMMER', 'readOnly': True,
                'position': {'x': 110, 'y': 20}, 'width': 80, 'height': 5,
                'fontSize': 8, 'alignment': 'right', 'fontColor': '#666666',
            },
            {
                'name': 'lizenznummer', 'type': 'text', 'content': '{lizenznummer}', 'readOnly': True,
                'position': {'x': 110, 'y': 25}, 'width': 80, 'height': 8,
                'fontSize': 15, 'alignment': 'right',
            },
            {
                'name': 'kopf_trennlinie', 'type': 'line', 'readOnly': True, 'color': '#333333',
                'position': {'x': 20, 'y': 40}, 'width': 170, 'height': 0.5,
            },
            {
                'name': 'nachname_label', 'type': 'text', 'content': 'NACHNAME', 'readOnly': True,
                'position': {'x': 20, 'y': 48}, 'width': 80, 'height': 5,
                'fontSize': 7, 'fontColor': '#666666',
            },
            {
                'name': 'nachname', 'type': 'text', 'content': '{nachname}', 'readOnly': True,
                'position': {'x': 20, 'y': 53}, 'width': 80, 'height': 8,
                'fontSize': 13,
            },
            {
                'name': 'vorname_label', 'type': 'text', 'content': 'VORNAME', 'readOnly': True,
                'position': {'x': 110, 'y': 48}, 'width': 80, 'height': 5,
                'fontSize': 7, 'fontColor': '#666666',
            },
            {
                'name': 'vorname', 'type': 'text', 'content': '{vorname}', 'readOnly': True,
                'position': {'x': 110, 'y': 53}, 'width': 80, 'height': 8,
                'fontSize': 13,
            },
            {
                'name': 'verein_label', 'type': 'text', 'content': 'VEREIN', 'readOnly': True,
                'position': {'x': 20, 'y': 66}, 'width': 80, 'height': 5,
                'fontSize': 7, 'fontColor': '#666666',
            },
            {
                'name': 'verein_name', 'type': 'text', 'content': '{verein_name}', 'readOnly': True,
                'position': {'x': 20, 'y': 71}, 'width': 80, 'height': 8,
                'fontSize': 13,
            },
            {
                'name': 'mannschaft_label', 'type': 'text', 'content': 'MANNSCHAFT / RÜCKENNR.', 'readOnly': True,
                'position': {'x': 110, 'y': 66}, 'width': 80, 'height': 5,
                'fontSize': 7, 'fontColor': '#666666',
            },
            {
                'name': 'mannschaft_name', 'type': 'text', 'content': '{mannschaft_name} · #{rueckennummer}',
                'readOnly': True,
                'position': {'x': 110, 'y': 71}, 'width': 80, 'height': 8,
                'fontSize': 13,
            },
            {
                'name': 'nachweis_titel', 'type': 'text', 'readOnly': True,
                'content': 'NACHWEIS DER TEILNAHME (JE WETTKAMPFTAG DURCH KR ZU UNTERSCHREIBEN)',
                'position': {'x': 20, 'y': 86}, 'width': 170, 'height': 6,
                'fontSize': 9, 'fontColor': '#555555',
            },
            {
                # `height` ist bewusst auf die tatsächliche Höhe bei 8 Wettkampftagen (Maximum
                # von `Veranstaltung.groesse`) geschätzt: pdfme's dynamischer Seitenumbruch
                # verschiebt Folgeelemente um (tatsächliche - deklarierte Höhe) — bei zu klein
                # deklarierter Höhe würden die Unterschriftsblöcke unnötig auf eine zweite Seite
                # rutschen, obwohl auf Seite 1 noch reichlich Platz ist.
                'name': 'wettkampftage', 'type': 'table',
                'position': {'x': 20, 'y': 94}, 'width': 170, 'height': 100,
                'content': (
                    '[["1. Wettkampftag (05.10.2025)", ""], '
                    '["2. Wettkampftag (18.01.2026)", ""]]'
                ),
                'showHead': True, 'head': ['Wettkampftag', 'Unterschrift KR'],
                'headWidthPercentages': [45, 55],
                'columnStyles': {},
                'tableStyles': {'borderColor': '#555555', 'borderWidth': 0.3},
                'headStyles': {
                    'alignment': 'left', 'verticalAlignment': 'middle',
                    'fontSize': 9, 'lineHeight': 1, 'characterSpacing': 0,
                    'fontColor': '#333333', 'backgroundColor': '#eeeeee',
                    'borderColor': '#555555',
                    'borderWidth': {'top': 0.3, 'right': 0.3, 'bottom': 0.3, 'left': 0.3},
                    'padding': {'top': 3, 'right': 3, 'bottom': 3, 'left': 3},
                },
                'bodyStyles': {
                    # padding.bottom lässt etwas Platz für die handschriftliche Unterschrift
                    # innerhalb der Zelle (kein eigenes CSS-Box-Modell wie im alten
                    # WeasyPrint-Template verfügbar). Bewusst moderat gehalten, damit auch bei
                    # 8 Wettkampftagen (max. `Veranstaltung.groesse`) noch alles auf eine Seite
                    # passt — pdfme's dynamischer Seitenumbruch würde sonst Folgeelemente
                    # (Unterschriftsblöcke) auf eine zweite Seite verschieben.
                    'alignment': 'left', 'verticalAlignment': 'top',
                    'fontSize': 9, 'lineHeight': 1, 'characterSpacing': 0,
                    'fontColor': '#111111', 'backgroundColor': '',
                    'borderColor': '#555555',
                    'borderWidth': {'top': 0.3, 'right': 0.3, 'bottom': 0.3, 'left': 0.3},
                    'padding': {'top': 3, 'right': 3, 'bottom': 5, 'left': 3},
                    'alternateBackgroundColor': '',
                },
            },
            {
                'name': 'sig_linie_schuetze', 'type': 'line', 'readOnly': True, 'color': '#555555',
                'position': {'x': 20, 'y': 250}, 'width': 75, 'height': 0.3,
            },
            {
                'name': 'sig_label_schuetze', 'type': 'text', 'content': 'Unterschrift Schütze', 'readOnly': True,
                'position': {'x': 20, 'y': 251}, 'width': 75, 'height': 5,
                'fontSize': 8, 'fontColor': '#666666',
            },
            {
                'name': 'sig_linie_ligaleiter', 'type': 'line', 'readOnly': True, 'color': '#555555',
                'position': {'x': 115, 'y': 250}, 'width': 75, 'height': 0.3,
            },
            {
                'name': 'sig_label_ligaleiter', 'type': 'text', 'content': 'Unterschrift Ligaleiter', 'readOnly': True,
                'position': {'x': 115, 'y': 251}, 'width': 75, 'height': 5,
                'fontSize': 8, 'fontColor': '#666666',
            },
        ]],
    }


def _setzliste_template() -> dict:
    """Vorlage für die Setzliste: Kopfzeile mit Liga/Veranstaltung links, Wettkampftag-Meta
    rechts, darunter eine Runden×Bahnen-Tabelle. Orientiert sich am bisherigen
    WeasyPrint-Layout (siehe Issue #77), kein Pixel-perfektes Abbild.

    A4 **Querformat** (297×210mm) — anders als Rückennummern/Lizenzen, da die
    Bahnen-Spalten sonst zu schmal würden.

    `tabelle` ist das einzige nicht-readOnly Feld (Feldname = Merge-Daten-Key, analog zu
    Bild-Feldern): pdfme's `table`-Schema-Kopf (`head`) ist Teil der Vorlage, nicht der
    Merge-Daten, kann sich also nicht dynamisch an die tatsächliche Bahnen-Paar-Zahl pro
    Wettkampftag anpassen. Fest ausgelegt auf 4 Bahnen-Paare (Liga-Größe 8, das Maximum aus
    `_SPIELPLAENE`) — bei kleineren Ligen (2-3 Paare) bleiben überzählige Spalten leer.
    """
    return {
        'basePdf': {'width': 297, 'height': 210, 'padding': [0, 0, 0, 0]},
        'schemas': [[
            {
                'name': 'titel', 'type': 'text', 'content': 'SETZLISTE', 'readOnly': True,
                'position': {'x': 15, 'y': 12}, 'width': 150, 'height': 10,
                'fontSize': 20,
            },
            {
                'name': 'untertitel', 'type': 'text', 'content': '{liga_name} · {veranstaltung_name}',
                'readOnly': True,
                'position': {'x': 15, 'y': 23}, 'width': 150, 'height': 6,
                'fontSize': 11, 'fontColor': '#555555',
            },
            {
                'name': 'meta_wettkampftag', 'type': 'text', 'content': '{wettkampftag_tag}. Wettkampftag',
                'readOnly': True,
                'position': {'x': 187, 'y': 12}, 'width': 95, 'height': 6,
                'fontSize': 11, 'alignment': 'right',
            },
            {
                'name': 'meta_datum', 'type': 'text', 'content': '{wettkampftag_datum} · {wettkampftag_uhrzeit}',
                'readOnly': True,
                'position': {'x': 187, 'y': 18.5}, 'width': 95, 'height': 5,
                'fontSize': 9, 'alignment': 'right', 'fontColor': '#444444',
            },
            {
                'name': 'meta_ort', 'type': 'text', 'content': '{wettkampftag_ort}', 'readOnly': True,
                'position': {'x': 187, 'y': 23.5}, 'width': 95, 'height': 5,
                'fontSize': 9, 'alignment': 'right', 'fontColor': '#444444',
            },
            {
                'name': 'kopf_trennlinie', 'type': 'line', 'readOnly': True, 'color': '#333333',
                'position': {'x': 15, 'y': 30}, 'width': 267, 'height': 0.5,
            },
            {
                # Höhe grob auf den ungünstigsten Fall (7 Runden bei Liga-Größe 8) geschätzt —
                # siehe Kommentar zur dynamischen Höhenberechnung bei `rueckennummern`/`lizenzen`
                # weiter oben: zu klein deklariert würde die Fußzeile unnötig auf eine zweite
                # Seite verschieben.
                'name': 'tabelle', 'type': 'table',
                'position': {'x': 15, 'y': 34}, 'width': 267, 'height': 150,
                'content': json.dumps([
                    ['1', 'Scheibe 1: Verein A 1\nScheibe 2: Verein B 2\nM.Pkte: ____', '', '', ''],
                    ['2', 'Scheibe 1: Verein B 2\nScheibe 2: Verein A 1\nM.Pkte: ____', '', '', ''],
                ]),
                'showHead': True,
                'head': ['Runde', 'Scheibe 1+2', 'Scheibe 3+4', 'Scheibe 5+6', 'Scheibe 7+8'],
                'headWidthPercentages': [8, 23, 23, 23, 23],
                'columnStyles': {},
                'tableStyles': {'borderColor': '#555555', 'borderWidth': 0.3},
                'headStyles': {
                    'alignment': 'left', 'verticalAlignment': 'middle',
                    'fontSize': 9, 'lineHeight': 1, 'characterSpacing': 0.3,
                    'fontColor': '#ffffff', 'backgroundColor': '#222222',
                    'borderColor': '#555555',
                    'borderWidth': {'top': 0.3, 'right': 0.3, 'bottom': 0.3, 'left': 0.3},
                    'padding': {'top': 3, 'right': 2, 'bottom': 3, 'left': 2},
                },
                'bodyStyles': {
                    'alignment': 'left', 'verticalAlignment': 'top',
                    'fontSize': 8, 'lineHeight': 1.3, 'characterSpacing': 0,
                    'fontColor': '#111111', 'backgroundColor': '',
                    'borderColor': '#555555',
                    'borderWidth': {'top': 0.3, 'right': 0.3, 'bottom': 0.3, 'left': 0.3},
                    'padding': {'top': 2, 'right': 2, 'bottom': 2, 'left': 2},
                    'alternateBackgroundColor': '',
                },
            },
            {
                'name': 'footer', 'type': 'text', 'content': 'Gedruckt: {print_date}', 'readOnly': True,
                'position': {'x': 202, 'y': 200}, 'width': 80, 'height': 5,
                'fontSize': 7, 'alignment': 'right', 'fontColor': '#888888',
            },
        ]],
    }


def _bogenkontrollliste_team_slot(slot: int, y: float) -> list[dict]:
    """Ein Team-Block (dunkle Titelzeile + Mitglieder-Tabelle) für Slot `slot` (1-4) der
    Bogenkontrollliste, beginnend bei vertikaler Position `y`.

    Die Tabelle ist pdfme's dynamischer Layout-Typ: schrumpft ihre tatsächliche Höhe zur
    Generierungszeit auf die tatsächliche Zeilenzahl der Merge-Daten und schiebt nachfolgende
    Elemente (den nächsten Team-Block) automatisch nach oben nach, wenn ein Team weniger
    Mitglieder hat als hier für 5 Zeilen deklariert — siehe `_bogenkontrollliste_druckdaten`,
    das bis zu 4 Teams pro Seite stapelt. Ein unbenutzter Slot (Liga-Größe kein Vielfaches von
    4) bekommt leere Merge-Daten: die Tabelle schrumpft auf ihre reine Kopfzeile, die
    Titelzeile bleibt als schmaler dunkler Balken sichtbar (statisches Rechteck, nicht
    daten-getrieben) — kleiner, aber unvermeidbarer Leerraum auf der letzten Seite.
    """
    p = f'team{slot}_'
    return [
        {
            'name': f'{p}bg', 'type': 'rectangle', 'readOnly': True,
            'position': {'x': 15, 'y': y}, 'width': 180, 'height': 9,
            'color': '#222222', 'borderWidth': 0, 'borderColor': '',
        },
        {
            'name': f'{p}name', 'type': 'text', 'content': f'{{{p}name}}', 'readOnly': True,
            'position': {'x': 18, 'y': y + 1.5}, 'width': 110, 'height': 6,
            'fontSize': 12, 'fontColor': '#ffffff',
        },
        {
            'name': f'{p}verein', 'type': 'text', 'content': f'{{{p}verein_name}}', 'readOnly': True,
            'position': {'x': 130, 'y': y + 2}, 'width': 62, 'height': 5,
            'fontSize': 9, 'alignment': 'right', 'fontColor': '#dddddd',
        },
        {
            # Höhe auf 5 Zeilen (typische Kadergröße) ausgelegt. pdfme's dynamischer
            # Seitenumbruch schiebt den nächsten Team-Block nach oben (schrumpft) oder nach
            # unten (wächst) nach — bei einem außergewöhnlich großen Kader rutscht der Rest
            # automatisch auf eine Folgeseite, statt abgeschnitten zu werden.
            'name': f'{p}tabelle', 'type': 'table',
            'position': {'x': 15, 'y': y + 9}, 'width': 180, 'height': 8 + 5 * 7,
            'content': json.dumps([
                ['1', 'Anna Adler', '', '', '', '', '', '', '', '', '', ''],
                ['2', 'Bert Berger', '', '', '', '', '', '', '', '', '', ''],
            ]),
            'showHead': True,
            'head': [
                'RNR.', 'Name', 'Anw.', 'Bogen-OK',
                'M 1', 'M 2', 'M 3', 'M 4', 'M 5', 'M 6', 'M 7', 'Bemerkungen',
            ],
            'headWidthPercentages': [5, 22, 7, 8, 6, 6, 6, 6, 6, 6, 6, 16],
            'columnStyles': {
                'alignment': {0: 'center', 2: 'center', 3: 'center', 4: 'center', 5: 'center',
                              6: 'center', 7: 'center', 8: 'center', 9: 'center', 10: 'center'},
            },
            'tableStyles': {'borderColor': '#555555', 'borderWidth': 0.3},
            'headStyles': {
                'alignment': 'left', 'verticalAlignment': 'middle',
                'fontSize': 8, 'lineHeight': 1, 'characterSpacing': 0,
                'fontColor': '#333333', 'backgroundColor': '#eeeeee',
                'borderColor': '#555555',
                'borderWidth': {'top': 0.3, 'right': 0.3, 'bottom': 0.3, 'left': 0.3},
                'padding': {'top': 2, 'right': 1, 'bottom': 2, 'left': 1},
            },
            'bodyStyles': {
                'alignment': 'left', 'verticalAlignment': 'middle',
                'fontSize': 8, 'lineHeight': 1, 'characterSpacing': 0,
                'fontColor': '#111111', 'backgroundColor': '',
                'borderColor': '#555555',
                'borderWidth': {'top': 0.3, 'right': 0.3, 'bottom': 0.3, 'left': 0.3},
                'padding': {'top': 2, 'right': 1, 'bottom': 2, 'left': 1},
                'alternateBackgroundColor': '',
            },
        },
    ]


def _bogenkontrollliste_template() -> dict:
    """Vorlage für die Bogenkontrollliste: Kopfzeile mit Liga/Veranstaltung links,
    Wettkampftag-Meta rechts, darunter bis zu 4 gestapelte Team-Blöcke (dunkle Titelzeile +
    Mitglieder-Tabelle mit Anwesenheit/Bogen-OK/Match-Ankreuzspalten je Team). Ein Datensatz =
    eine Seite mit bis zu 4 Mannschaften (siehe `_bogenkontrollliste_team_slot` zum
    Nachrück-Mechanismus), orientiert am bisherigen WeasyPrint-Layout (siehe Issue #78), kein
    Pixel-perfektes Abbild.

    Tabellenkopf ist fix auf 7 Match-Spalten (M1-M7) ausgelegt (siehe
    `druckvorlage._BOGENKONTROLLE_MAX_MATCHES` — Liga-Größe 8 hat max. 7 Runden im
    Satzsystem); bei kürzeren Wettkampftagen bleiben überzählige Spalten leer.

    Anw./Bogen-OK/Match-Zellen bleiben inhaltsleer — die Zellrahmen der Tabelle bilden die
    Ankreuz-Box rein optisch ab, ohne von der Glyphen-Abdeckung eines Unicode-Checkbox-
    Zeichens (☐) durch die pdfme-Default-Schriftart abzuhängen.
    """
    kopf: list[dict] = [
        {
            'name': 'titel', 'type': 'text', 'content': 'BOGENKONTROLLLISTE', 'readOnly': True,
            'position': {'x': 15, 'y': 12}, 'width': 120, 'height': 10,
            'fontSize': 18,
        },
        {
            'name': 'untertitel', 'type': 'text', 'content': '{liga_name} · {veranstaltung_name}',
            'readOnly': True,
            'position': {'x': 15, 'y': 23}, 'width': 120, 'height': 6,
            'fontSize': 10, 'fontColor': '#555555',
        },
        {
            'name': 'meta_wettkampftag', 'type': 'text', 'content': '{wettkampftag_tag}. Wettkampftag',
            'readOnly': True,
            'position': {'x': 110, 'y': 12}, 'width': 85, 'height': 6,
            'fontSize': 11, 'alignment': 'right',
        },
        {
            'name': 'meta_datum', 'type': 'text', 'content': '{wettkampftag_datum}', 'readOnly': True,
            'position': {'x': 110, 'y': 18.5}, 'width': 85, 'height': 5,
            'fontSize': 9, 'alignment': 'right', 'fontColor': '#444444',
        },
        {
            'name': 'meta_ort', 'type': 'text', 'content': '{wettkampftag_ort}', 'readOnly': True,
            'position': {'x': 110, 'y': 23.5}, 'width': 85, 'height': 5,
            'fontSize': 9, 'alignment': 'right', 'fontColor': '#444444',
        },
        {
            'name': 'kopf_trennlinie', 'type': 'line', 'readOnly': True, 'color': '#333333',
            'position': {'x': 15, 'y': 30}, 'width': 180, 'height': 0.5,
        },
    ]
    # 4 Team-Slots à 9mm Titelzeile + 43mm Tabelle (5 Zeilen) + 2mm Abstand = 54mm/Slot,
    # beginnend bei y=34 — endet bei y=250, passt mit Reserve auf eine A4-Seite (297mm).
    slots = [
        field
        for i in range(4)
        for field in _bogenkontrollliste_team_slot(i + 1, 34 + i * 54)
    ]
    return {
        'basePdf': {'width': 210, 'height': 297, 'padding': [0, 0, 0, 0]},
        'schemas': [kopf + slots],
    }


# Exaktes Visitenkarten-Bogen-Raster (Issue #79): 2 Spalten × 5 Zeilen, 85×54mm je Karte.
# Werte 1:1 aus der alten `meldezettel.html` (CSS-Grid) übernommen — dort bereits exakt
# kalibriert: 85+10(Spaltenabstand)+85=180=210-15(links)-15(rechts);
# 5×54+4×1,75(Zeilenabstand)=277=297-10(oben)-10(unten).
_MELDEZETTEL_CARD_W = 85
_MELDEZETTEL_CARD_H = 54
_MELDEZETTEL_COL_X = [15, 110]
_MELDEZETTEL_ROW_Y = [10, 65.75, 121.5, 177.25, 233]

# Muss mit `druckvorlage._MELDEZETTEL_MAX_MATCHES` übereinstimmen (max. Match-Karten-Slots).
_MELDEZETTEL_MAX_MATCHES = 7


def _meldezettel_kopf_karte() -> list[dict]:
    """Kopf-Karte (Zeile 1, spannt beide Spalten = 180×54mm): Titel/Liga links, Team rechts,
    darunter zweispaltige Schützen-Liste."""
    x, y = _MELDEZETTEL_COL_X[0], _MELDEZETTEL_ROW_Y[0]
    w = (_MELDEZETTEL_COL_X[1] + _MELDEZETTEL_CARD_W) - _MELDEZETTEL_COL_X[0]  # 180mm, beide Spalten
    return [
        {
            'name': 'kopf_rahmen', 'type': 'rectangle', 'readOnly': True,
            'position': {'x': x, 'y': y}, 'width': w, 'height': _MELDEZETTEL_CARD_H,
            'color': '', 'borderWidth': 0.3, 'borderColor': '#999999',
        },
        {
            'name': 'kopf_titel', 'type': 'text', 'content': 'MELDEZETTEL', 'readOnly': True,
            'position': {'x': x + 3, 'y': y + 2}, 'width': 100, 'height': 5,
            'fontSize': 10,
        },
        {
            'name': 'kopf_untertitel',
            'type': 'text', 'content': '{liga_name} · {wettkampftag_tag}. Wettkampftag · {wettkampftag_datum}',
            'readOnly': True,
            'position': {'x': x + 3, 'y': y + 7}, 'width': 100, 'height': 4,
            'fontSize': 6.5, 'fontColor': '#666666',
        },
        {
            'name': 'kopf_team_name', 'type': 'text', 'content': '{team_name}', 'readOnly': True,
            'position': {'x': x + w - 78, 'y': y + 2}, 'width': 75, 'height': 5,
            'fontSize': 10, 'alignment': 'right',
        },
        {
            'name': 'kopf_team_sub', 'type': 'text', 'content': '{verein_name} · {ausrichter_name}', 'readOnly': True,
            'position': {'x': x + w - 78, 'y': y + 7}, 'width': 75, 'height': 4,
            'fontSize': 6.5, 'alignment': 'right', 'fontColor': '#666666',
        },
        {
            'name': 'kopf_trennlinie', 'type': 'line', 'readOnly': True, 'color': '#444444',
            'position': {'x': x + 3, 'y': y + 13}, 'width': w - 6, 'height': 0.4,
        },
        {
            'name': 'schuetzen_col1', 'type': 'text', 'content': '{schuetzen_col1}', 'readOnly': True,
            'position': {'x': x + 3, 'y': y + 15}, 'width': (w - 6) / 2 - 2.5, 'height': _MELDEZETTEL_CARD_H - 17,
            'fontSize': 7.5, 'lineHeight': 1.9,
        },
        {
            'name': 'schuetzen_col_trenner', 'type': 'line', 'readOnly': True, 'color': '#cccccc',
            'position': {'x': x + w / 2, 'y': y + 15}, 'width': 0.3, 'height': _MELDEZETTEL_CARD_H - 17,
        },
        {
            'name': 'schuetzen_col2', 'type': 'text', 'content': '{schuetzen_col2}', 'readOnly': True,
            'position': {'x': x + w / 2 + 2.5, 'y': y + 15}, 'width': (w - 6) / 2 - 2.5,
            'height': _MELDEZETTEL_CARD_H - 17,
            'fontSize': 7.5, 'lineHeight': 1.9,
        },
    ]


def _meldezettel_match_karte(n: int, x: float, y: float) -> list[dict]:
    """Eine Match-Karte (85×54mm) an Position (x, y) für Match-Slot `n` (1-7). Rückennummern-
    Boxen und Unterschriftszeile sind statisch (kein Merge-Daten-Bezug), nur Match-Nr./Scheibe/
    Team-Name sind datengetrieben."""
    p = f'match{n}_'
    box_w, gap = 24, 3.5
    boxes: list[dict] = []
    for i in range(3):
        bx = x + 2.5 + i * (box_w + gap)
        boxes += [
            {
                'name': f'{p}box{i}_rahmen', 'type': 'rectangle', 'readOnly': True,
                'position': {'x': bx, 'y': y + 22}, 'width': box_w, 'height': 17,
                'color': '', 'borderWidth': 0.4, 'borderColor': '#555555',
            },
            {
                'name': f'{p}box{i}_label', 'type': 'text', 'content': 'RNr.', 'readOnly': True,
                'position': {'x': bx, 'y': y + 24}, 'width': box_w, 'height': 3.5,
                'fontSize': 5, 'alignment': 'center', 'fontColor': '#aaaaaa',
            },
            {
                'name': f'{p}box{i}_linie', 'type': 'line', 'readOnly': True, 'color': '#888888',
                'position': {'x': bx + box_w / 2 - 7, 'y': y + 36}, 'width': 14, 'height': 0.4,
            },
        ]
    return [
        {
            'name': f'{p}rahmen', 'type': 'rectangle', 'readOnly': True,
            'position': {'x': x, 'y': y}, 'width': _MELDEZETTEL_CARD_W, 'height': _MELDEZETTEL_CARD_H,
            'color': '', 'borderWidth': 0.3, 'borderColor': '#999999',
        },
        {
            'name': f'{p}label_nr', 'type': 'text', 'content': f'Match {{{p}nr}}', 'readOnly': True,
            'position': {'x': x + 2.5, 'y': y + 2}, 'width': 40, 'height': 4,
            'fontSize': 7,
        },
        {
            'name': f'{p}label_scheibe', 'type': 'text', 'content': f'Scheibe {{{p}scheibe}}', 'readOnly': True,
            'position': {'x': x + 42.5, 'y': y + 2}, 'width': 40, 'height': 4,
            'fontSize': 6.5, 'alignment': 'right',
        },
        {
            'name': f'{p}wtag', 'type': 'text', 'content': '{wettkampftag_tag}. Wettkampftag · {wettkampftag_datum}',
            'readOnly': True,
            'position': {'x': x + 2.5, 'y': y + 6.5}, 'width': 80, 'height': 3.5,
            'fontSize': 5.5, 'fontColor': '#888888',
        },
        {
            'name': f'{p}team_name', 'type': 'text', 'content': '{team_name}', 'readOnly': True,
            'position': {'x': x + 2.5, 'y': y + 10.5}, 'width': 80, 'height': 6,
            'fontSize': 10,
        },
        {
            'name': f'{p}team_linie', 'type': 'line', 'readOnly': True, 'color': '#444444',
            'position': {'x': x + 2.5, 'y': y + 16.5}, 'width': 80, 'height': 0.4,
        },
        {
            'name': f'{p}rnr_label', 'type': 'text', 'content': 'RÜCKENNUMMERN (3 ZU MELDEN)', 'readOnly': True,
            'position': {'x': x + 2.5, 'y': y + 18}, 'width': 80, 'height': 3.5,
            'fontSize': 5.5, 'fontColor': '#888888',
        },
        *boxes,
        {
            'name': f'{p}sig_linie_ober', 'type': 'line', 'readOnly': True, 'color': '#bbbbbb',
            'position': {'x': x + 2.5, 'y': y + 41}, 'width': 80, 'height': 0.3,
        },
        {
            'name': f'{p}sig_label', 'type': 'text', 'content': 'Unterschrift Mannschaftsführer', 'readOnly': True,
            'position': {'x': x + 2.5, 'y': y + 42.5}, 'width': 80, 'height': 3.5,
            'fontSize': 5.5, 'fontColor': '#777777',
        },
        {
            'name': f'{p}sig_linie', 'type': 'line', 'readOnly': True, 'color': '#333333',
            'position': {'x': x + 2.5, 'y': y + 49.5}, 'width': 80, 'height': 0.4,
        },
    ]


def _meldezettel_lizenz_karte(x: float, y: float) -> list[dict]:
    """Lizenzen-Rückgabe-Karte (85×54mm), fest auf dem letzten Kartenplatz (Issue #79: PDFme
    kennt keinen Grid-Auto-Flow für unterschiedliche Karten-Typen, anders als die alte
    CSS-Grid-Vorlage — bei weniger als 7 Runden bleibt daher eine Lücke vor dieser Karte)."""
    return [
        {
            'name': 'lz_rahmen', 'type': 'rectangle', 'readOnly': True,
            'position': {'x': x, 'y': y}, 'width': _MELDEZETTEL_CARD_W, 'height': _MELDEZETTEL_CARD_H,
            'color': '', 'borderWidth': 0.3, 'borderColor': '#999999',
        },
        {
            'name': 'lz_titel', 'type': 'text', 'content': 'LIZENZEN ZURÜCKGEGEBEN', 'readOnly': True,
            'position': {'x': x + 2.5, 'y': y + 2}, 'width': 80, 'height': 4,
            'fontSize': 8,
        },
        {
            'name': 'lz_titel_linie', 'type': 'line', 'readOnly': True, 'color': '#444444',
            'position': {'x': x + 2.5, 'y': y + 7}, 'width': 80, 'height': 0.4,
        },
        {
            'name': 'lz_sub', 'type': 'text', 'content': '{team_name} · {wettkampftag_datum}', 'readOnly': True,
            'position': {'x': x + 2.5, 'y': y + 8.5}, 'width': 80, 'height': 4,
            'fontSize': 6, 'fontColor': '#555555',
        },
        {
            'name': 'lz_statement',
            'type': 'text', 'content': 'Alle {schuetzen_anzahl} Lizenzen wurden vollständig zurückgegeben.',
            'readOnly': True,
            'position': {'x': x + 2.5, 'y': y + 14}, 'width': 80, 'height': 10,
            'fontSize': 7, 'lineHeight': 1.4, 'fontColor': '#333333',
        },
        {
            'name': 'lz_sig_label', 'type': 'text', 'content': 'Unterschrift Empfänger', 'readOnly': True,
            'position': {'x': x + 2.5, 'y': y + 40}, 'width': 80, 'height': 3.5,
            'fontSize': 5.5, 'fontColor': '#888888',
        },
        {
            'name': 'lz_sig_linie', 'type': 'line', 'readOnly': True, 'color': '#444444',
            'position': {'x': x + 2.5, 'y': y + 45.5}, 'width': 80, 'height': 0.4,
        },
        {
            'name': 'lz_footer', 'type': 'text', 'content': 'Ausrichter: _______________________', 'readOnly': True,
            'position': {'x': x + 2.5, 'y': y + 48}, 'width': 80, 'height': 4,
            'fontSize': 5.5, 'fontColor': '#777777',
        },
    ]


def _meldezettel_template() -> dict:
    """Vorlage für den Meldezettel: exaktes Visitenkarten-Bogen-Raster (2 Spalten × 5 Zeilen,
    85×54mm je Karte, siehe `_MELDEZETTEL_CARD_W`/`_MELDEZETTEL_ROW_Y`). Zeile 1 ist eine
    Kopf-Karte über beide Spalten (Schützen-Übersicht), die 8 restlichen Kartenplätze
    (Zeile 2-5 × 2 Spalten) sind Match-Karten (Slot 1-7) + fest die Lizenzen-Rückgabe-Karte auf
    dem letzten Platz. Orientiert an der bisherigen WeasyPrint-Vorlage (Issue #79), inhaltlich
    möglichst deckungsgleich — die exakten Außen-Maße des Kartenrasters sind 1:1 übernommen,
    da sie auf einen real existierenden, vorgestanzten Visitenkarten-Bogen passen müssen.
    """
    slot_positions = [
        (row_y, col_x)
        for row_y in _MELDEZETTEL_ROW_Y[1:]
        for col_x in _MELDEZETTEL_COL_X
    ]
    match_slots = [
        field
        for i, (row_y, col_x) in enumerate(slot_positions[:_MELDEZETTEL_MAX_MATCHES])
        for field in _meldezettel_match_karte(i + 1, col_x, row_y)
    ]
    lizenz_y, lizenz_x = slot_positions[_MELDEZETTEL_MAX_MATCHES]
    lizenz_slot = _meldezettel_lizenz_karte(lizenz_x, lizenz_y)

    return {
        'basePdf': {'width': 210, 'height': 297, 'padding': [0, 0, 0, 0]},
        'schemas': [_meldezettel_kopf_karte() + match_slots + lizenz_slot],
    }


# Muss mit `druckvorlage._ERGEBNISLISTE_MAX_ROUNDS` übereinstimmen.
_ERGEBNISLISTE_MAX_ROUNDS = 7
_ERGEBNISLISTE_HEAD = [
    '', 'S1', 'S2', 'S3', 'S4', 'S5', '', 'S1', 'S2', 'S3', 'S4', 'S5', 'Satzpunkte', 'Matchpunkte',
]
_ERGEBNISLISTE_HEAD_WIDTHS = [20, 4, 4, 4, 4, 4, 20, 4, 4, 4, 4, 4, 10, 10]
_ERGEBNISLISTE_COLUMN_ALIGNMENT = {i: 'center' for i in (1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13)}


def _ergebnisliste_round_slot(n: int, y: float, show_head: bool) -> list[dict]:
    """Ein Runden-Block (dunkler "Match N"-Balken + Begegnungs-Tabelle) für Runden-Slot `n`
    (1-7), beginnend bei vertikaler Position `y`. Nur Slot 1 zeigt die Spalten-Kopfzeile
    (S1-S5 etc.) — wie im alten Layout, das den Tabellenkopf auch nur einmal oben zeigt, nicht
    vor jeder Runde erneut."""
    p = f'round{n}_'
    return [
        {
            'name': f'{p}bg', 'type': 'rectangle', 'readOnly': True,
            'position': {'x': 10, 'y': y}, 'width': 190, 'height': 5,
            'color': '#555555', 'borderWidth': 0, 'borderColor': '',
        },
        {
            'name': f'{p}label', 'type': 'text', 'content': f'Match {{{p}nr}}', 'readOnly': True,
            'position': {'x': 10, 'y': y + 0.8}, 'width': 190, 'height': 4,
            'fontSize': 8, 'alignment': 'center', 'fontColor': '#ffffff',
        },
        {
            'name': f'{p}tabelle', 'type': 'table',
            'position': {'x': 10, 'y': y + 5}, 'width': 190,
            'height': (5 if show_head else 0) + 4 * 6,
            'content': json.dumps([
                ['SV Adler Testheim 1', '21', '22', '23', '24', '25',
                 'BSC Blauer Pfeil 2', '20', '21', '22', '23', '24', '3 : 1', '2 : 0'],
            ]),
            'showHead': show_head,
            'head': _ERGEBNISLISTE_HEAD,
            'headWidthPercentages': _ERGEBNISLISTE_HEAD_WIDTHS,
            'columnStyles': {'alignment': _ERGEBNISLISTE_COLUMN_ALIGNMENT},
            'tableStyles': {'borderColor': '#999999', 'borderWidth': 0.2},
            'headStyles': {
                'alignment': 'center', 'verticalAlignment': 'middle',
                'fontSize': 6.5, 'lineHeight': 1, 'characterSpacing': 0,
                'fontColor': '#ffffff', 'backgroundColor': '#333333',
                'borderColor': '#999999',
                'borderWidth': {'top': 0.2, 'right': 0.2, 'bottom': 0.2, 'left': 0.2},
                'padding': {'top': 1.5, 'right': 1, 'bottom': 1.5, 'left': 1},
            },
            'bodyStyles': {
                'alignment': 'left', 'verticalAlignment': 'middle',
                'fontSize': 7, 'lineHeight': 1, 'characterSpacing': 0,
                'fontColor': '#111111', 'backgroundColor': '',
                'borderColor': '#dddddd',
                'borderWidth': {'top': 0.2, 'right': 0.2, 'bottom': 0.2, 'left': 0.2},
                'padding': {'top': 1, 'right': 1, 'bottom': 1, 'left': 1},
                'alternateBackgroundColor': '#f6f6f6',
            },
        },
    ]


def _ergebnisliste_template() -> dict:
    """Vorlage für die öffentliche Ergebnisliste (Issue #80, WP7): Titelzeile, darunter bis zu
    7 Runden-Blöcke (dunkler "Match N"-Balken + Begegnungs-Tabelle je Runde — analog zum
    bisherigen WeasyPrint-Layout, siehe `_ergebnisliste_round_slot`), darunter Titel „Tabelle"
    + eine Tabelle mit dem Tabellenstand.

    Alle Tabellen sind pdfme's dynamischer Layout-Typ: jede rückt zur Generierungszeit
    automatisch direkt hinter die vorherige nach — schrumpft oder wächst abhängig von der
    tatsächlichen Zeilenzahl (siehe `_bogenkontrollliste_team_slot` für das gleiche, bereits
    erprobte Nachrück-Prinzip). Ungenutzte Runden-Slots (weniger als 7 Runden) hinterlassen
    einen schmalen Leerraum (der "Match N"-Balken ist statisch, kann nicht datengetrieben
    kollabieren — gleiche Einschränkung wie bei der Bogenkontrollliste, WP5).
    """
    kopf: list[dict] = [
        {
            'name': 'titel', 'type': 'text', 'content': '{wettkampftag_tag}. Wettkampftag – {liga_name}',
            'readOnly': True,
            'position': {'x': 10, 'y': 10}, 'width': 190, 'height': 7,
            'fontSize': 13, 'alignment': 'center',
        },
        {
            'name': 'untertitel', 'type': 'text', 'content': 'Saison {sportjahr} – {sportjahr_ende}',
            'readOnly': True,
            'position': {'x': 10, 'y': 17.5}, 'width': 190, 'height': 5,
            'fontSize': 9, 'alignment': 'center', 'fontColor': '#444444',
        },
        {
            'name': 'kopf_trennlinie', 'type': 'line', 'readOnly': True, 'color': '#333333',
            'position': {'x': 10, 'y': 23}, 'width': 190, 'height': 0.5,
        },
    ]
    # Slot 1: 5mm Kopfzeile + 5mm Balken + 4×6mm Zeilen = 34mm; Slots 2-7: ohne Kopfzeile = 29mm.
    rounds: list[dict] = []
    y = 26.0
    for n in range(1, _ERGEBNISLISTE_MAX_ROUNDS + 1):
        show_head = n == 1
        rounds += _ergebnisliste_round_slot(n, y, show_head)
        y += 5 + (5 if show_head else 0) + 4 * 6

    standings: list[dict] = [
        {
            'name': 'tabelle_titel', 'type': 'text', 'content': 'Tabelle', 'readOnly': True,
            'position': {'x': 10, 'y': y + 2}, 'width': 190, 'height': 6,
            'fontSize': 10, 'alignment': 'center',
        },
        {
            'name': 'standings_tabelle', 'type': 'table',
            'position': {'x': 52.75, 'y': y + 9}, 'width': 104.5, 'height': 60,
            'content': json.dumps([
                ['1', 'SV Adler Testheim 1', '+4', '6 : 2'],
                ['2', 'BSC Blauer Pfeil 2', '-4', '2 : 6'],
            ]),
            'showHead': True,
            'head': ['Platz', 'Mannschaft', 'Differenz', 'Punkte'],
            'headWidthPercentages': [10, 50, 20, 20],
            'columnStyles': {
                'alignment': {0: 'center', 2: 'center', 3: 'center'},
            },
            'tableStyles': {'borderColor': '#999999', 'borderWidth': 0.2},
            'headStyles': {
                'alignment': 'center', 'verticalAlignment': 'middle',
                'fontSize': 7, 'lineHeight': 1, 'characterSpacing': 0,
                'fontColor': '#ffffff', 'backgroundColor': '#333333',
                'borderColor': '#999999',
                'borderWidth': {'top': 0.2, 'right': 0.2, 'bottom': 0.2, 'left': 0.2},
                'padding': {'top': 1.5, 'right': 1.5, 'bottom': 1.5, 'left': 1.5},
            },
            'bodyStyles': {
                'alignment': 'left', 'verticalAlignment': 'middle',
                'fontSize': 7.5, 'lineHeight': 1, 'characterSpacing': 0,
                'fontColor': '#111111', 'backgroundColor': '',
                'borderColor': '#dddddd',
                'borderWidth': {'top': 0.2, 'right': 0.2, 'bottom': 0.2, 'left': 0.2},
                'padding': {'top': 1, 'right': 1.5, 'bottom': 1, 'left': 1.5},
                'alternateBackgroundColor': '#f6f6f6',
            },
        },
    ]

    return {
        'basePdf': {'width': 210, 'height': 297, 'padding': [0, 0, 0, 0]},
        'schemas': [kopf + rounds + standings],
    }


# Exakter Abstands-Fix aus Issue #69/#81: 6mm Rand oben/unten (übernommen aus der alten
# `@page { margin: 6mm 8mm }`), je Zettel-Hälfte 130mm (übernommen aus der alten
# `.sz-half { height: 130mm }`) — der GESAMTE dadurch gewonnene Freiraum wandert in die Lücke
# um die Schnittkante: 6 + 130 + 25 + 130 + 6 = 297mm exakt. Vorher lag die zweite Hälfte
# direkt hinter der ersten (Lücke ~12mm), wodurch der komplette Rest (~19mm) ungenutzt am
# Seitenende verblieb, statt symmetrisch verteilt zu werden.
_SCHUSSZETTEL_PAGE_MARGIN = 6
_SCHUSSZETTEL_HALF_HEIGHT = 130
_SCHUSSZETTEL_GAP = 25
_SCHUSSZETTEL_BOX_X = 10
_SCHUSSZETTEL_BOX_W = 190
_SCHUSSZETTEL_BOX_H = 124
# Mini-Ergebnistabelle rechts oben: Lage/Breite/Spalten. Die Match-Header-Namen links davon
# (`mh_heim`/`mh_gast`, ab x+33) enden 2 mm vor der Tabelle.
_SCORE_TABLE_DX = 88
_SCORE_TABLE_W = 100
_SCORE_NAME_W = _SCORE_TABLE_DX - 33 - 2
_SCORE_TABLE_HEAD_PCT = [36, 8, 8, 8, 8, 8, 12, 12]
# Vorheriger Stand (vor dem Umbruch-Fix) — nur zum Erkennen unveränderter Vorlagen.
_SCORE_TABLE_OLD_HEAD_PCT = [28, 9, 9, 9, 9, 9, 13.5, 13.5]


def _schusszettel_haelfte(prefix: str, y: float) -> list[dict]:
    """Eine Zettel-Hälfte (äußere Kopfzeile + umrandete Box) für Merge-Feld-Präfix `prefix`
    ('erste_' oder 'zweite_'), beginnend bei absoluter Seiten-Position `y`.

    Inhalt/Aufbau ist 1:1 vom alten WeasyPrint-Layout übernommen (Match-Header mit
    Mini-Ergebnisraster, Schützen-Tabelle mit 5 Sätzen × Pfeil1/Pfeil2, Ringabzug-Spalte,
    Unterschriftenzeilen, QR-Code) — nur die Position auf der Seite ändert sich (siehe
    `_SCHUSSZETTEL_GAP`-Kommentar oben). Der zweizeilige Tabellenkopf der alten Schützen-Tabelle
    ("1. Satz/Pfeile" + "Pfeil 1"/"Pfeil 2") wird einzeilig ("1.S P1", "1.S P2", …) abgebildet,
    da PDFme kein Rowspan/Colspan im Tabellenkopf kennt.
    """
    p = prefix
    x, w = _SCHUSSZETTEL_BOX_X, _SCHUSSZETTEL_BOX_W
    box_top = y + 5.5

    # Zwei getrennte Stil-Sets: die Schützen-/Ringabzug-Tabelle ist ein echtes Ausfüll-Formular
    # (per Hand mit Stift) und braucht daher großzügige Zeilenhöhe — die kommt bei PDFme aus dem
    # Zell-Padding, nicht aus der deklarierten Tabellen-`height` (die bestimmt nur, wo
    # nachfolgende Elemente positioniert werden). Die Mini-Ergebnistabelle rechts oben zeigt nur
    # feste Werte (kein Ausfüllen), bleibt daher kompakt, damit sie nicht in die Schützen-/
    # Ringabzug-Tabelle darunter hineinwächst (siehe Kommentar dort).
    tabelle_head_styles = {
        'alignment': 'center', 'verticalAlignment': 'middle',
        'fontSize': 6, 'lineHeight': 1, 'characterSpacing': 0,
        'fontColor': '#333333', 'backgroundColor': '#f0f0f0',
        'borderColor': '#000000',
        'borderWidth': {'top': 0.3, 'right': 0.3, 'bottom': 0.3, 'left': 0.3},
        'padding': {'top': 2, 'right': 0.5, 'bottom': 2, 'left': 0.5},
    }
    tabelle_body_styles = {
        'alignment': 'center', 'verticalAlignment': 'middle',
        'fontSize': 7.5, 'lineHeight': 1, 'characterSpacing': 0,
        'fontColor': '#000000', 'backgroundColor': '',
        'borderColor': '#999999',
        'borderWidth': {'top': 0.2, 'right': 0.2, 'bottom': 0.2, 'left': 0.2},
        # Großzügiges Padding (statt der Tabellenhöhe) sorgt für ausreichend Platz, um
        # Pfeilwerte von Hand einzutragen — analog zur alten CSS-Vorlage (`height:10mm`/Zeile).
        'padding': {'top': 3, 'right': 0.5, 'bottom': 3, 'left': 0.5},
        'alternateBackgroundColor': '',
    }

    return [
        # ── Äußere Kopfzeile (außerhalb der Box) ────────────────────────────────
        {
            'name': f'{p}team_name', 'type': 'text', 'content': f'{{{p}team_name}}', 'readOnly': True,
            'position': {'x': x, 'y': y}, 'width': 55, 'height': 5, 'fontSize': 8,
        },
        {
            'name': f'{p}veranstaltung_name', 'type': 'text', 'content': '{veranstaltung_name}',
            'readOnly': True,
            'position': {'x': x + 55, 'y': y}, 'width': 65, 'height': 5, 'fontSize': 7,
            'alignment': 'center',
        },
        {
            'name': f'{p}wk_label', 'type': 'text', 'content': '{wettkampftag_tag}. Wettkampf', 'readOnly': True,
            'position': {'x': x + 120, 'y': y}, 'width': 40, 'height': 5, 'fontSize': 8, 'alignment': 'center',
        },
        {
            'name': f'{p}scheibe_label', 'type': 'text', 'content': f'Scheibe {{{p}scheibennummer}}',
            'readOnly': True,
            'position': {'x': x + 160, 'y': y}, 'width': 30, 'height': 5, 'fontSize': 8, 'alignment': 'right',
        },
        # ── Box-Rahmen ───────────────────────────────────────────────────────────
        {
            'name': f'{p}box_rahmen', 'type': 'rectangle', 'readOnly': True,
            'position': {'x': x, 'y': box_top}, 'width': w, 'height': _SCHUSSZETTEL_BOX_H,
            'color': '', 'borderWidth': 0.6, 'borderColor': '#000000',
        },
        # ── Stechen-Hinweis (leer, wenn nicht zutreffend) ───────────────────────
        {
            'name': f'{p}stechen_hinweis', 'type': 'text', 'content': f'{{{p}stechen_hinweis}}', 'readOnly': True,
            'position': {'x': x + 2, 'y': box_top + 1.5}, 'width': w - 4, 'height': 4,
            'fontSize': 7, 'fontColor': '#8a6500',
        },
        # ── Match-Header ─────────────────────────────────────────────────────────
        {
            'name': f'{p}nr_label', 'type': 'text', 'content': f'{{{p}nr}}. Match', 'readOnly': True,
            'position': {'x': x + 2, 'y': box_top + 6}, 'width': 30, 'height': 10, 'fontSize': 16,
        },
        {
            'name': f'{p}mh_heim', 'type': 'text', 'content': f'{{{p}heim_name}}', 'readOnly': True,
            'position': {'x': x + 33, 'y': box_top + 6}, 'width': _SCORE_NAME_W, 'height': 5, 'fontSize': 9.5,
        },
        {
            'name': f'{p}mh_gegen', 'type': 'text', 'content': 'gegen', 'readOnly': True,
            'position': {'x': x + 33, 'y': box_top + 12.5}, 'width': 60, 'height': 4,
            'fontSize': 8, 'fontColor': '#333333',
        },
        {
            'name': f'{p}mh_gast', 'type': 'text', 'content': f'{{{p}gast_name}}', 'readOnly': True,
            'position': {'x': x + 33, 'y': box_top + 17.5}, 'width': _SCORE_NAME_W, 'height': 5, 'fontSize': 9.5,
        },
        {
            # Pro Mannschaft/Satz wird von Hand eine 0 (verloren), 1 (unentschieden) oder 2
            # (gewonnen) eingetragen — also ein echtes Ausfüllfeld, kein reiner Werte-Anzeiger.
            # Gleiches großzügiges Padding wie bei der Schützen-/Ringabzug-Tabelle; die 5
            # Satz-Spalten sind bewusst breiter als eine einzelne Ziffer bräuchte, damit sie
            # sich nicht winzig neben den Pfeilwerte-Spalten ausnehmen.
            'name': f'{p}score_summary_tabelle', 'type': 'table',
            'position': {'x': x + _SCORE_TABLE_DX, 'y': box_top + 6}, 'width': _SCORE_TABLE_W,
            'height': 26,
            'content': json.dumps([['SV Adler Testheim 1', '', '', '', '', '', '6', '2']]),
            'showHead': True,
            'head': ['', '1. Satz', '2. Satz', '3. Satz', '4. Satz', '5. Satz', 'Summe', 'Match'],
            # Name-Spalte bewusst breit + kleine Schrift, damit lange Vereinsnamen nicht
            # umbrechen (ein Umbruch würde die Tabelle über ihre deklarierte Höhe hinaus
            # wachsen lassen und mit der Schützen-/Ringabzug-Tabelle darunter kollidieren —
            # kein Nachrück-Effekt zwischen nebeneinander liegenden Tabellen, nur zwischen
            # direkt gestapelten wie in `_bogenkontrollliste_team_slot`).
            # Tabelle nach links verbreitert (x+88, 100 mm statt x+95, 93 mm), Name-Spalte 36 %
            # (vorher 28 % von 93 mm): „Bogensportclub Weißtal 8“ brach um, die Tabelle wuchs und
            # schob die Zettel-Unterkante (Unterschriften/QR) der zweiten Hälfte auf eine
            # Extra-Seite (31 statt 28 Seiten bei 8er-Liga). Siehe `_migriere_schusszettel_…`.
            'headWidthPercentages': _SCORE_TABLE_HEAD_PCT,
            'columnStyles': {'alignment': {0: 'left'}},
            'tableStyles': {'borderColor': '#000000', 'borderWidth': 0.3},
            'headStyles': {**tabelle_head_styles, 'fontSize': 5},
            'bodyStyles': {**tabelle_body_styles, 'fontSize': 6, 'alignment': 'center'},
        },
        # ── Satz-Gruppen-Trennlinien (dick, schwarz) über der Schützen-Tabelle — PDFme kann
        # Zellrahmen nicht pro Spalte unterschiedlich stylen, daher werden die Trennungen
        # zwischen den 5 Satz-Gruppen (anders als zwischen Pfeil 1/Pfeil 2 derselben Gruppe)
        # als zusätzliche Linien-Elemente über die Tabelle gezeichnet. Bewusst länger als die
        # Tabelle selbst (reicht bis unter die Summe-Zeile) — auf Wunsch unverändert gelassen,
        # auch als die Summe-Zeile aus der Tabelle heraus- und darunter platziert wurde.
        *[
            {
                'name': f'{p}satz_trenner_{i}', 'type': 'line', 'readOnly': True, 'color': '#000000',
                'position': {'x': x + 155 * pct / 100, 'y': box_top + 36}, 'width': 0.6, 'height': 45,
            }
            for i, pct in enumerate([20, 36, 52, 68, 84])
        ],
        # ── Schützen-Tabelle + Ringabzug ─────────────────────────────────────────
        # Nur noch die 3 Schützen-Zeilen (keine Summe-Zeile mehr darin, siehe unten) — beide
        # Tabellen beginnen an derselben Position (y) und haben dieselbe Höhe, damit sie als
        # gleich große, nebeneinander stehende Boxen wirken.
        {
            'name': f'{p}schuetzen_tabelle', 'type': 'table',
            'position': {'x': x, 'y': box_top + 36}, 'width': 155, 'height': 32,
            'content': json.dumps([
                ['#1 Peter Hartmann', '9', '9', '10', '9', '9', '9', '', '', '', ''],
            ]),
            'showHead': True,
            'head': ['Schütze', '1.S P1', '1.S P2', '2.S P1', '2.S P2', '3.S P1', '3.S P2', '4.S P1', '4.S P2',
                     '5.S P1', '5.S P2'],
            'headWidthPercentages': [20, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8],
            'columnStyles': {'alignment': {0: 'left'}},
            'tableStyles': {'borderColor': '#000000', 'borderWidth': 0.3},
            'headStyles': tabelle_head_styles,
            'bodyStyles': {**tabelle_body_styles, 'alignment': 'center'},
        },
        {
            'name': f'{p}summe_label', 'type': 'text', 'content': 'Summe', 'readOnly': True,
            'position': {'x': x + 1, 'y': box_top + 70}, 'width': 29, 'height': 5,
            'fontSize': 7.5,
        },
        # Ein Summe-Wert je Satz-Gruppe, ausgerichtet an deren Spaltenbreite (siehe
        # Satz-Trennlinien oben) statt einer Tabellenzeile.
        *[
            {
                'name': f'{p}summe_satz{i}', 'type': 'text', 'content': f'{{{p}summe_satz{i}}}', 'readOnly': True,
                'position': {'x': x + 155 * pct / 100, 'y': box_top + 70},
                'width': 155 * 16 / 100, 'height': 5, 'fontSize': 7.5, 'alignment': 'center',
            }
            for i, pct in enumerate([20, 36, 52, 68, 84], start=1)
        ],
        {
            # Gleiche Start-Position wie die Schützen-Tabelle (siehe oben) und identisches
            # Zeilen-Padding (gleiche Feldgröße je Zeile) — dadurch aber insgesamt höher, da sie
            # immer 5 Zeilen hat (eine je Satz) statt der 3 Schützen-Zeilen. Bewusst kein
            # Versuch, die Gesamthöhe anzugleichen: die Feldgröße pro Zeile muss übereinstimmen,
            # nicht die Gesamthöhe der Tabelle.
            'name': f'{p}ringabzug_tabelle', 'type': 'table',
            'position': {'x': x + 155, 'y': box_top + 36}, 'width': 35, 'height': 50,
            'content': json.dumps([['1. Satz', '']]),
            'showHead': True,
            'head': ['Satz', 'Abzug'],
            'headWidthPercentages': [55, 45],
            'columnStyles': {},
            'tableStyles': {'borderColor': '#000000', 'borderWidth': 0.3},
            'headStyles': tabelle_head_styles,
            'bodyStyles': tabelle_body_styles,
        },
        # ── Footer: Unterschriften + QR ──────────────────────────────────────────
        {
            'name': f'{p}sig_heim_name', 'type': 'text', 'content': f'{{{p}heim_name}}', 'readOnly': True,
            'position': {'x': x + 2, 'y': box_top + 102}, 'width': 78, 'height': 5, 'fontSize': 8.5,
        },
        {
            'name': f'{p}sig_heim_linie', 'type': 'line', 'readOnly': True, 'color': '#555555',
            'position': {'x': x + 2, 'y': box_top + 109}, 'width': 60, 'height': 0.4,
        },
        {
            'name': f'{p}sig_heim_label', 'type': 'text', 'content': 'Unterschrift', 'readOnly': True,
            'position': {'x': x + 2, 'y': box_top + 109.5}, 'width': 60, 'height': 4,
            'fontSize': 7, 'fontColor': '#444444',
        },
        {
            'name': f'{p}sig_gast_name', 'type': 'text', 'content': f'{{{p}gast_name}}', 'readOnly': True,
            'position': {'x': x + 82, 'y': box_top + 102}, 'width': 78, 'height': 5, 'fontSize': 8.5,
        },
        {
            'name': f'{p}sig_gast_linie', 'type': 'line', 'readOnly': True, 'color': '#555555',
            'position': {'x': x + 82, 'y': box_top + 109}, 'width': 60, 'height': 0.4,
        },
        {
            'name': f'{p}sig_gast_label', 'type': 'text', 'content': 'Unterschrift', 'readOnly': True,
            'position': {'x': x + 82, 'y': box_top + 109.5}, 'width': 60, 'height': 4,
            'fontSize': 7, 'fontColor': '#444444',
        },
        {
            # 50% größer als ursprünglich (18mm→27mm), dehnt sich dafür nach oben-links aus
            # (statt zusätzlich nach rechts/unten über den Box-Rand hinauszuwachsen) — bleibt
            # dadurch am selben Platz neben den Unterschriften, nur mit 2mm Sicherheitsabstand
            # zur Gast-Unterschriftzeile (endet bei x+160) statt sie zu überlappen.
            'name': f'{p}qr_base64', 'type': 'image',
            'position': {'x': x + 161, 'y': box_top + 91}, 'width': 27, 'height': 27,
        },
        {
            'name': f'{p}qr_label', 'type': 'text', 'content': 'Digital', 'readOnly': True,
            'position': {'x': x + 161, 'y': box_top + 119}, 'width': 27, 'height': 3,
            'fontSize': 5, 'alignment': 'center', 'fontColor': '#aaaaaa',
        },
    ]


def _schusszettel_template() -> dict:
    """Vorlage für den Schusszettel (Issue #81, WP8): zwei Zettel-Hälften pro A4-Seite (Heim +
    Gast derselben Begegnung), mit dem #69-Abstands-Fix — Zettel 1 am Seitenanfang, Zettel 2 am
    Seitenende, der gesamte Freiraum symmetrisch um die Lücke zwischen beiden verteilt (siehe
    `_SCHUSSZETTEL_GAP`-Kommentar). Kein Schnittkante-Hinweis/-Linie (auf Wunsch entfernt, Issue
    #81) — nur der Freiraum selbst markiert die Trennung. Inhalt pro Hälfte siehe
    `_schusszettel_haelfte`.
    """
    halbe1_y = _SCHUSSZETTEL_PAGE_MARGIN
    halbe2_y = halbe1_y + _SCHUSSZETTEL_HALF_HEIGHT + _SCHUSSZETTEL_GAP

    schema = (
            _schusszettel_haelfte('erste_', halbe1_y)
            + _schusszettel_haelfte('zweite_', halbe2_y)
    )

    return {
        'basePdf': {'width': 210, 'height': 297, 'padding': [0, 0, 0, 0]},
        'schemas': [schema],
    }


def _urkunde_template() -> dict:
    """Minimale Start-Vorlage für den Urkundendruck (Issue #82, WP9).

    Anders als alle anderen Dokumente hat die Urkunde **keinen** WeasyPrint-Vorgänger — jeder
    Verein druckt auf sein eigenes, unterschiedliches Briefpapier, daher gibt es bewusst keine
    fertige Gestaltung, keinen Rahmen/Logo und **keine Unterschriften** (Vorgabe aus Issue #82:
    "Die Unterschriften dürfen im Standard Template natürlich nicht auftauchen", da echte
    Unterschriften vereinsspezifisch sind und auf vorgedrucktem Briefpapier bereits vorhanden
    sind). Die obere Seitenhälfte bleibt frei, damit Vereine ihr eigenes Briefpapier als
    `basePdf` hinterlegen oder Logo/Rahmen im Designer ergänzen können. Der Text-Aufbau (Zeile
    für Zeile abwechselnd Fließtext/große Werte) orientiert sich an einer vom User bereitgestellten
    Beispiel-Urkunde (Issue #82, Kommentar), nur ohne Unterschriften/Logo.
    """
    label_style = {'fontSize': 12, 'alignment': 'center', 'lineHeight': 1}
    value_style = {'fontSize': 22, 'alignment': 'center', 'lineHeight': 1}

    def _line(name: str, content: str, y: float, style: dict) -> dict:
        return {
            'name': name, 'type': 'text', 'content': content, 'readOnly': True,
            'position': {'x': 20, 'y': y}, 'width': 170, 'height': 10, **style,
        }

    schema = [
        _line('urkunde_label_mannschaft', 'die Mannschaft', 110, label_style),
        _line('mannschaft_name', '{mannschaft_name}', 120, value_style),
        _line('urkunde_label_saison', 'erreichte in der Saison', 142, label_style),
        _line('saison', '{saison}', 152, value_style),
        _line('urkunde_label_liga', 'in der', 174, label_style),
        _line('liga_name', '{liga_name}', 184, value_style),
        _line('urkunde_label_platz', 'den', 206, label_style),
        _line('platzierung_label', '{platzierung}. Platz', 216, value_style),
    ]

    return {
        'basePdf': {'width': 210, 'height': 297, 'padding': [0, 0, 0, 0]},
        'schemas': [schema],
    }


def _mannschaftsschild_template() -> dict:
    """Vorlage für das Mannschaftsschild (Issue #15): A4 **Querformat**, Mannschaftsbezeichnung
    groß zentriert (dominiert die Seite — muss am Wettkampftag über eine gewisse Distanz lesbar
    sein), darunter der Veranstaltungsname kleiner zentriert. Kein WeasyPrint-Vorgänger, daher
    bewusst minimal wie die Urkunde (`_urkunde_template`) — Layout kann von Ligaleitern über den
    Designer weiter verfeinert werden.

    `basePdf` im Objektformat (analog `_setzliste_template`) statt eingebettetem PDF-Byte-String
    — für ein reines Zweifeld-Layout ohne dynamische Tabellen ist das nicht zwingend nötig, hält
    sich aber an das für Querformat-Vorlagen etablierte Muster in dieser Datei.
    """
    return {
        'basePdf': {'width': 297, 'height': 210, 'padding': [0, 0, 0, 0]},
        'schemas': [[
            {
                'name': 'mannschaft_bezeichnung', 'type': 'text', 'content': '{mannschaft_bezeichnung}',
                'readOnly': True,
                'position': {'x': 10, 'y': 60}, 'width': 277, 'height': 60,
                'fontSize': 60, 'alignment': 'center', 'verticalAlignment': 'middle',
            },
            {
                'name': 'veranstaltung_name', 'type': 'text', 'content': '{veranstaltung_name}',
                'readOnly': True,
                'position': {'x': 10, 'y': 130}, 'width': 277, 'height': 15,
                'fontSize': 20, 'alignment': 'center', 'fontColor': '#555555',
            },
        ]],
    }


def _abrechnung_template() -> dict:
    """Vorlage für die Startgeld-Abrechnung (Issue #14): A4 Hochformat, angelehnt an die bisherige,
    vom Ligaleiter manuell gepflegte Referenz-Abrechnung (kompakte Vereinsnummer/Verein/Mannschaft-
    Tabelle, Datum, Grußformel) — kein Pixel-perfektes Abbild, kann von Ligaleitern über den
    Designer weiter verfeinert werden (z.B. eigener Briefkopf mit Absender-/Empfängeradresse, die
    dieses System nicht verwaltet).

    Tabellen-Styling bewusst kompakt (kleine Schrift, wenig Padding, keine Zellrahmen) statt der
    sonst in diesem Modul üblichen dunklen Kopfzeile mit dicken Rahmen. `bodyStyles`/`headStyles`
    müssen dabei **alle** von pdfme erwarteten Style-Keys explizit setzen (auch leere Strings wie
    `backgroundColor: ''`/`alternateBackgroundColor: ''`/`characterSpacing: 0`) — fehlen sie, fällt
    pdfme intern auf eine falsche Zeilenhöhen-Schätzung zurück (beobachtet: ~5mm-Zeilen wurden zu
    ~25mm, eine 32-Zeilen-Tabelle sprengte 7 Seiten statt 1). Siehe `_setzliste_template` für das
    vollständige Set an Pflicht-Keys.

    Tabellenhöhe (55mm) und die Fußzeile (Gesamtsumme/Grußformel) direkt danach sind auf die
    tatsächliche Obergrenze ausgelegt: `Veranstaltung.groesse` ist auf 4/6/8 Mannschaften gedeckelt
    (siehe Model), die Abrechnung hat also **nie** mehr als 8 Zeilen. Anders als bei Lizenzen/
    Setzliste (Fußzeile bewusst weit unten, da dort ohnehin Platz übrig bleibt) würde eine an den
    Seitenrand gepinnte Fußzeile hier bei kleinen Ligen fast eine ganze leere Seite erzeugen.

    `basePdf` im Objektformat (nicht `_BASE_A4_PDF`) ist trotz der niedrigen Zeilenzahl weiterhin
    Konvention für Tabellen-Schemas (pdfme dynamic reflow, siehe ausführlicher Kommentar in
    `_lizenzen_template`) — falls doch mehr Mannschaften auftauchen als das System heute erlaubt,
    bricht die Tabelle sauber um statt abgeschnitten zu werden.
    """
    return {
        'basePdf': {'width': 210, 'height': 297, 'padding': [0, 0, 0, 0]},
        'schemas': [[
            {
                'name': 'titel', 'type': 'text', 'content': 'Startgelder für die Ligamannschaften',
                'readOnly': True,
                'position': {'x': 15, 'y': 12}, 'width': 140, 'height': 8,
                'fontSize': 15,
            },
            {
                'name': 'meta_datum', 'type': 'text', 'content': '{print_date}', 'readOnly': True,
                'position': {'x': 155, 'y': 13}, 'width': 40, 'height': 6,
                'fontSize': 9, 'alignment': 'right', 'fontColor': '#555555',
            },
            {
                'name': 'untertitel', 'type': 'text',
                'content': '{veranstaltung_name} · {liga_name} · Sportjahr {sportjahr}',
                'readOnly': True,
                'position': {'x': 15, 'y': 20}, 'width': 180, 'height': 5,
                'fontSize': 10, 'fontColor': '#555555',
            },
            {
                'name': 'intro', 'type': 'text',
                'content': 'Bitte die Startgelder gemäß Aufstellung bei den Vereinen einziehen.',
                'readOnly': True,
                'position': {'x': 15, 'y': 25.5}, 'width': 180, 'height': 5,
                'fontSize': 9, 'fontColor': '#777777',
            },
            {
                'name': 'kopf_trennlinie', 'type': 'line', 'readOnly': True, 'color': '#333333',
                'position': {'x': 15, 'y': 31.5}, 'width': 180, 'height': 0.4,
            },
            {
                'name': 'tabelle', 'type': 'table',
                'position': {'x': 15, 'y': 35}, 'width': 180, 'height': 55,
                'content': json.dumps([
                    ['7115', 'BSC Laupheim', 'BSC Laupheim', '4', '50,00 €', '200,00 €'],
                    ['5506', 'BSC Stuttgart', 'BSC Stuttgart', '4', '50,00 €', '200,00 €'],
                ]),
                'showHead': True,
                'head': ['Vereinsnr.', 'Verein', 'Mannschaft', 'Wettk.', 'Startgeld/Wettk.', 'Gesamt'],
                'headWidthPercentages': [12, 25, 25, 10, 14, 14],
                'columnStyles': {},
                'tableStyles': {'borderColor': '#cccccc', 'borderWidth': 0},
                'headStyles': {
                    'alignment': 'left', 'verticalAlignment': 'middle',
                    'fontSize': 8.5, 'lineHeight': 1, 'characterSpacing': 0.2,
                    'fontColor': '#111111', 'backgroundColor': '#eeeeee',
                    'alternateBackgroundColor': '',
                    'borderColor': '#333333',
                    'borderWidth': {'top': 0, 'right': 0, 'bottom': 0.4, 'left': 0},
                    'padding': {'top': 1.5, 'right': 2, 'bottom': 1.5, 'left': 2},
                },
                'bodyStyles': {
                    'alignment': 'left', 'verticalAlignment': 'middle',
                    'fontSize': 8.5, 'lineHeight': 1, 'characterSpacing': 0,
                    'fontColor': '#111111', 'backgroundColor': '', 'alternateBackgroundColor': '',
                    'borderColor': '#dddddd',
                    'borderWidth': {'top': 0, 'right': 0, 'bottom': 0.2, 'left': 0},
                    'padding': {'top': 1.3, 'right': 2, 'bottom': 1.3, 'left': 2},
                },
            },
            {
                'name': 'gesamtsumme', 'type': 'text',
                'content': 'Gesamtsumme Veranstaltung: {gesamtsumme}', 'readOnly': True,
                'position': {'x': 15, 'y': 98}, 'width': 180, 'height': 7,
                'fontSize': 11, 'alignment': 'right',
            },
            {
                'name': 'gruss', 'type': 'text', 'content': 'Mit sportlichen Grüßen', 'readOnly': True,
                'position': {'x': 15, 'y': 112}, 'width': 180, 'height': 6,
                'fontSize': 10,
            },
            {
                'name': 'ligaleiter_name', 'type': 'text', 'content': '{ligaleiter_name}',
                'readOnly': True,
                'position': {'x': 15, 'y': 118}, 'width': 180, 'height': 6,
                'fontSize': 10,
            },
        ]],
    }


def _finalbaum_box(prefix: str, x: float, y: float, w: float, h: float) -> list[dict]:
    """Eine Begegnungs-Box für den Finalbaum: Rahmen + zwei Zeilen (Heim/Gast), je eine
    großzügige Namens-Fläche (unbekannte Slots werden von Hand eingetragen, siehe
    `_finalbaum_druckdaten`) und ein schmales Satzpunkte-Feld rechts."""
    row_h = h / 2
    sp_w = 14
    name_w = w - sp_w - 4
    return [
        {
            'name': f'{prefix}_box', 'type': 'rectangle', 'readOnly': True,
            'position': {'x': x, 'y': y}, 'width': w, 'height': h,
            'color': '', 'borderWidth': 0.5, 'borderColor': '#000000',
        },
        {
            'name': f'{prefix}_mitte_linie', 'type': 'line', 'readOnly': True, 'color': '#999999',
            'position': {'x': x, 'y': y + row_h}, 'width': w, 'height': 0.3,
        },
        {
            'name': f'{prefix}_heim_name', 'type': 'text', 'content': f'{{{prefix}_heim_name}}',
            'readOnly': True,
            'position': {'x': x + 2, 'y': y + 1}, 'width': name_w, 'height': row_h - 2,
            'fontSize': 10, 'verticalAlignment': 'middle',
        },
        {
            'name': f'{prefix}_heim_satzpunkte', 'type': 'text',
            'content': f'{{{prefix}_heim_satzpunkte}}', 'readOnly': True,
            'position': {'x': x + w - sp_w - 1, 'y': y + 1}, 'width': sp_w, 'height': row_h - 2,
            'fontSize': 10, 'alignment': 'center', 'verticalAlignment': 'middle',
        },
        {
            'name': f'{prefix}_gast_name', 'type': 'text', 'content': f'{{{prefix}_gast_name}}',
            'readOnly': True,
            'position': {'x': x + 2, 'y': y + row_h + 1}, 'width': name_w, 'height': row_h - 2,
            'fontSize': 10, 'verticalAlignment': 'middle',
        },
        {
            'name': f'{prefix}_gast_satzpunkte', 'type': 'text',
            'content': f'{{{prefix}_gast_satzpunkte}}', 'readOnly': True,
            'position': {'x': x + w - sp_w - 1, 'y': y + row_h + 1}, 'width': sp_w, 'height': row_h - 2,
            'fontSize': 10, 'alignment': 'center', 'verticalAlignment': 'middle',
        },
    ]


def _finalbaum_label(text: str, x: float, y: float, w: float) -> dict:
    return {
        'name': f'label_{text.lower().replace(" ", "_")}', 'type': 'text', 'content': text,
        'readOnly': True,
        'position': {'x': x, 'y': y}, 'width': w, 'height': 5,
        'fontSize': 9, 'alignment': 'center', 'fontColor': '#555555',
    }


def _finalbaum_template() -> dict:
    """Standard-Vorlage für den KO-Finalbaum (Issue #59): A4 **Querformat**, Baum-Anordnung
    Viertelfinale → Halbfinale → Finale (links nach rechts), „Spiel um Platz 3" als eigener,
    vom Hauptbaum abgesetzter Zweig darunter — analog zur Positionierung im öffentlichen
    Bracket (`_bracket.assemble_bracket`, Bronze immer separat vom Gold-Pfad).

    Ausgelegt auf die volle 8er-KO-Größe (einzige KO-Größe mit Viertelfinale, siehe
    `_KO_SPIELPLAENE`). Bei einer 4er-KO-Veranstaltung liefert `_finalbaum_druckdaten` keine
    `vf*`-Felder — die vier Viertelfinal-Boxen bleiben dann leer, was für eine Standard-Vorlage
    ohne veranstaltungsspezifische Größe hinnehmbar ist (kann pro Liga im Designer angepasst
    werden, wie bei allen anderen Standard-Vorlagen auch).
    """
    vf_x, hf_x, finale_x = 8, 98, 190
    vf_w, hf_w, finale_w = 72, 72, 80
    box_h, vf_gap = 36, 16

    vf_ys = [8 + i * (box_h + vf_gap) for i in range(4)]

    def _center_of(y_a: float, y_b: float, h: float) -> float:
        return (y_a + (y_b + box_h)) / 2 - h / 2

    hf_ys = [
        _center_of(vf_ys[0], vf_ys[1], box_h),
        _center_of(vf_ys[2], vf_ys[3], box_h),
    ]
    finale_h = 40
    finale_y = _center_of(hf_ys[0], hf_ys[1], finale_h)
    platz3_y = finale_y + finale_h + 30

    schema = [
        _finalbaum_label('Viertelfinale', vf_x, 2, vf_w),
        _finalbaum_label('Halbfinale', hf_x, 2, hf_w),
        _finalbaum_label('Finale', finale_x, 2, finale_w),
        _finalbaum_label('Spiel um Platz 3', finale_x, platz3_y - 6, finale_w),
    ]
    for i, y in enumerate(vf_ys, start=1):
        schema += _finalbaum_box(f'vf{i}', vf_x, y, vf_w, box_h)
    for i, y in enumerate(hf_ys, start=1):
        schema += _finalbaum_box(f'hf{i}', hf_x, y, hf_w, box_h)
    schema += _finalbaum_box('finale', finale_x, finale_y, finale_w, finale_h)
    schema += _finalbaum_box('platz3', finale_x, platz3_y, finale_w, box_h)

    return {
        'basePdf': {'width': 297, 'height': 210, 'padding': [0, 0, 0, 0]},
        'schemas': [schema],
    }


def _aushang_template() -> dict:
    """Standard-Vorlage für den Aushang (Issue #125): A4 **Hochformat**, eine Seite. Oben Logo +
    Liga + Wettkampftag, darunter die Tages-Infos, mittig ein großer QR-Code auf die öffentliche
    Ligatabelle und darunter ein kurzer Erklärtext für Zuschauer.

    Text-Felder sind `readOnly` mit `{platzhalter}`-Ausdruck (bzw. rein statischem Text); die
    beiden Bild-Felder bleiben nicht-readOnly, ihr Feldname entspricht exakt dem Merge-Daten-Key
    (`liga_logo_base64`, `qr_base64`) — siehe Erläuterung bei `_rueckennummern_template`.
    """
    info_style = {'fontSize': 14, 'alignment': 'left', 'lineHeight': 1.1}

    def _info(name: str, content: str, y: float) -> dict:
        return {
            'name': name, 'type': 'text', 'content': content, 'readOnly': True,
            'position': {'x': 30, 'y': y}, 'width': 150, 'height': 8, **info_style,
        }

    return {
        'basePdf': {'width': 210, 'height': 297, 'padding': [0, 0, 0, 0]},
        'schemas': [[
            {
                'name': 'liga_logo_base64', 'type': 'image',
                'position': {'x': 20, 'y': 15}, 'width': 35, 'height': 35,
            },
            {
                'name': 'liga_name', 'type': 'text', 'content': '{liga_name}', 'readOnly': True,
                'position': {'x': 62, 'y': 18}, 'width': 128, 'height': 14,
                'fontSize': 26, 'alignment': 'left', 'lineHeight': 1,
            },
            {
                'name': 'wettkampftag_titel', 'type': 'text',
                'content': 'Wettkampftag {wettkampftag_nr} · Saison {saison}', 'readOnly': True,
                'position': {'x': 62, 'y': 36}, 'width': 128, 'height': 9,
                'fontSize': 16, 'alignment': 'left', 'fontColor': '#555555',
            },
            _info('info_datum', 'Datum: {datum}', 68),
            _info('info_beginn', 'Beginn: {beginn} Uhr', 80),
            _info('info_ort', 'Ort: {ort}', 92),
            _info('info_ausrichter', 'Ausrichter: {ausrichter}', 104),
            {
                'name': 'qr_base64', 'type': 'image',
                'position': {'x': 45, 'y': 125}, 'width': 120, 'height': 120,
            },
            {
                'name': 'aushang_erklaerung', 'type': 'text', 'readOnly': True,
                'content': 'Scanne den QR-Code und verfolge die aktuelle Tabelle der Liga live auf deinem Smartphone.',
                'position': {'x': 25, 'y': 255}, 'width': 160, 'height': 20,
                'fontSize': 16, 'alignment': 'center', 'lineHeight': 1.2,
            },
        ]],
    }


DOKUMENTE: dict[str, Callable[[], dict]] = {
    'rueckennummern': _rueckennummern_template,
    'lizenzen': _lizenzen_template,
    'setzliste': _setzliste_template,
    'bogenkontrollliste': _bogenkontrollliste_template,
    'meldezettel': _meldezettel_template,
    'ergebnisliste': _ergebnisliste_template,
    'schusszettel': _schusszettel_template,
    'urkunde': _urkunde_template,
    'mannschaftsschild': _mannschaftsschild_template,
    'abrechnung': _abrechnung_template,
    'finalbaum': _finalbaum_template,
    'aushang': _aushang_template,
}


class Command(BaseCommand):
    help = 'Seed System-Standard-Druckvorlagen (idempotent).'

    def handle(self, *args, **kwargs):
        created = 0
        for dokument_typ, build_template in DOKUMENTE.items():
            vorlage, was_created = DruckVorlage.objects.get_or_create(
                dokument_typ=dokument_typ,
                ist_standard=True,
                defaults={
                    'name': f'Standard-{dokument_typ}',
                    'sichtbarkeit': DruckVorlage.Sichtbarkeit.OEFFENTLICH,
                    'template_json': build_template(),
                },
            )
            if was_created:
                created += 1
            elif dokument_typ == 'rueckennummern':
                self._migriere_rueckennummern_mannschaftsname(vorlage)
            elif dokument_typ == 'schusszettel':
                self._migriere_schusszettel_ergebnistabelle(vorlage)
        self.stdout.write(
            self.style.SUCCESS(
                f'{created} Standard-Druckvorlagen angelegt, {len(DOKUMENTE) - created} bereits vorhanden.')
        )

    @staticmethod
    def _migriere_rueckennummern_mannschaftsname(vorlage) -> None:
        """Hotfix #149: bereits angelegte Standard-Rückennummernvorlagen druckten den Vereinsnamen.
        Chirurgisch (idempotent): nur das Feld mit `{verein_name}` wird auf `{mannschaft_name}`
        umgestellt, sonstige Anpassungen an der Vorlage bleiben unangetastet."""
        geaendert = False
        for seite in (vorlage.template_json or {}).get('schemas', []):
            for feld in seite:
                if feld.get('content') == '{verein_name}':
                    feld['name'] = 'mannschaft_name'
                    feld['content'] = '{mannschaft_name}'
                    geaendert = True
        if geaendert:
            vorlage.save(update_fields=['template_json'])

    @staticmethod
    def _migriere_schusszettel_ergebnistabelle(vorlage) -> None:
        """Umbruch-Fix Schusszettel: In der Mini-Ergebnistabelle brachen lange Mannschaftsnamen um,
        die Tabelle wuchs und schob Unterschriften/QR der zweiten Hälfte auf eine Extra-Seite.
        Chirurgisch (idempotent): nur Vorlagen, deren Ergebnistabelle noch die alten Spaltenbreiten
        hat (= vom Standard nicht abgewichen), werden auf Lage/Breite/Schrift des neuen Standards
        gebracht; vom Ligaleiter angepasste Vorlagen bleiben unangetastet."""
        geaendert = False
        for seite in (vorlage.template_json or {}).get('schemas', []):
            felder = {f.get('name'): f for f in seite}
            for praefix in ('erste_', 'zweite_'):
                tabelle = felder.get(f'{praefix}score_summary_tabelle')
                if not tabelle or tabelle.get('headWidthPercentages') != _SCORE_TABLE_OLD_HEAD_PCT:
                    continue
                tabelle['position']['x'] = _SCHUSSZETTEL_BOX_X + _SCORE_TABLE_DX
                tabelle['width'] = _SCORE_TABLE_W
                tabelle['headWidthPercentages'] = list(_SCORE_TABLE_HEAD_PCT)
                tabelle['headStyles']['fontSize'] = 5
                tabelle['bodyStyles']['fontSize'] = 6
                for name in ('mh_heim', 'mh_gast'):
                    if feld := felder.get(f'{praefix}{name}'):
                        feld['width'] = _SCORE_NAME_W
                geaendert = True
        if geaendert:
            vorlage.save(update_fields=['template_json'])
