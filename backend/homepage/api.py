import datetime
import html

import nh3
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import File, Query
from ninja.errors import HttpError
from ninja.files import UploadedFile
from ninja_extra import api_controller, route
from accounts.auth import RollenJWTAuth

from wettkampf.api import _svg_to_png
from wettkampf.api._helpers import _verify_raster_image
from .models import AboutEintrag, HomepageConfig, HomepageWidgetBild, NewsBeitrag
from .schemas import (
    AboutEntryIn,
    AboutEntryPatch,
    AboutEntrySchema,
    HomepageConfigIn,
    HomepageConfigOut,
    NaechsterTerminTagSchema,
    NaechsterWettkampftagSchema,
    NewsBeitragAdminSchema,
    NewsBeitragDetailSchema,
    NewsBeitragIn,
    NewsBeitragListSchema,
    NewsBeitragPatch,
    NewsBildSchema,
    WidgetTitelbildSchema,
)

_ALLOWED_HTML_TAGS = {'p', 'br', 'strong', 'em', 'h2', 'h3', 'ul', 'ol', 'li'}
_KNOWN_WIDGET_TYPES = {'text_block', 'naechste_wettkampftage', 'news', 'liga_berichte'}
_NEWS_ANZAHL_DEFAULT = 3
_NEWS_ANZAHL_MAX = 20
_NEWS_AUSZUG_LAENGE = 200
_TERMINE_TAGE_MAX = 50  # Termintage der Startseite (Issue #166)
_TERMINE_PRO_TAG_MAX = 200  # Sicherheitsgrenze für die Termine je Datum
_MAX_IMAGE_SIZE = 2 * 1024 * 1024
_ALLOWED_IMAGE_TYPES = {'image/jpeg', 'image/png', 'image/webp', 'image/svg+xml', 'image/gif'}


# Regionenkette der Liga im selben Query mitladen (Kreis → Bezirk → Landesverband → Bund): hält die
# Abfragezahl der Termin-Endpoints konstant
_REGION_KETTE = 'veranstaltung__liga__region' + '__region_uebergeordnet' * 3


def _landesverband_name(region) -> str | None:
    """Name des Landesverbands einer Region: die Region selbst oder die nächste übergeordnete
    Region vom Typ „Landesverband“; None, wenn im Regionenbaum keiner liegt."""
    for _ in range(10):  # Schutz vor Zyklen im Regionenbaum
        if region is None:
            return None
        if region.region_typ == 'Landesverband':
            return region.region_name
        region = region.region_uebergeordnet
    return None


def _sanitize_widgets(widgets: list[dict]) -> list[dict]:
    result = []
    for w in widgets:
        widget = dict(w)
        if widget.get('type') == 'text_block' and 'content' in widget:
            widget['content'] = nh3.clean(str(widget['content']), tags=_ALLOWED_HTML_TAGS)
        # API-Feld `count` (englisch) ↔ gespeicherter JSON-Key `anzahl` (bestehende Konfigurationen
        # bleiben unverändert, keine Datenmigration; Schema-Regel gilt an der API-Grenze).
        if widget.get('type') == 'news':
            anzahl = widget.pop('count', widget.get('anzahl', _NEWS_ANZAHL_DEFAULT))
            widget['anzahl'] = _validate_news_anzahl(anzahl)
        if widget.get('type') == 'liga_berichte':
            anzahl = widget.pop('count', widget.get('anzahl', _NEWS_ANZAHL_DEFAULT))
            widget['anzahl'] = _validate_anzahl(anzahl, 'Berichte')
        # cover_image_url ist abgeleitet (aus HomepageWidgetBild) und wird nie persistiert,
        # sonst könnte ein veralteter Wert nach Löschen des Bilds stehen bleiben.
        widget.pop('cover_image_url', None)
        widget.pop('titelbild_url', None)
        result.append(widget)
    return result


def _widget_out(w: dict) -> dict:
    """Gespeicherte Widget-Konfiguration → API-Ausgabe: `anzahl` wird als `count` geliefert."""
    widget = dict(w)
    if widget.get('type') in ('news', 'liga_berichte') and 'anzahl' in widget:
        widget['count'] = widget.pop('anzahl')
    return widget


def _validate_anzahl(value, label: str) -> int:
    # bool ist Subklasse von int — explizit ausschließen
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= _NEWS_ANZAHL_MAX:
        raise HttpError(422, f'Anzahl der {label} muss eine ganze Zahl von 1 bis {_NEWS_ANZAHL_MAX} sein.')
    return value


def _validate_news_anzahl(value) -> int:
    return _validate_anzahl(value, 'News')


def _auszug(text_html: str) -> str:
    plain = html.unescape(nh3.clean(text_html, tags=set()))
    plain = ' '.join(plain.split())
    if len(plain) <= _NEWS_AUSZUG_LAENGE:
        return plain
    return plain[:_NEWS_AUSZUG_LAENGE].rstrip() + '…'


# About-Zeitstrahl: zusätzlich Links, nur mit http/https/mailto (kein javascript:).
_ABOUT_HTML_TAGS = _ALLOWED_HTML_TAGS | {'a'}


def _clean_about_text(text_html: str) -> str:
    cleaned = nh3.clean(
        text_html,
        tags=_ABOUT_HTML_TAGS,
        attributes={'a': {'href'}},
        url_schemes={'http', 'https', 'mailto'},
        link_rel='noopener noreferrer',
    ).strip()
    if not _auszug(cleaned):
        raise HttpError(422, 'Der Text darf nicht leer sein.')
    return cleaned


def _clean_news_text(text_html: str) -> str:
    cleaned = nh3.clean(text_html, tags=_ALLOWED_HTML_TAGS).strip()
    if not _auszug(cleaned):
        raise HttpError(422, 'Der Text darf nicht leer sein.')
    return cleaned


def _news_bild_url(n: NewsBeitrag):
    return n.bild.url if n.bild else None


def _news_list(n: NewsBeitrag) -> NewsBeitragListSchema:
    return NewsBeitragListSchema(
        id=n.id, title=n.titel, excerpt=_auszug(n.text),
        published_on=n.veroeffentlicht_am, image_url=_news_bild_url(n),
    )


def _news_detail(n: NewsBeitrag) -> NewsBeitragDetailSchema:
    return NewsBeitragDetailSchema(**_news_list(n).dict(), text=n.text)


def _news_admin(n: NewsBeitrag) -> NewsBeitragAdminSchema:
    return NewsBeitragAdminSchema(**_news_detail(n).dict(), created_at=n.erstellt_am)


def _published_news():
    return NewsBeitrag.objects.filter(veroeffentlicht_am__lte=timezone.localdate())


def _require_news_staff(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, 'Nur Administratoren können News-Beiträge verwalten.')


def _require_staff(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, 'Nur Administratoren können die Startseite bearbeiten.')


def _require_about_staff(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, 'Nur Administratoren können About-Einträge verwalten.')


def _about_entries(items: list[AboutEintrag]) -> list[AboutEntrySchema]:
    """Granularität je Eintrag aus der Gesamtmenge: einziger im Jahr → Jahr, einziger im Monat
    (bei mehreren im Jahr) → Monat, sonst Tag."""
    je_jahr: dict[int, int] = {}
    je_monat: dict[tuple[int, int], int] = {}
    for e in items:
        je_jahr[e.datum.year] = je_jahr.get(e.datum.year, 0) + 1
        key = (e.datum.year, e.datum.month)
        je_monat[key] = je_monat.get(key, 0) + 1
    result = []
    for e in items:
        if je_jahr[e.datum.year] == 1:
            display = 'year'
        elif je_monat[(e.datum.year, e.datum.month)] == 1:
            display = 'month'
        else:
            display = 'day'
        result.append(AboutEntrySchema(
            id=e.id, date=e.datum, title=e.titel, text=e.text, display=display,
        ))
    return result


def _about_one(e: AboutEintrag) -> AboutEntrySchema:
    for item in _about_entries(list(AboutEintrag.objects.all())):
        if item.id == e.id:
            return item
    raise HttpError(404, 'Eintrag nicht gefunden.')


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
                widget['cover_image_url'] = bilder[widget['id']]
            widgets.append(_widget_out(widget))
        return HomepageConfigOut(widgets=widgets)

    @route.patch('/config', response=HomepageConfigOut, auth=RollenJWTAuth())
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
        return HomepageConfigOut(widgets=[_widget_out(w) for w in config.widgets])

    @route.patch('/config/widgets/{widget_id}/titelbild', response=WidgetTitelbildSchema, auth=RollenJWTAuth())
    def upload_widget_titelbild(self, request, widget_id: str, cover_image: UploadedFile = File(...)):
        _require_staff(request)
        if cover_image.content_type not in _ALLOWED_IMAGE_TYPES:
            raise HttpError(400, 'Ungültiges Dateiformat')
        if cover_image.size > 2 * 1024 * 1024:
            raise HttpError(400, 'Titelbild darf maximal 2 MB groß sein')
        if cover_image.content_type == 'image/svg+xml':
            cover_image = _svg_to_png(cover_image)
        else:
            cover_image = _verify_raster_image(cover_image)
        obj, _created = HomepageWidgetBild.objects.get_or_create(widget_id=widget_id)
        if obj.bild:
            obj.bild.delete(save=False)
        obj.bild = cover_image
        obj.save()
        return WidgetTitelbildSchema(widget_id=widget_id, cover_image_url=obj.bild.url)

    @route.delete('/config/widgets/{widget_id}/titelbild', response={204: None}, auth=RollenJWTAuth())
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
            .select_related(_REGION_KETTE, 'ausrichter')
            .order_by('datum', 'tag')
            [:max(1, min(count, 50))]
        )
        return [
            NaechsterWettkampftagSchema(
                id=t.id,
                date=t.datum,
                day_number=t.tag,
                location_name=t.ortsname,
                location_info=t.ortsinfo,
                start_time=t.beginn,
                host_name=t.ausrichter.name if t.ausrichter else None,
                event_name=t.veranstaltung.name,
                league_name=t.veranstaltung.liga.name,
                league_id=t.veranstaltung.liga.id,
                event_id=t.veranstaltung.id,
                association_name=_landesverband_name(t.veranstaltung.liga.region),
            )
            for t in tage
        ]

    @route.get('/naechste-termine', response=list[NaechsterTerminTagSchema])
    def naechste_termine(self, request, days: int = Query(5, ge=1, le=_TERMINE_TAGE_MAX)):
        """Nächste Termintage ab heute, nach Datum gruppiert (Issue #166). `days` begrenzt die Zahl der
        Datums-Gruppen, nicht die der Termine: ein Tag mit vielen Terminen belegt nur einen Platz.
        Öffentlich; die Daten entsprechen dem Endpoint `naechste-wettkampftage` (alle Phasen)."""
        from wettkampf.models import Wettkampftag
        heute = timezone.localdate()
        daten = list(
            Wettkampftag.objects.filter(datum__gte=heute)
            .order_by('datum').values_list('datum', flat=True).distinct()[:days]
        )
        if not daten:
            return []
        wettkampftage = (
            Wettkampftag.objects.filter(datum__in=daten)
            .select_related(_REGION_KETTE, 'ausrichter')
            .order_by('datum', 'veranstaltung__liga__name', 'tag', 'id')
        )
        gruppen: dict = {d: [] for d in daten}
        for t in wettkampftage:
            gruppen[t.datum].append(t)
        ergebnis = []
        for datum in daten:
            tage_liste = gruppen[datum]
            ligen = {t.veranstaltung.liga_id: t.veranstaltung.liga.name for t in tage_liste}
            ergebnis.append(NaechsterTerminTagSchema(
                date=datum,
                count=len(tage_liste),
                leagues=[
                    {'id': liga_id, 'name': name}
                    for liga_id, name in sorted(ligen.items(), key=lambda x: (x[1].lower(), x[0]))
                ],
                appointments=[
                    NaechsterWettkampftagSchema(
                        id=t.id, date=t.datum, day_number=t.tag, location_name=t.ortsname,
                        location_info=t.ortsinfo, start_time=t.beginn,
                        host_name=t.ausrichter.name if t.ausrichter else None,
                        event_name=t.veranstaltung.name,
                        league_name=t.veranstaltung.liga.name,
                        league_id=t.veranstaltung.liga_id,
                        event_id=t.veranstaltung_id,
                        association_name=_landesverband_name(t.veranstaltung.liga.region),
                    )
                    for t in tage_liste[:_TERMINE_PRO_TAG_MAX]
                ],
            ))
        return ergebnis

    # ── News (Issue #97) ──────────────────────────────────────────────────────
    # Statische Pfade (/news/alle, /news/verwaltung) vor /news/{id:int} registrieren.

    @route.get('/news', response=list[NewsBeitragListSchema])
    def news_neueste(self, request, limit: int = Query(3, ge=1, le=_NEWS_ANZAHL_MAX)):
        return [_news_list(n) for n in _published_news()[:limit]]

    @route.get('/news/alle', response=list[NewsBeitragListSchema])
    def news_alle(self, request):
        return [_news_list(n) for n in _published_news()]

    @route.get('/news/verwaltung', response=list[NewsBeitragAdminSchema], auth=RollenJWTAuth())
    def news_verwaltung(self, request):
        _require_news_staff(request)
        return [_news_admin(n) for n in NewsBeitrag.objects.all()]

    @route.post('/news', response={201: NewsBeitragAdminSchema}, auth=RollenJWTAuth())
    def news_create(self, request, data: NewsBeitragIn):
        _require_news_staff(request)
        n = NewsBeitrag(
            titel=data.title,
            text=_clean_news_text(data.text),
            erstellt_von=request.user,
        )
        if data.published_on:
            n.veroeffentlicht_am = data.published_on
        n.save()
        return 201, _news_admin(n)

    @route.get('/news/{int:news_id}', response=NewsBeitragDetailSchema)
    def news_detail(self, request, news_id: int):
        return _news_detail(get_object_or_404(_published_news(), pk=news_id))

    @route.patch('/news/{int:news_id}', response=NewsBeitragAdminSchema, auth=RollenJWTAuth())
    def news_update(self, request, news_id: int, data: NewsBeitragPatch):
        _require_news_staff(request)
        n = get_object_or_404(NewsBeitrag, pk=news_id)
        if data.title is not None:
            n.titel = data.title
        if data.text is not None:
            n.text = _clean_news_text(data.text)
        if data.published_on is not None:
            n.veroeffentlicht_am = data.published_on
        n.save()
        return _news_admin(n)

    @route.delete('/news/{int:news_id}', response={204: None}, auth=RollenJWTAuth())
    def news_delete(self, request, news_id: int):
        _require_news_staff(request)
        n = get_object_or_404(NewsBeitrag, pk=news_id)
        if n.bild:
            n.bild.delete(save=False)
        n.delete()
        return 204, None

    @route.patch('/news/{int:news_id}/bild', response=NewsBildSchema, auth=RollenJWTAuth())
    def news_bild_upload(self, request, news_id: int, image: UploadedFile = File(...)):
        _require_news_staff(request)
        n = get_object_or_404(NewsBeitrag, pk=news_id)
        if image.content_type not in _ALLOWED_IMAGE_TYPES:
            raise HttpError(400, 'Ungültiges Dateiformat')
        if image.size > _MAX_IMAGE_SIZE:
            raise HttpError(400, 'Bild darf maximal 2 MB groß sein')
        if image.content_type == 'image/svg+xml':
            image = _svg_to_png(image)
        else:
            image = _verify_raster_image(image)
        if n.bild:
            n.bild.delete(save=False)
        n.bild = image
        n.save()
        return NewsBildSchema(image_url=n.bild.url)

    @route.delete('/news/{int:news_id}/bild', response={204: None}, auth=RollenJWTAuth())
    def news_bild_delete(self, request, news_id: int):
        _require_news_staff(request)
        n = get_object_or_404(NewsBeitrag, pk=news_id)
        if n.bild:
            n.bild.delete(save=False)
            n.bild = None
            n.save()
        return 204, None

    # ── About-Zeitstrahl (Issue #220) ─────────────────────────────────────────
    # Statischer Pfad /about/verwaltung vor /about/{id}.

    @route.get('/about', response=list[AboutEntrySchema])
    def about_list(self, request):
        return _about_entries(list(AboutEintrag.objects.all()))

    @route.get('/about/verwaltung', response=list[AboutEntrySchema], auth=RollenJWTAuth())
    def about_verwaltung(self, request):
        _require_about_staff(request)
        return _about_entries(list(AboutEintrag.objects.all()))

    @route.get('/about/verwaltung/{int:about_id}', response=AboutEntrySchema, auth=RollenJWTAuth())
    def about_detail(self, request, about_id: int):
        _require_about_staff(request)
        return _about_one(get_object_or_404(AboutEintrag, pk=about_id))

    @route.post('/about', response={201: AboutEntrySchema}, auth=RollenJWTAuth())
    def about_create(self, request, data: AboutEntryIn):
        _require_about_staff(request)
        e = AboutEintrag.objects.create(
            datum=data.date, titel=data.title,
            text=_clean_about_text(data.text), erstellt_von=request.user,
        )
        return 201, _about_one(e)

    @route.patch('/about/{int:about_id}', response=AboutEntrySchema, auth=RollenJWTAuth())
    def about_update(self, request, about_id: int, data: AboutEntryPatch):
        _require_about_staff(request)
        e = get_object_or_404(AboutEintrag, pk=about_id)
        if data.date is not None:
            e.datum = data.date
        if data.title is not None:
            e.titel = data.title
        if data.text is not None:
            e.text = _clean_about_text(data.text)
        e.save()
        return _about_one(e)

    @route.delete('/about/{int:about_id}', response={204: None}, auth=RollenJWTAuth())
    def about_delete(self, request, about_id: int):
        _require_about_staff(request)
        get_object_or_404(AboutEintrag, pk=about_id).delete()
        return 204, None
