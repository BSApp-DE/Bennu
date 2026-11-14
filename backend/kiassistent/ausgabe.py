"""Aufbereitung der Modellantwort (Issue #154): Teaser abtrennen, Markdown → bereinigtes HTML.

Die Berichte werden als bereinigtes HTML gespeichert (Tiptap-Editor). Das Modell antwortet in
Markdown (zuverlässiger als HTML); der Server wandelt um und bereinigt mit derselben Tag-Allowlist
wie alle anderen Berichtstexte. Das Frontend erhält nie Markdown."""
import html
import re

import nh3
from markdown_it import MarkdownIt

from homepage.api import _ALLOWED_HTML_TAGS

TEASER_MAX = 250
# Obergrenze der verarbeiteten Modellantwort (Zeichen) — begrenzt den Regex-/Markdown-Aufwand
# (Security-Review N1, Issue #164)
MAX_ANTWORT_ZEICHEN = 60_000
_TEASER_ZEILE = re.compile(r'^\s*teaser\s*:\s*(.*)$', re.IGNORECASE)

_md = MarkdownIt('commonmark', {'html': False, 'breaks': False})

_MD_ZEICHEN = re.compile(r'[*`]+|^#+\s*', re.MULTILINE)
# Begrenzte, possessive Quantoren (Python ≥ 3.11): kein Backtracking → linearer Aufwand auch bei
# 50.000 aufeinanderfolgenden `[` (vorher quadratisch)
_MD_BILD = re.compile(r'!\[([^\[\]]{0,500}+)\]\([^)]{0,2000}+\)')
_MD_LINK = re.compile(r'\[([^\[\]]{0,500}+)\]\([^)]{0,2000}+\)')


def _ohne_codezaun(text: str) -> str:
    """Manche Modelle verpacken die Antwort in ```-Zäune — entfernen."""
    lines = text.strip().split('\n')
    if lines and lines[0].strip().startswith('```'):
        lines = lines[1:]
    if lines and lines[-1].strip() == '```':
        lines = lines[:-1]
    return '\n'.join(lines)


_KOPF_ZEILE = re.compile(r'^\s*(titel|überschrift|teaser)\s*:\s*(.*)$', re.IGNORECASE)
_BLOCK_START = re.compile(r'^\s*(#|[-*+]\s|\d+[.)]\s|```)')
TITEL_MAX = 150


def trenne_kopf(antwort: str) -> tuple[str, str, str]:
    """Kopfzeilen `TITEL: …` und `TEASER: …` (Reihenfolge egal, ggf. mit Folgezeilen bis zur
    Leerzeile) abtrennen → (titel, teaser, artikel). Fehlt eine Zeile, ist der Wert leer; ein
    fehlender Titel wird (in `verarbeite_antwort`) aus der ersten Überschrift des Artikels gewonnen."""
    lines = _ohne_codezaun(antwort).split('\n')
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    werte: dict[str, list[str]] = {}
    aktuell = None
    while i < len(lines):
        zeile = lines[i]
        m = _KOPF_ZEILE.match(zeile)
        if m:
            aktuell = 'titel' if m.group(1).lower() in ('titel', 'überschrift') else 'teaser'
            werte.setdefault(aktuell, []).append(m.group(2))
        elif aktuell and zeile.strip() and not _BLOCK_START.match(zeile):
            werte[aktuell].append(zeile.strip())  # Folgezeile des Kopfwerts
        else:
            break
        i += 1
    if not werte:
        return '', '', '\n'.join(lines)
    rest = lines[i:]
    while rest and not rest[0].strip():
        rest = rest[1:]
    return ' '.join(werte.get('titel', [])), ' '.join(werte.get('teaser', [])), '\n'.join(rest)


def trenne_teaser(antwort: str) -> tuple[str, str]:
    """Wie `trenne_kopf`, aber nur (teaser, artikel) — der Titel bleibt dabei Teil des Ergebnisses
    nicht erhalten (Abwärtskompatibilität)."""
    _titel, teaser, artikel = trenne_kopf(antwort)
    return teaser, artikel



def _ueberschrift_zeile(zeile: str) -> str | None:
    """Text einer Markdown-Überschriftzeile (`# …` bis `###### …`) in linearer Zeit, sonst None."""
    s = zeile.lstrip()
    n = len(s) - len(s.lstrip('#'))
    if not 1 <= n <= 6 or len(s) <= n or not s[n].isspace():
        return None
    text = s[n:].strip().rstrip('#').rstrip()
    return text or None


def _titel_aus_ueberschrift(artikel: str) -> tuple[str, str]:
    """Erste nicht leere Zeile ist eine Markdown-Überschrift → (überschrift, rest)."""
    lines = artikel.split('\n')
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines):
        text = _ueberschrift_zeile(lines[i])
        if text:
            return text, '\n'.join(lines[i + 1:])
    return '', artikel


def bereinige_titel(roh: str) -> str:
    """Reiner Text als Überschrift: kein Markdown/HTML, höchstens 150 Zeichen (Wortgrenze)."""
    text = _MD_LINK.sub(r'\1', roh or '')
    text = html.unescape(nh3.clean(text, tags=set()))
    text = _MD_ZEICHEN.sub('', text)
    text = ' '.join(text.split()).strip(' "„“')
    if len(text) <= TITEL_MAX:
        return text
    return (text[:TITEL_MAX].rsplit(' ', 1)[0] or text[:TITEL_MAX]).rstrip(' ,;:.-–')




def bereinige_teaser(roh: str) -> str:
    """Reiner Text, höchstens 250 Zeichen (an Wortgrenze mit Auslassungszeichen gekürzt)."""
    text = _MD_LINK.sub(r'\1', roh or '')
    text = html.unescape(nh3.clean(text, tags=set()))
    text = _MD_ZEICHEN.sub('', text)
    text = ' '.join(text.split())
    if len(text) <= TEASER_MAX:
        return text
    kurz = text[: TEASER_MAX - 1].rsplit(' ', 1)[0].rstrip(' ,;:.-–')
    return (kurz or text[: TEASER_MAX - 1]) + '…'


def _ueberschriften_normalisieren(md: str) -> str:
    """Erlaubt sind nur h2/h3: `#` → `##`, `####`+ → `###`."""
    md = re.sub(r'^#\s+', '## ', md, flags=re.MULTILINE)
    return re.sub(r'^#{4,6}\s+', '### ', md, flags=re.MULTILINE)


def markdown_zu_html(markdown: str) -> str:
    """Markdown → HTML (Roh-HTML ausgeschaltet) → `nh3` mit der Berichts-Allowlist.
    Nicht erlaubte Elemente (Links, Bilder, Tabellen, Code) werden zu Text bzw. entfallen. Roh-HTML
    im Markdown wird vorab entfernt, damit es nicht als sichtbarer Text im Bericht landet."""
    markdown = nh3.clean(markdown, tags=set())  # Roh-HTML (inkl. <script>) entfernen
    markdown = _MD_LINK.sub(r'\1', _MD_BILD.sub(r'\1', markdown))  # Links/Bilder → Beschriftung
    roh = _md.render(_ueberschriften_normalisieren(markdown))
    return nh3.clean(roh, tags=_ALLOWED_HTML_TAGS, attributes={}).strip()


def verarbeite_antwort(antwort: str) -> tuple[str, str, str]:
    """→ (text_html, teaser, titel). Die Überschrift gehört nicht in den Text, sondern ins
    Titelfeld: bevorzugt die `TITEL:`-Zeile, sonst die erste Überschrift des Artikels. Eine im
    Artikel wiederholte Überschrift wird entfernt. `ValueError`, wenn nach der Bereinigung kein
    Artikel übrig bleibt."""
    antwort = (antwort or '')[:MAX_ANTWORT_ZEICHEN]
    titel_roh, teaser_roh, artikel = trenne_kopf(antwort)
    ueberschrift, ohne = _titel_aus_ueberschrift(artikel)
    if ueberschrift:
        if not titel_roh:
            titel_roh, artikel = ueberschrift, ohne
        elif bereinige_titel(ueberschrift).lower() == bereinige_titel(titel_roh).lower():
            artikel = ohne  # Titel wurde im Artikel wiederholt
    text_html = markdown_zu_html(artikel)
    if not re.sub(r'<[^>]+>|\s|&nbsp;', '', text_html):
        raise ValueError('Leerer Artikel')
    return text_html, bereinige_teaser(teaser_roh), bereinige_titel(titel_roh)
