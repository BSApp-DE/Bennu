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
_TEASER_ZEILE = re.compile(r'^\s*teaser\s*:\s*(.*)$', re.IGNORECASE)

_md = MarkdownIt('commonmark', {'html': False, 'breaks': False})


def _ohne_codezaun(text: str) -> str:
    """Manche Modelle verpacken die Antwort in ```-Zäune — entfernen."""
    lines = text.strip().split('\n')
    if lines and lines[0].strip().startswith('```'):
        lines = lines[1:]
    if lines and lines[-1].strip() == '```':
        lines = lines[:-1]
    return '\n'.join(lines)


def trenne_teaser(antwort: str) -> tuple[str, str]:
    """Erste nicht leere Zeile `TEASER: …` (ggf. mit Folgezeilen bis zur Leerzeile) → (teaser, artikel).
    Fehlt die Zeile, ist der Teaser leer und die ganze Antwort der Artikel."""
    text = _ohne_codezaun(antwort)
    lines = text.split('\n')
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i >= len(lines):
        return '', ''
    m = _TEASER_ZEILE.match(lines[i])
    if not m:
        return '', text
    teaser_teile = [m.group(1)]
    i += 1
    while i < len(lines) and lines[i].strip():
        teaser_teile.append(lines[i])
        i += 1
    return ' '.join(teaser_teile), '\n'.join(lines[i:])


_MD_ZEICHEN = re.compile(r'[*`]+|^#+\s*', re.MULTILINE)
_MD_BILD = re.compile(r'!\[([^\]]*)\]\([^)]*\)')
_MD_LINK = re.compile(r'\[([^\]]*)\]\([^)]*\)')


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


def verarbeite_antwort(antwort: str) -> tuple[str, str]:
    """→ (text_html, teaser). `ValueError`, wenn nach der Bereinigung kein Artikel übrig bleibt."""
    teaser_roh, artikel = trenne_teaser(antwort)
    text_html = markdown_zu_html(artikel)
    if not re.sub(r'<[^>]+>|\s|&nbsp;', '', text_html):
        raise ValueError('Leerer Artikel')
    return text_html, bereinige_teaser(teaser_roh)
