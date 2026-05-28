import datetime

import nh3
from ninja_extra import api_controller, route
from ninja_jwt.authentication import JWTAuth
from ninja.errors import HttpError

from .models import HomepageConfig
from .schemas import HomepageConfigIn, HomepageConfigOut, NaechsterWettkampftagSchema

_ALLOWED_HTML_TAGS = {'p', 'br', 'strong', 'em', 'h2', 'h3', 'ul', 'ol', 'li'}
_KNOWN_WIDGET_TYPES = {'text_block', 'naechste_wettkampftage'}


def _sanitize_widgets(widgets: list[dict]) -> list[dict]:
    result = []
    for w in widgets:
        widget = dict(w)
        if widget.get('type') == 'text_block' and 'content' in widget:
            widget['content'] = nh3.clean(str(widget['content']), tags=_ALLOWED_HTML_TAGS)
        result.append(widget)
    return result


@api_controller('/homepage', tags=['Homepage'], auth=None)
class HomepageController:

    @route.get('/config', response=HomepageConfigOut)
    def get_config(self, request):
        config = HomepageConfig.get_singleton()
        return HomepageConfigOut(widgets=config.widgets)

    @route.patch('/config', response=HomepageConfigOut, auth=JWTAuth())
    def update_config(self, request, data: HomepageConfigIn):
        if not request.user.is_staff:
            raise HttpError(403, 'Nur Administratoren können die Startseite bearbeiten.')
        config = HomepageConfig.get_singleton()
        config.widgets = _sanitize_widgets(data.widgets)
        config.save()
        return HomepageConfigOut(widgets=config.widgets)

    @route.get('/naechste-wettkampftage', response=list[NaechsterWettkampftagSchema])
    def naechste_wettkampftage(self, request, count: int = 5):
        from wettkampf.models import Wettkampftag, Veranstaltung
        today = datetime.date.today()
        tage = (
            Wettkampftag.objects
            .filter(datum__gte=today, veranstaltung__phase=Veranstaltung.Phase.LAUFEND)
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
