"""Gemeinsam genutzte kleine Hilfsfunktionen ohne Controller-Abhängigkeiten."""
import io

import cairosvg
import nh3
from django.core.files.uploadedfile import InMemoryUploadedFile
from ninja.errors import HttpError

_ALLOWED_HTML_TAGS = {'p', 'br', 'strong', 'em', 'h2', 'h3', 'ul', 'ol', 'li'}
_SVG_MAX_DIMENSION = 1000


def _sanitize_html(raw: str) -> str:
    return nh3.clean(raw, tags=_ALLOWED_HTML_TAGS)


def _verify_raster_image(upload: 'UploadedFile') -> None:
    """Verifiziert, dass ein Upload tatsächlich ein dekodierbares Rasterbild ist.

    Der client-gesendete content_type ist frei wählbar und darf nicht als alleiniger
    Nachweis gelten (Issue #107) — erst ein erfolgreiches Pillow-Decoding bestätigt,
    dass die Datei kein z.B. als Bild getarntes HTML/JS ist. Nur für Nicht-SVG-Uploads
    zuständig: SVGs werden über _svg_to_png bereits durch Re-Encoding sanitisiert.
    """
    from PIL import Image
    try:
        img = Image.open(upload.file)
        img.verify()
        upload.file.seek(0)
    except Exception:
        raise HttpError(400, 'Datei ist kein gültiges Bild.')


def _svg_to_png(upload: 'UploadedFile') -> 'InMemoryUploadedFile':
    """Render SVG to PNG (max 1000px, no external refs). Returns an InMemoryUploadedFile."""
    png_bytes = cairosvg.svg2png(
        file_obj=upload,
        unsafe=False,
        output_width=_SVG_MAX_DIMENSION,
        output_height=_SVG_MAX_DIMENSION,
    )
    buf = io.BytesIO(png_bytes)
    base_name = upload.name.rsplit('.', 1)[0] if '.' in upload.name else upload.name
    return InMemoryUploadedFile(buf, 'logo', f'{base_name}.png', 'image/png', len(png_bytes), None)


def _can(user, perm: str) -> bool:
    return user.is_staff or user.has_perm(perm)
