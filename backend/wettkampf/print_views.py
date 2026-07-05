"""PDF generation helpers for Druckdaten."""
from __future__ import annotations

import base64
import hashlib
import io
from datetime import date
from collections import defaultdict

import qrcode
import qrcode.image.pil
from django.http import HttpResponse
from django.template.loader import render_to_string
from weasyprint import HTML

from .models import Wettkampftag, Mannschaft, Mannschaftsmitglied, Match, Passe, Veranstaltung


# ── Lizenznummer ──────────────────────────────────────────────────────────────

def _lizenznummer(liga_id: int, veranstaltung_id: int, mannschaft_id: int, rueckennummer: int) -> str:
    key = f"LN:{liga_id}:{veranstaltung_id}:{mannschaft_id}:{rueckennummer}"
    h = hashlib.sha256(key.encode()).hexdigest().upper()
    return f"{h[:3]}{liga_id:02d}-{h[3:6]}{veranstaltung_id:03d}-{h[6:9]}{rueckennummer:02d}"


# ── QR Code ───────────────────────────────────────────────────────────────────

def _qr_base64(url: str) -> str:
    img = qrcode.make(url, image_factory=qrcode.image.pil.PilImage)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return base64.b64encode(buf.getvalue()).decode()


# ── PDF helper ────────────────────────────────────────────────────────────────

def _render_pdf(template_name: str, context: dict) -> HttpResponse:
    html_str = render_to_string(template_name, context)
    pdf_bytes = HTML(string=html_str, base_url='').write_pdf()
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{template_name.split("/")[-1].replace(".html", ".pdf")}"'
    return response


# ── Shared data loading ───────────────────────────────────────────────────────

def _logo_base64(logo_field) -> str | None:
    """Liest ein ImageField und gibt den base64-kodierten data-URI-String zurück."""
    if not logo_field:
        return None
    try:
        with logo_field.open('rb') as f:
            data = base64.b64encode(f.read()).decode()
        return f'data:image/png;base64,{data}'
    except Exception:
        return None


def _load_wtag_context(wtag: Wettkampftag) -> dict:
    v = wtag.veranstaltung
    liga = v.liga
    ort_parts = [p for p in [wtag.ortsname, wtag.ortsinfo] if p]
    return {
        'veranstaltung_name': v.name,
        'liga_name': liga.name,
        'liga_logo_b64': _logo_base64(liga.logo),
        'sportjahr': v.sportjahr,
        'wettkampftag_tag': wtag.tag,
        'wettkampftag_datum': wtag.datum.strftime('%d.%m.%Y') if wtag.datum else '',
        'wettkampftag_uhrzeit': wtag.beginn or '',
        'wettkampftag_ort': ', '.join(ort_parts),
        'ausrichter_name': wtag.ausrichter.name if wtag.ausrichter else liga.name,
        'print_date': date.today().strftime('%d.%m.%Y'),
    }


def _load_mannschaften(wtag: Wettkampftag):
    return list(
        Mannschaft.objects.filter(veranstaltung=wtag.veranstaltung)
        .select_related('verein', 'veranstaltung__liga')
        .prefetch_related('mitglieder__vereinsmitglied')
    )


def _load_matches(wtag: Wettkampftag):
    return list(
        Match.objects.filter(wettkampftag=wtag)
        .select_related('mannschaft__verein')
        .prefetch_related('passen__mannschaftsmitglied__vereinsmitglied')
        .order_by('nr', 'scheibennummer')
    )


# ── Document builders ─────────────────────────────────────────────────────────

def build_schusszettel(wtag: Wettkampftag, base_url: str) -> HttpResponse:
    ctx = _load_wtag_context(wtag)
    matches = _load_matches(wtag)

    try:
        app_link = wtag.access_token.app_link or None
    except Exception:
        app_link = None

    SAETZE = list(range(1, 6))

    # Build passen lookup: match_id → list[Passe]
    passen_by_match: dict[int, list[Passe]] = defaultdict(list)
    for m in matches:
        for p in m.passen.all():
            passen_by_match[m.id].append(p)

    # Group matches by Begegnung
    pairs_dict: dict = defaultdict(list)
    for m in matches:
        pairs_dict[(m.nr, m.begegnung)].append(m)

    # match_id → (nr, begegnung) für "Sieger aus Runde X, Begegnung Y"-Platzhalter
    match_round_lookup: dict[int, tuple[int, int]] = {m.id: (m.nr, m.begegnung) for m in matches}

    def _team_label(m: Match, is_home: bool) -> str:
        if m.mannschaft:
            return f'{m.mannschaft.verein.name} {m.mannschaft.nummer}'
        parent_id = m.bracket_parent_home_id if is_home else m.bracket_parent_away_id
        parent = match_round_lookup.get(parent_id) if parent_id else None
        if parent:
            return f'Sieger aus Runde {parent[0]}, Begegnung {parent[1]}'
        return '—'

    def _schuetzen_for_match(m: Match) -> list[dict]:
        passen = passen_by_match.get(m.id, [])
        by_mm: dict[int, dict] = {}
        for p in passen:
            mid = p.mannschaftsmitglied_id
            vm = p.mannschaftsmitglied.vereinsmitglied
            if mid not in by_mm:
                by_mm[mid] = {
                    'name': f'{vm.vorname} {vm.nachname}',
                    'rueckennummer': p.mannschaftsmitglied.rueckennummer or '',
                    'saetze': {s: {'pfeil1': '', 'pfeil2': ''} for s in SAETZE},
                }
            satz = p.lfd_nr
            if p.ringzahl_pfeil1 is not None:
                by_mm[mid]['saetze'][satz]['pfeil1'] = p.ringzahl_pfeil1
            if p.ringzahl_pfeil2 is not None:
                by_mm[mid]['saetze'][satz]['pfeil2'] = p.ringzahl_pfeil2
        result = []
        for mm_data in sorted(by_mm.values(), key=lambda x: (x['rueckennummer'] or 999, x['name'])):
            mm_data['saetze'] = [mm_data['saetze'][s] for s in SAETZE]
            result.append(mm_data)
        # Always 3 rows (pad with empty)
        while len(result) < 3:
            result.append({
                'name': '',
                'rueckennummer': '',
                'saetze': [{'pfeil1': '', 'pfeil2': ''} for _ in SAETZE],
            })
        return result

    def _satz_summen(m: Match) -> list:
        passen = passen_by_match.get(m.id, [])
        totals = []
        for satz in SAETZE:
            satz_passen = [p for p in passen if p.lfd_nr == satz]
            if satz_passen and all(
                p.ringzahl_pfeil1 is not None and p.ringzahl_pfeil2 is not None
                for p in satz_passen
            ):
                totals.append(sum((p.ringzahl_pfeil1 or 0) + (p.ringzahl_pfeil2 or 0) for p in satz_passen))
            else:
                totals.append('')
        return totals

    def _make_sz(m: Match, team_name: str, heim_name: str, gast_name: str, qr_base64: str | None) -> dict:
        return {
            'team_name': team_name,
            'heim_name': heim_name,
            'gast_name': gast_name,
            'scheibennummer': m.scheibennummer,
            'nr': m.nr,
            'begegnung': m.begegnung,
            'schuetzen': _schuetzen_for_match(m),
            'satz_summen': _satz_summen(m),
            'fp': [getattr(m, f'strafpunkte_satz{i}') or '' for i in SAETZE],
            'heim_sp': None,
            'gast_sp': None,
            'heim_mp': None,
            'gast_mp': None,
            'qr_base64': qr_base64,
            'stechen_ausstehend': m.stechen_ausstehend,
        }

    # Collect all matches that need a Schusszettel
    sorted_pairs = [
        (nr, beg, pairs_dict[(nr, beg)])
        for (nr, beg) in sorted(pairs_dict.keys())
        if len(pairs_dict[(nr, beg)]) == 2
    ]
    all_matches: list[Match] = []
    for _, _, pair in sorted_pairs:
        home = next((m for m in pair if m.scheibennummer % 2 == 1), pair[0])
        away = next((m for m in pair if m.scheibennummer % 2 == 0), pair[1])
        all_matches.extend([home, away])

    # QR-Code nur wenn die externe App ein Link-Template hinterlegt hat.
    # {match_id} wird pro Match durch die echte Match-ID ersetzt.
    if app_link:
        qr_by_match_id = {
            m.id: _qr_base64(app_link.replace('{match_id}', str(m.id)))
            for m in all_matches
        }
    else:
        qr_by_match_id = {m.id: None for m in all_matches}

    # Build one Schusszettel per Match, paired (home+away on same page)
    sz_entries: list[dict] = []
    for nr, beg, pair in sorted_pairs:
        home = next((m for m in pair if m.scheibennummer % 2 == 1), pair[0])
        away = next((m for m in pair if m.scheibennummer % 2 == 0), pair[1])

        heim_name = _team_label(home, is_home=True)
        gast_name = _team_label(away, is_home=False)

        for m, is_home, h, g in [(home, True, heim_name, gast_name), (away, False, heim_name, gast_name)]:
            team_name = h if is_home else g
            sz = _make_sz(m, team_name, h, g, qr_by_match_id[m.id])
            sz['heim_sp'] = home.satzpunkte
            sz['gast_sp'] = away.satzpunkte
            sz['heim_mp'] = home.matchpunkte
            sz['gast_mp'] = away.matchpunkte
            sz_entries.append(sz)

    # Pair into pages: Scheibe N (home) and Scheibe N+1 (away) on the same A4
    pages = []
    for i in range(0, len(sz_entries), 2):
        pages.append({
            'first': sz_entries[i],
            'second': sz_entries[i + 1] if i + 1 < len(sz_entries) else None,
        })

    ctx['pages'] = pages
    return _render_pdf('wettkampf/print/schusszettel.html', ctx)
