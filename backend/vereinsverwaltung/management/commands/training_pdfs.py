"""
Management-Command: python manage.py training_pdfs [--out ../training]

Erzeugt die druckbaren Schulungsmaterialien — Dev-Werkzeug, läuft nicht auf der
Trainingsinstanz selbst. Für Teilnehmer (`<out>/teilnehmer/`, ohne Technik und Befehle):
  - arbeitsheft.pdf           ein Blatt je Übung (Rolle, Material, Aufgaben, Kontrolle)
  - uebung-<n>.md             dasselbe als Markdown, je Übung
  - schusszettel-uebung6.pdf  ausgefüllte Papier-Schusszettel (Match 1, beide Begegnungen)
  - meldezettel-uebung7.pdf   Meldezettel für die Nachmeldung
Für den Trainer (`<out>/uebungen/`):
  - loesung-uebung6.md        erwartetes Ergebnis

Die Pfeilwerte stammen aus `_training_daten` — identisch mit den Ergebnissen, die
`seed_training_uebung 7/8` für dieselben Begegnungen schreibt; die Blätter stammen aus
`_training_handouts`. Die PDFs werden mit Pillow gezeichnet (keine zusätzliche Abhängigkeit);
dafür wird eine Systemschrift mit Umlauten gebraucht (Arial bzw. DejaVu Sans).
"""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from PIL import Image, ImageDraw, ImageFont

from wettkampf.api._constants import _SPIELPLAENE
from ._training_daten import begegnung_saetze, satz_und_matchpunkte
from ._training_handouts import HANDOUTS, LOGINS
from .seed_training import LIGA_NAME, NACHNAMEN, VEREIN_NAMEN, VORNAMEN
from .seed_training_uebung import KADER_GROESSE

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


def _font(kandidaten, groesse):
    for pfad in kandidaten:
        if Path(pfad).exists():
            return ImageFont.truetype(pfad, groesse)
    raise CommandError('Keine TrueType-Schrift mit Umlauten gefunden (Arial/DejaVu Sans).')


def schuetze(verein_idx: int, j: int) -> str:
    """Name des j-ten Schützen (0-basiert) eines Vereins — identisch zu `seed_training`."""
    vorname = VORNAMEN[(verein_idx * 5 + j) % len(VORNAMEN)]
    nachname = NACHNAMEN[(verein_idx * 7 + j * 3) % len(NACHNAMEN)]
    return f'{vorname} {nachname}'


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

        self._schusszettel(teilnehmer / 'schusszettel-uebung6.pdf', trainer / 'loesung-uebung6.md')
        self._nachmeldung(teilnehmer / 'meldezettel-uebung7.pdf')
        self._arbeitsheft(teilnehmer / 'arbeitsheft.pdf')
        self._handout_markdown(teilnehmer)
        self.stdout.write(self.style.SUCCESS(f'✓ Material nach {out.resolve()} geschrieben.'))

    # ── Teilnehmerblätter ────────────────────────────────────────────────────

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
        y = RAND
        d.text((RAND, y), f'Übung {h["nr"]} · {h["dauer"]}', font=self.f_klein, fill=GRAU)
        y += 40
        for zeile in self._umbruch(h['titel'], self.f_gross, breite):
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
        return bild

    def _arbeitsheft(self, pdf_pfad: Path):
        titel = Image.new('RGB', SEITE, (27, 42, 46))
        d = ImageDraw.Draw(titel)
        hell, gedimmt = (246, 243, 234), (201, 211, 207)
        d.text((RAND, 560), 'Schulung Liga-App', font=_font(FONT_KANDIDATEN_BOLD, 80), fill=hell)
        d.text((RAND, 680), 'Arbeitsheft mit allen Übungen', font=_font(FONT_KANDIDATEN, 44), fill=gedimmt)
        d.text((RAND, 1450), 'Adresse Deiner Gruppe: ______________________________',
               font=self.f_normal, fill=hell)
        d.text((RAND, 1520), 'Passwort: steht auf dem Zettel Deiner Gruppe', font=self.f_normal, fill=hell)
        seiten = [titel] + [self._handout_seite(h) for h in HANDOUTS]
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

    def _schusszettel(self, pdf_pfad: Path, loesung_pfad: Path):
        runde = 1
        # Startaufstellung in Übung 6: Position i = Verein i (siehe seed_training_uebung)
        paarungen = [(b, h, a) for (nr, b, h, a) in _SPIELPLAENE[4] if nr == runde]
        seiten = []
        loesung = [
            '# Lösung Übung 6 (nur Trainer)\n',
            f'Erwartetes Ergebnis von Tag 1, Match {runde} — gleiche Werte wie im Seed für Übung 7/8.\n',
            '| Begegnung | Heim | Gast | Satzpunkte | Matchpunkte |',
            '|---|---|---|---|---|',
        ]
        for begegnung, home_pos, away_pos in paarungen:
            daten = begegnung_saetze(runde, begegnung)
            home_idx, away_idx = home_pos - 1, away_pos - 1
            sp_h, sp_a, mp_h, mp_a = satz_und_matchpunkte(daten)
            loesung.append(
                f'| #{begegnung} | {VEREIN_NAMEN[home_idx]} | {VEREIN_NAMEN[away_idx]} '
                f'| {sp_h}:{sp_a} | {mp_h}:{mp_a} |'
            )
            seiten.append(self._schusszettel_seite(runde, begegnung, daten, home_idx, away_idx))

        seiten[0].save(
            pdf_pfad, 'PDF', resolution=DPI, save_all=True, append_images=seiten[1:]
        )
        loesung_pfad.write_text('\n'.join(loesung) + '\n', encoding='utf-8')

    def _schusszettel_seite(self, runde, begegnung, daten, home_idx, away_idx) -> Image.Image:
        bild = Image.new('RGB', SEITE, 'white')
        d = ImageDraw.Draw(bild)
        y = RAND
        d.text((RAND, y), 'Schusszettel', font=self.f_gross, fill=SCHWARZ)
        y += 60
        d.text(
            (RAND, y),
            f'{LIGA_NAME} · Wettkampftag 1 · Match {runde} · Begegnung #{begegnung}',
            font=self.f_normal, fill=GRAU,
        )
        y += 70
        d.text(
            (RAND, y),
            'Schützen Nr. 1–3 wählen · Pfeilwerte und Ringabzug (Strafpunkte) genau so eintragen.',
            font=self.f_klein, fill=GRAU,
        )
        y += 70
        scheibe = (begegnung - 1) * 2 + 1
        for seite, idx, scheibe_nr in (('home', home_idx, scheibe), ('away', away_idx, scheibe + 1)):
            y = self._tabelle(d, y, seite, idx, scheibe_nr, daten) + 60
        return bild

    def _tabelle(self, d, y, seite, verein_idx, scheibe_nr, daten) -> int:
        rolle = 'Heim' if seite == 'home' else 'Gast'
        d.text(
            (RAND, y), f'{rolle} · Scheibe {scheibe_nr} · {VEREIN_NAMEN[verein_idx]}',
            font=self.f_fett, fill=SCHWARZ,
        )
        y += 55

        satz_w, zelle_w, straf_w, zeile_h = 100, 120, 200, 78
        spalten = [satz_w] + [zelle_w] * 6 + [straf_w]
        breite = sum(spalten)
        xs = [RAND]
        for w in spalten:
            xs.append(xs[-1] + w)

        # Kopf: Schützenname über je zwei Pfeil-Spalten
        d.rectangle([RAND, y, RAND + breite, y + 100], fill=HELLGRAU, outline=SCHWARZ, width=2)
        d.text((xs[0] + 14, y + 34), 'Satz', font=self.f_klein, fill=SCHWARZ)
        for s in range(3):
            x0 = xs[1 + s * 2]
            name = schuetze(verein_idx, s)
            d.text((x0 + 8, y + 8), f'#{s + 1} {name}'[:20], font=self.f_klein, fill=SCHWARZ)
            d.text((x0 + 14, y + 56), 'Pfeil 1', font=self.f_klein, fill=GRAU)
            d.text((x0 + zelle_w + 14, y + 56), 'Pfeil 2', font=self.f_klein, fill=GRAU)
        d.text((xs[7] + 14, y + 34), 'Ringabz.', font=self.f_klein, fill=SCHWARZ)
        y += 100

        gespielt = len(daten['saetze'])
        for satz_nr in range(1, 6):
            d.rectangle([RAND, y, RAND + breite, y + zeile_h], outline=SCHWARZ, width=2)
            for x in xs[1:-1]:
                d.line([x, y, x, y + zeile_h], fill=SCHWARZ, width=2)
            d.text((xs[0] + 36, y + 22), str(satz_nr), font=self.f_fett, fill=SCHWARZ)
            if satz_nr <= gespielt:
                satz = daten['saetze'][satz_nr - 1][seite]
                for s, (p1, p2) in enumerate(satz):
                    d.text((xs[1 + s * 2] + 42, y + 20), str(p1), font=self.f_fett, fill=SCHWARZ)
                    d.text((xs[2 + s * 2] + 42, y + 20), str(p2), font=self.f_fett, fill=SCHWARZ)
                straf = daten['strafpunkte'][seite][satz_nr - 1]
                if straf:
                    d.text((xs[7] + 80, y + 20), str(straf), font=self.f_fett, fill=SCHWARZ)
            else:
                d.rectangle([xs[1], y + 2, RAND + breite - 2, y + zeile_h - 2], fill=(245, 245, 245))
                d.text((xs[1] + 20, y + 24), 'nicht gespielt (Begegnung bereits entschieden)',
                       font=self.f_klein, fill=GRAU)
            y += zeile_h
        return y

    # ── Nachmeldung ──────────────────────────────────────────────────────────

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
