import datetime

import nh3
from ninja import File
from ninja.errors import HttpError
from ninja.files import UploadedFile
from ninja_extra import api_controller, route
from ninja_jwt.authentication import JWTAuth

from wettkampf.api import _svg_to_png
from wettkampf.api._helpers import _verify_raster_image
from .models import HomepageConfig, HomepageWidgetBild
from .schemas import (
    HomepageConfigIn,
    HomepageConfigOut,
    NaechsterWettkampftagSchema,
    WidgetTitelbildSchema,
)

_ALLOWED_HTML_TAGS = {'p', 'br', 'strong', 'em', 'h2', 'h3', 'ul', 'ol', 'li'}
_KNOWN_WIDGET_TYPES = {'text_block', 'naechste_wettkampftage'}
_ALLOWED_IMAGE_TYPES = {'image/jpeg', 'image/png', 'image/webp', 'image/svg+xml', 'image/gif'}


def _sanitize_widgets(widgets: list[dict]) -> list[dict]:
    result = []
    for w in widgets:
        widget = dict(w)
        if widget.get('type') == 'text_block' and 'content' in widget:
            widget['content'] = nh3.clean(str(widget['content']), tags=_ALLOWED_HTML_TAGS)
        # titelbild_url ist abgeleitet (aus HomepageWidgetBild) und wird nie persistiert,
        # sonst könnte ein veralteter Wert nach Löschen des Bilds stehen bleiben.
        widget.pop('titelbild_url', None)
        result.append(widget)
    return result


def _require_staff(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, 'Nur Administratoren können die Startseite bearbeiten.')


@api_controller('/homepage', tags=['Homepage'], auth=None)
class HomepageController:

    @route.get('/config', response=HomepageConfigOut)
    def get_config(self, request):
        config = HomepageConfig.get_singleton()
        widget_ids = [
            w.get('id') for w in config.widgets if w.get('type') == 'text_block' and w.get('id')
        ]
        bilder = {
            b.widget_id: b.bild.url
            for b in HomepageWidgetBild.objects.filter(widget_id__in=widget_ids)
            if b.bild
        }
        widgets = []
        for w in config.widgets:
            widget = dict(w)
            if widget.get('type') == 'text_block' and widget.get('id') in bilder:
                widget['titelbild_url'] = bilder[widget['id']]
            widgets.append(widget)
        return HomepageConfigOut(widgets=widgets)

    @route.patch('/config', response=HomepageConfigOut, auth=JWTAuth())
    def update_config(self, request, data: HomepageConfigIn):
        _require_staff(request)
        config = HomepageConfig.get_singleton()
        config.widgets = _sanitize_widgets(data.widgets)
        config.save()
        # Verwaiste Titelbilder aufräumen (Widget wurde gelöscht oder umbenannt)
        current_ids = {w.get('id') for w in config.widgets if w.get('id')}
        for bild in HomepageWidgetBild.objects.exclude(widget_id__in=current_ids):
            if bild.bild:
                bild.bild.delete(save=False)
            bild.delete()
        return HomepageConfigOut(widgets=config.widgets)

    @route.patch('/config/widgets/{widget_id}/titelbild', response=WidgetTitelbildSchema, auth=JWTAuth())
    def upload_widget_titelbild(self, request, widget_id: str, titelbild: UploadedFile = File(...)):
        _require_staff(request)
        if titelbild.content_type not in _ALLOWED_IMAGE_TYPES:
            raise HttpError(400, 'Ungültiges Dateiformat')
        if titelbild.size > 2 * 1024 * 1024:
            raise HttpError(400, 'Titelbild darf maximal 2 MB groß sein')
        if titelbild.content_type == 'image/svg+xml':
            titelbild = _svg_to_png(titelbild)
        else:
            titelbild = _verify_raster_image(titelbild)
        obj, _created = HomepageWidgetBild.objects.get_or_create(widget_id=widget_id)
        if obj.bild:
            obj.bild.delete(save=False)
        obj.bild = titelbild
        obj.save()
        return WidgetTitelbildSchema(widget_id=widget_id, titelbild_url=obj.bild.url)

    @route.delete('/config/widgets/{widget_id}/titelbild', response={204: None}, auth=JWTAuth())
    def delete_widget_titelbild(self, request, widget_id: str):
        _require_staff(request)
        try:
            obj = HomepageWidgetBild.objects.get(widget_id=widget_id)
        except HomepageWidgetBild.DoesNotExist:
            return 204, None
        if obj.bild:
            obj.bild.delete(save=False)
        obj.delete()
        return 204, None

    @route.get('/naechste-wettkampftage', response=list[NaechsterWettkampftagSchema])
    def naechste_wettkampftage(self, request, count: int = 5):
        from wettkampf.models import Wettkampftag
        today = datetime.date.today()
        tage = (
            Wettkampftag.objects
            .filter(datum__gte=today)
            .select_related('veranstaltung__liga', 'ausrichter')
            .order_by('datum', 'tag')
            [:max(1, min(count, 50))]
        )
        return [
            NaechsterWettkampftagSchema(
                id=t.id,
                datum=t.datum,
                tag=t.tag,
                ortsname=t.ortsname,
                ortsinfo=t.ortsinfo,
                beginn=t.beginn,
                ausrichter_name=t.ausrichter.name if t.ausrichter else None,
                veranstaltung_name=t.veranstaltung.name,
                liga_name=t.veranstaltung.liga.name,
                liga_id=t.veranstaltung.liga.id,
                veranstaltung_id=t.veranstaltung.id,
            )
            for t in tage
        ]
