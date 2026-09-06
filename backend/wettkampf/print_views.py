"""Shared helpers für Druckdaten-Merge-Daten (siehe `api/druckvorlage.py`).

Alle 7 ursprünglichen WeasyPrint-Dokument-Builder wurden auf PDFme migriert (Epic #70,
WP2-WP8) und aus dieser Datei entfernt — nur die von `druckvorlage.py` weiterhin genutzten
Shared-Helper (`_load_wtag_context`, `_load_mannschaften`, `_load_matches`, `_logo_base64`,
`_lizenznummer`) sind noch hier.
"""
from __future__ import annotations

import base64
import hashlib
import io
from datetime import date

from .models import Wettkampftag, Mannschaft, Match


# ── Lizenznummer ──────────────────────────────────────────────────────────────

def _lizenznummer(liga_id: int, veranstaltung_id: int, mannschaft_id: int, rueckennummer: int) -> str:
    key = f"LN:{liga_id}:{veranstaltung_id}:{mannschaft_id}:{rueckennummer}"
    h = hashlib.sha256(key.encode()).hexdigest().upper()
    return f"{h[:3]}{liga_id:02d}-{h[3:6]}{veranstaltung_id:03d}-{h[6:9]}{rueckennummer:02d}"


# ── Shared data loading ───────────────────────────────────────────────────────

def _logo_base64(logo_field) -> str | None:
    """Liest ein ImageField und gibt den base64-kodierten PNG-data-URI-String zurück.

    Logo-Uploads werden beim Speichern format-optimiert (JPEG bleibt JPEG, alles
    andere wird nach WebP konvertiert — siehe `_verify_raster_image` in
    `api/_helpers.py`). PDFme's Image-Plugin entscheidet rein am `data:image/xyz;`-
    Präfix zwischen `embedPng`/`embedJpg` und prüft die Bytes nicht selbst gegen den
    Präfix — ein als PNG deklariertes WebP/JPEG führt dort zu "keine gültigen
    PNG-Daten"-Fehlern. Deshalb hier immer nach PNG re-encoden, unabhängig vom
    tatsächlich gespeicherten Format (analog zur SVG-zu-PNG-Konvertierung beim
    Upload).
    """
    if not logo_field:
        return None
    try:
        from PIL import Image
        with logo_field.open('rb') as f:
            img = Image.open(f)
            img.load()
            buf = io.BytesIO()
            img.save(buf, format='PNG')
        data = base64.b64encode(buf.getvalue()).decode()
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
