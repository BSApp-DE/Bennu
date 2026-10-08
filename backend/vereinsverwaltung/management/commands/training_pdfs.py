"""
Management-Command: python manage.py training_pdfs [--out ../training]

Erzeugt die druckbaren Schulungsmaterialien — Dev-Werkzeug, läuft nicht auf der
Trainingsinstanz selbst. Für Teilnehmer (`<out>/teilnehmer/`, ohne Technik und Befehle):
  - arbeitsheft.pdf           ein Blatt je Übung (Rolle, Material, Aufgaben, Kontrolle)
  - uebung-<n>.md             dasselbe als Markdown, je Übung
  - schusszettel-uebung6.pdf  NICHT von hier: der Original-Druck der App, erzeugt mit
                              `training/werkzeuge/schusszettel-exportieren.cjs`
  - meldezettel-uebung7.pdf   Meldezettel für die Nachmeldung
Für den Trainer (`<out>/uebungen/`):
  - loesung-uebung6.md        erwartetes Ergebnis
Für das Playwright-Werkzeug (`<out>/werkzeuge/`):
  - schusszettel-daten.json   Pfeilwerte von Match 1

Die Pfeilwerte stammen aus `_training_daten` — identisch mit den Ergebnissen, die
`seed_training_uebung 7/8` für dieselben Begegnungen schreibt; die Blätter stammen aus
`_training_handouts`. Die PDFs werden mit Pillow gezeichnet (keine zusätzliche Abhängigkeit);
dafür wird eine Systemschrift mit Umlauten gebraucht (Arial bzw. DejaVu Sans).
"""

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from PIL import Image, ImageDraw, ImageFont

from wettkampf.api._constants import _SPIELPLAENE
from ._training_daten import begegnung_saetze, satz_und_matchpunkte
from ._training_handouts import HANDOUTS, LOGINS
from .seed_training import VEREIN_NAMEN

DPI = 150
SEITE = (1240, 1754)  # A4 hochkant @150 dpi
RAND = 70
FONT_KANDIDATEN = (
    'C:/Windows/Fonts/arial.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    '/usr/share/fonts/dejavu/DejaVuSans.ttf',
    '/Library/Fonts/Arial.ttf',
)
FONT_KANDIDATEN_BOLD = (
    'C:/Windows/Fonts/arialbd.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    '/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf',
    '/Library/Fonts/Arial Bold.ttf',
)
SCHWARZ, GRAU, HELLGRAU = (0, 0, 0), (110, 110, 110), (230, 230, 230)
GOLD = (195, 153, 83)
LOGO_PFAD = Path(__file__).resolve().parents[4] / 'frontend' / 'src' / 'lib' / 'assets' / 'liga-logo.png'


def _font(kandidaten, groesse):
    for pfad in kandidaten:
        if Path(pfad).exists():
            return ImageFont.truetype(pfad, groesse)
    raise CommandError('Keine TrueType-Schrift mit Umlauten gefunden (Arial/DejaVu Sans).')


class Command(BaseCommand):
    help = 'Erzeugt die druckbaren Schulungsmaterialien (Arbeitsheft, Zettel, Lösung).'

    def add_arguments(self, parser):
        parser.add_argument('--out', default='../training', help='Training-Ordner')

    def handle(self, *args, **options):
        out = Path(options['out'])
        teilnehmer = out / 'teilnehmer'
        trainer = out / 'uebungen'
        teilnehmer.mkdir(parents=True, exist_ok=True)
        trainer.mkdir(parents=True, exist_ok=True)
        self.f_normal = _font(FONT_KANDIDATEN, 30)
        self.f_klein = _font(FONT_KANDIDATEN, 24)
        self.f_gross = _font(FONT_KANDIDATEN_BOLD, 42)
        self.f_fett = _font(FONT_KANDIDATEN_BOLD, 30)

        werkzeuge = out / 'werkzeuge'
        werkzeuge.mkdir(parents=True, exist_ok=True)
        self._loesung_und_daten(trainer / 'loesung-uebung6.md', werkzeuge / 'schusszettel-daten.json')
        self._nachmeldung(teilnehmer / 'meldezettel-uebung7.pdf')
        self._arbeitsheft(teilnehmer / 'arbeitsheft.pdf')
        self._handout_markdown(teilnehmer)
        self.stdout.write(self.style.SUCCESS(f'✓ Material nach {out.resolve()} geschrieben.'))

    # ── Teilnehmerblätter ────────────────────────────────────────────────────

    def _logo(self, groesse: int) -> Image.Image:
        if not LOGO_PFAD.exists():
            raise CommandError(f'App-Logo nicht gefunden: {LOGO_PFAD}')
        return Image.open(LOGO_PFAD).convert('RGBA').resize((groesse, groesse), Image.LANCZOS)

    def _umbruch(self, text: str, font, breite: int) -> list[str]:
        zeilen, aktuell = [], ''
        for wort in text.split():
            probe = f'{aktuell} {wort}'.strip()
            if font.getlength(probe) <= breite:
                aktuell = probe
            else:
                zeilen.append(aktuell)
                aktuell = wort
        if aktuell:
            zeilen.append(aktuell)
        return zeilen

    def _handout_seite(self, h: dict) -> Image.Image:
        bild = Image.new('RGB', SEITE, 'white')
        d = ImageDraw.Draw(bild)
        breite = SEITE[0] - 2 * RAND
        logo = self._logo(96)
        bild.paste(logo, (SEITE[0] - RAND - 96, RAND), logo)
        y = RAND
        d.text((RAND, y), f'Übung {h["nr"]} · {h["dauer"]}', font=self.f_klein, fill=GRAU)
        y += 40
        for zeile in self._umbruch(h['titel'], self.f_gross, breite - 130):
            d.text((RAND, y), zeile, font=self.f_gross, fill=SCHWARZ)
            y += 56
        y += 10
        logins = ', '.join(LOGINS[k] for k in h['logins'])
        d.rectangle([RAND, y, RAND + breite, y + 110], fill=HELLGRAU)
        d.text((RAND + 20, y + 14), f'Rolle: {h["rolle"]}', font=self.f_fett, fill=SCHWARZ)
        d.text((RAND + 20, y + 62), f'Benutzername: {logins}', font=self.f_normal, fill=SCHWARZ)
        y += 140
        for zeile in self._umbruch(h['ziel'], self.f_normal, breite):
            d.text((RAND, y), zeile, font=self.f_normal, fill=SCHWARZ)
            y += 42
        y += 24

        for tab in h['material']:
            d.text((RAND, y), tab['titel'], font=self.f_fett, fill=SCHWARZ)
            y += 46
            spalten = len(tab['kopf'])
            alle_zeilen = [tab['kopf']] + tab['zeilen']
            # Spaltenbreite = längster Zelleninhalt + Polster; Restbreite gleichmäßig verteilt
            bedarf = [
                max(
                    (self.f_fett if i == 0 else self.f_klein).getlength(zeile[c])
                    for i, zeile in enumerate(alle_zeilen)
                ) + 28
                for c in range(spalten)
            ]
            extra = max(0, breite - sum(bedarf)) / spalten
            spalten_w = [int(w + extra) for w in bedarf]
            gesamt_w = sum(spalten_w)
            for i, zeile in enumerate(alle_zeilen):
                kopf = i == 0
                if kopf:
                    d.rectangle([RAND, y, RAND + gesamt_w, y + 50], fill=HELLGRAU)
                d.rectangle([RAND, y, RAND + gesamt_w, y + 50], outline=SCHWARZ, width=1)
                x = RAND
                for c, text in enumerate(zeile):
                    font = self.f_fett if kopf else self.f_klein
                    d.text((x + 8, y + 12), text, font=font, fill=SCHWARZ)
                    x += spalten_w[c]
                y += 50
            y += 30

        d.text((RAND, y), 'Aufgaben', font=self.f_fett, fill=SCHWARZ)
        y += 50
        for n, aufgabe in enumerate(h['aufgaben'], start=1):
            d.text((RAND, y), f'{n}.', font=self.f_fett, fill=SCHWARZ)
            for zeile in self._umbruch(aufgabe, self.f_normal, breite - 60):
                d.text((RAND + 60, y), zeile, font=self.f_normal, fill=SCHWARZ)
                y += 40
            y += 14

        y += 10
        hoehe = 60 + sum(
            len(self._umbruch(k, self.f_normal, breite - 100)) * 40 for k in h['kontrolle']
        )
        d.rectangle([RAND, y, RAND + breite, y + hoehe], outline=SCHWARZ, width=2)
        d.rectangle([RAND, y, RAND + 12, y + hoehe], fill=(195, 153, 83))
        d.text((RAND + 36, y + 12), 'Kontrolle', font=self.f_fett, fill=SCHWARZ)
        ky = y + 56
        for kontrolle in h['kontrolle']:
            for zeile in self._umbruch(kontrolle, self.f_normal, breite - 100):
                d.text((RAND + 36, ky), zeile, font=self.f_normal, fill=SCHWARZ)
                ky += 40
        if ky > SEITE[1] - RAND:
            raise CommandError(f'Übung {h["nr"]}: Inhalt passt nicht auf eine Seite.')

        # Platz für eigene Notizen: die restliche Seite mit Schreiblinien füllen (helles Papier)
        ny = y + hoehe + 50
        if SEITE[1] - RAND - ny >= 160:
            d.text((RAND, ny), 'Notizen', font=self.f_fett, fill=GRAU)
            ly = ny + 90
            while ly < SEITE[1] - RAND:
                d.line([RAND, ly, RAND + breite, ly], fill=(200, 200, 200), width=2)
                ly += 64
        return bild

    def _titelseite(self) -> Image.Image:
        bild = Image.new('RGB', SEITE, 'white')
        d = ImageDraw.Draw(bild)
        breite = SEITE[0] - 2 * RAND
        logo = self._logo(300)
        bild.paste(logo, (RAND, RAND), logo)
        y = RAND + 360
        d.text((RAND, y), 'Schulung Liga-App', font=_font(FONT_KANDIDATEN_BOLD, 80), fill=SCHWARZ)
        y += 110
        d.text((RAND, y), 'Arbeitsheft mit allen Übungen', font=_font(FONT_KANDIDATEN, 44), fill=GRAU)
        y += 80
        d.rectangle([RAND, y, RAND + 220, y + 8], fill=GOLD)
        y += 70
        for nr, titel in ((h['nr'], h['titel']) for h in HANDOUTS):
            d.text((RAND, y), f'Übung {nr}', font=self.f_fett, fill=SCHWARZ)
            d.text((RAND + 190, y), titel, font=self.f_normal, fill=SCHWARZ)
            d.text((RAND + breite - 110, y), f'Seite {nr + 1}', font=self.f_klein, fill=GRAU)
            y += 52
        y = SEITE[1] - RAND - 330
        for zeile in ('Name:', 'Gruppe:', 'Adresse Deiner Gruppe:'):
            d.text((RAND, y), zeile, font=self.f_normal, fill=SCHWARZ)
            d.line([RAND + 380, y + 36, RAND + breite, y + 36], fill=(150, 150, 150), width=2)
            y += 90
        d.text((RAND, y + 10), 'Das Passwort steht auf dem Zettel Deiner Gruppe.', font=self.f_klein, fill=GRAU)
        return bild

    def _arbeitsheft(self, pdf_pfad: Path):
        seiten = [self._titelseite()] + [self._handout_seite(h) for h in HANDOUTS]
        seiten[0].save(pdf_pfad, 'PDF', resolution=DPI, save_all=True, append_images=seiten[1:])

    def _handout_markdown(self, ordner: Path):
        for h in HANDOUTS:
            logins = ', '.join(f'`{LOGINS[k]}`' for k in h['logins'])
            zeilen = [
                f'# Übung {h["nr"]} — {h["titel"]}',
                '',
                f'**Rolle:** {h["rolle"]} · **Benutzername:** {logins} · **Dauer:** {h["dauer"]}',
                '',
                f'**Ziel:** {h["ziel"]}',
                '',
            ]
            for tab in h['material']:
                zeilen += [f'## {tab["titel"]}', '']
                zeilen.append('| ' + ' | '.join(tab['kopf']) + ' |')
                zeilen.append('|' + '---|' * len(tab['kopf']))
                for zeile in tab['zeilen']:
                    zeilen.append('| ' + ' | '.join(zeile) + ' |')
                zeilen.append('')
            zeilen += ['## Aufgaben', '']
            zeilen += [f'{n}. {a}' for n, a in enumerate(h['aufgaben'], start=1)]
            zeilen += ['', '## Kontrolle', '']
            zeilen += [f'- {k}' for k in h['kontrolle']]
            (ordner / f'uebung-{h["nr"]}.md').write_text('\n'.join(zeilen) + '\n', encoding='utf-8')

    # ── Schusszettel ─────────────────────────────────────────────────────────

    def _loesung_und_daten(self, loesung_pfad: Path, daten_pfad: Path):
        """Lösung für den Trainer und die Pfeilwerte für das Playwright-Werkzeug.

        Den Schusszettel selbst druckt die App im Original-Layout (siehe
        `training/werkzeuge/schusszettel-exportieren.cjs`) — hier wird er nicht nachgebaut.
        """
        runde = 1
        paarungen = [(b, h, a) for (nr, b, h, a) in _SPIELPLAENE[4] if nr == runde]
        loesung = [
            '# Lösung Übung 6 (nur Trainer)\n',
            f'Erwartetes Ergebnis von Tag 1, Match {runde} — gleiche Werte wie im Seed für Übung 7/8.\n',
            '| Begegnung | Heim | Gast | Satzpunkte | Matchpunkte |',
            '|---|---|---|---|---|',
        ]
        daten_export = {}
        for begegnung, home_pos, away_pos in paarungen:
            daten = begegnung_saetze(runde, begegnung)
            sp_h, sp_a, mp_h, mp_a = satz_und_matchpunkte(daten)
            loesung.append(
                f'| #{begegnung} | {VEREIN_NAMEN[home_pos - 1]} | {VEREIN_NAMEN[away_pos - 1]} '
                f'| {sp_h}:{sp_a} | {mp_h}:{mp_a} |'
            )
            daten_export[f'b{begegnung}'] = daten
        loesung_pfad.write_text('\n'.join(loesung) + '\n', encoding='utf-8')
        daten_pfad.write_text(json.dumps(daten_export, indent=2), encoding='utf-8')

    def _nachmeldung(self, pdf_pfad: Path):
        verein_idx = 2  # Verein 3 — Kader 4, der neue Schütze wird Rückennummer 5
        bild = Image.new('RGB', SEITE, 'white')
        d = ImageDraw.Draw(bild)
        y = RAND
        d.text((RAND, y), 'Meldezettel — Nachmeldung am Wettkampftag', font=self.f_gross, fill=SCHWARZ)
        y += 90
        d.text(
            (RAND, y),
            'Ein Schütze wurde kurzfristig am Wettkampftag gemeldet. Bitte im System nachmelden.',
            font=self.f_normal, fill=GRAU,
        )
        y += 110

        zeilen = [
            ('Verein', VEREIN_NAMEN[verein_idx]),
            ('Mannschaft', f'{VEREIN_NAMEN[verein_idx]} (Nr. 1)'),
            ('Vorname', 'Mira'),
            ('Nachname', 'Brandt'),
            ('Geburtsjahr', '1992'),
            ('Nationalität', 'DE'),
            ('Mitgliedsnummer', '-06'),
            ('Beitrittsdatum', 'heutiges Datum'),
            ('Rückennummer in der Mannschaft', '5'),
        ]
        for label, wert in zeilen:
            d.rectangle([RAND, y, SEITE[0] - RAND, y + 90], outline=SCHWARZ, width=2)
            d.text((RAND + 20, y + 28), label, font=self.f_klein, fill=GRAU)
            d.text((RAND + 640, y + 24), wert, font=self.f_fett, fill=SCHWARZ)
            y += 90
        bild.save(pdf_pfad, 'PDF', resolution=DPI)
