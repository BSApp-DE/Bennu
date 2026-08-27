"""Gemeinsam genutzte kleine Hilfsfunktionen ohne Controller-Abhängigkeiten."""
import io

import cairosvg
import nh3
from django.core.files.uploadedfile import InMemoryUploadedFile
from ninja.errors import HttpError

_ALLOWED_HTML_TAGS = {'p', 'br', 'strong', 'em', 'h2', 'h3', 'ul', 'ol', 'li'}
_SVG_MAX_DIMENSION = 1000
_RASTER_MAX_DIMENSION = 1000


def _sanitize_html(raw: str) -> str:
    return nh3.clean(raw, tags=_ALLOWED_HTML_TAGS)


def _verify_raster_image(upload: 'UploadedFile') -> 'UploadedFile':
    """Verifiziert und normalisiert einen Raster-Bild-Upload (Issue #24).

    Der client-gesendete content_type ist frei wählbar und darf nicht als alleiniger
    Nachweis gelten (Issue #107) — erst ein erfolgreiches Pillow-Decoding bestätigt,
    dass die Datei kein z.B. als Bild getarntes HTML/JS ist. Nur für Nicht-SVG-Uploads
    zuständig: SVGs werden über _svg_to_png bereits durch Re-Encoding sanitisiert.

    Zusätzlich (Issue #24):
    - Animierte GIFs werden immer auf ihr erstes Frame reduziert (Logos brauchen keine
      Animation, spart Speicherplatz).
    - Alle anderen Raster-Formate werden auf max. _RASTER_MAX_DIMENSION längste Seite
      herunterskaliert, falls sie größer sind — kein Hochskalieren kleinerer Bilder.

    Gibt den (ggf. neu erzeugten) Upload zurück; der Aufrufer muss den Rückgabewert
    verwenden.
    """
    from PIL import Image
    try:
        img = Image.open(upload.file)
        img.verify()
    except Exception:
        raise HttpError(400, 'Datei ist kein gültiges Bild.')
    # Pillow verlangt nach verify() ein frisches Image.open(), bevor weiter mit den
    # Pixeldaten gearbeitet werden darf.
    upload.file.seek(0)
    img = Image.open(upload.file)

    if getattr(img, 'is_animated', False):
        return _first_frame_only(img, upload)

    width, height = img.size
    if max(width, height) <= _RASTER_MAX_DIMENSION:
        upload.file.seek(0)
        return upload
    return _resize_raster(img, upload)


def _first_frame_only(img: 'Image.Image', upload: 'UploadedFile') -> 'InMemoryUploadedFile':
    """Reduziert ein animiertes Bild (GIF) auf sein erstes Frame, re-encodiert als GIF."""
    frame = img.convert('RGBA') if img.mode not in ('RGB', 'RGBA', 'P') else img.copy()
    if max(frame.size) > _RASTER_MAX_DIMENSION:
        frame.thumbnail((_RASTER_MAX_DIMENSION, _RASTER_MAX_DIMENSION), Image.LANCZOS)
    buf = io.BytesIO()
    frame.save(buf, format='GIF')
    content = buf.getvalue()
    return InMemoryUploadedFile(buf, 'logo', upload.name, 'image/gif', len(content), None)


def _resize_raster(img: 'Image.Image', upload: 'UploadedFile') -> 'InMemoryUploadedFile':
    """Skaliert ein Raster-Bild auf max. _RASTER_MAX_DIMENSION längste Seite herunter."""
    from PIL import Image as PILImage
    resized = img.copy()
    resized.thumbnail((_RASTER_MAX_DIMENSION, _RASTER_MAX_DIMENSION), PILImage.LANCZOS)
    fmt = img.format or 'PNG'
    buf = io.BytesIO()
    save_kwargs = {}
    if fmt == 'JPEG' and resized.mode in ('RGBA', 'P'):
        resized = resized.convert('RGB')
    resized.save(buf, format=fmt, **save_kwargs)
    content = buf.getvalue()
    return InMemoryUploadedFile(buf, 'logo', upload.name, upload.content_type, len(content), None)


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
