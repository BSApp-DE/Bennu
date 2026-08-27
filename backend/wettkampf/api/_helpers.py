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
    - Speicherplatz-Optimierung: JPEG bleibt JPEG (bereits verlustbehaftet komprimiert,
      kein Zusatznutzen), alles andere (PNG, statisches GIF, BMP, ...) wird nach WebP
      konvertiert — deutlich kleiner als PNG, im Gegensatz zu JPEG aber mit erhaltenem
      Alpha-Kanal (wichtig für Logos mit transparentem Hintergrund). Ein bereits als
      WebP hochgeladenes Bild bleibt WebP.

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
    target_format = _target_raster_format(img.format)
    if max(width, height) <= _RASTER_MAX_DIMENSION and img.format == target_format:
        # Kein Resize/Format-Wechsel nötig — trotzdem die Endung normalisieren (Issue #25):
        # sonst würde der client-gesendete Dateiname (z.B. "evil.html" bei gültigen,
        # nur zufällig kleinen JPEG-Bytes) unverändert für den Storage-Pfad übernommen.
        upload.file.seek(0)
        _rename_to_verified_format(upload, target_format)
        return upload
    return _resize_raster(img, upload, target_format)


def _target_raster_format(original_format: str | None) -> str:
    """JPEG/WebP bleiben wie sie sind, alles andere wird nach WebP konvertiert
    (kleiner als PNG, anders als JPEG aber mit Alpha-Kanal — Issue #24)."""
    if original_format in ('JPEG', 'WEBP'):
        return original_format
    return 'WEBP'


_FORMAT_EXT = {'JPEG': '.jpg', 'WEBP': '.webp', 'GIF': '.gif', 'PNG': '.png'}
_FORMAT_CONTENT_TYPE = {
    'JPEG': 'image/jpeg', 'WEBP': 'image/webp', 'GIF': 'image/gif', 'PNG': 'image/png',
}


def _rename_to_verified_format(upload: 'UploadedFile', target_format: str) -> None:
    """Normalisiert upload.name auf die zum tatsächlich verifizierten Format passende
    Endung (Issue #25) — verhindert Endungs-Schmuggel: der client-gesendete Dateiname
    (inkl. Endung) ist frei wählbar und darf nie unverändert für den Storage-Pfad
    übernommen werden, sonst könnte z.B. eine als Bild getarnte Datei unter .html
    gespeichert und vom Webserver als text/html ausgeliefert werden."""
    base_name = upload.name.rsplit('.', 1)[0] if '.' in upload.name else upload.name
    upload.name = f'{base_name}{_FORMAT_EXT[target_format]}'


def _save_as(img: 'Image.Image', upload: 'UploadedFile', target_format: str) -> 'InMemoryUploadedFile':
    buf = io.BytesIO()
    save_kwargs = {'quality': 90, 'method': 6} if target_format == 'WEBP' else {}
    if target_format == 'JPEG' and img.mode in ('RGBA', 'P'):
        img = img.convert('RGB')
    img.save(buf, format=target_format, **save_kwargs)
    content = buf.getvalue()
    base_name = upload.name.rsplit('.', 1)[0] if '.' in upload.name else upload.name
    name = f'{base_name}{_FORMAT_EXT[target_format]}'
    return InMemoryUploadedFile(
        buf, 'logo', name, _FORMAT_CONTENT_TYPE[target_format], len(content), None,
    )


def _first_frame_only(img: 'Image.Image', upload: 'UploadedFile') -> 'InMemoryUploadedFile':
    """Reduziert ein animiertes Bild (GIF) auf sein erstes Frame und konvertiert es
    nach WebP (Alpha-Kanal bleibt erhalten, deutlich kleiner als GIF)."""
    from PIL import Image as PILImage
    frame = img.convert('RGBA') if img.mode not in ('RGB', 'RGBA') else img.copy()
    if max(frame.size) > _RASTER_MAX_DIMENSION:
        frame.thumbnail((_RASTER_MAX_DIMENSION, _RASTER_MAX_DIMENSION), PILImage.LANCZOS)
    return _save_as(frame, upload, 'WEBP')


def _resize_raster(
    img: 'Image.Image', upload: 'UploadedFile', target_format: str,
) -> 'InMemoryUploadedFile':
    """Skaliert ein Raster-Bild bei Bedarf auf max. _RASTER_MAX_DIMENSION längste Seite
    herunter und speichert es im ermittelten Zielformat (siehe _target_raster_format)."""
    from PIL import Image as PILImage
    resized = img.copy()
    if max(resized.size) > _RASTER_MAX_DIMENSION:
        resized.thumbnail((_RASTER_MAX_DIMENSION, _RASTER_MAX_DIMENSION), PILImage.LANCZOS)
    return _save_as(resized, upload, target_format)


def _verify_generic_image(upload: 'UploadedFile') -> 'UploadedFile':
    """Verifiziert + normalisiert einen Bild-Upload OHNE die Logo-spezifischen
    Geschäftsregeln aus _verify_raster_image (kein Resize auf _RASTER_MAX_DIMENSION,
    kein Forced-WebP) — für generische Bild-Anhänge (Issue #25, z.B. Liga-Dateien),
    bei denen Original-Auflösung/-Qualität erhalten bleiben soll.

    Schließt dieselbe Sicherheitslücke wie _verify_raster_image: die gespeicherte
    Endung wird immer aus dem tatsächlich verifizierten Pillow-Format abgeleitet,
    nie aus dem client-gesendeten Dateinamen übernommen. Ein animiertes Bild wird
    dabei (wie bei einem generischen Datei-Anhang unkritisch) auf sein erstes Frame
    reduziert, da ein einfaches Re-Encode ohne save_all= das ohnehin bewirkt.
    """
    from PIL import Image
    try:
        img = Image.open(upload.file)
        img.verify()
    except Exception:
        raise HttpError(400, 'Datei ist kein gültiges Bild.')
    upload.file.seek(0)
    img = Image.open(upload.file)

    if img.format in _FORMAT_EXT and not getattr(img, 'is_animated', False):
        upload.file.seek(0)
        _rename_to_verified_format(upload, img.format)
        return upload
    fmt = img.format if img.format in _FORMAT_EXT else 'PNG'
    return _save_as(img, upload, fmt)


def _verify_pdf(upload: 'UploadedFile') -> 'UploadedFile':
    """Verifiziert die PDF-Magic-Bytes (Issue #25) und normalisiert die Endung auf
    .pdf, unabhängig vom client-gesendeten Dateinamen/content_type."""
    upload.file.seek(0)
    header = upload.file.read(5)
    upload.file.seek(0)
    if header != b'%PDF-':
        raise HttpError(400, 'Datei ist kein gültiges PDF.')
    base_name = upload.name.rsplit('.', 1)[0] if '.' in upload.name else upload.name
    upload.name = f'{base_name}.pdf'
    return upload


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
