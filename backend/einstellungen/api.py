import datetime

from ninja.errors import HttpError
from ninja_extra import api_controller, route
from accounts.auth import RollenJWTAuth

from .models import AppSetting
from .schemas import (
    AppSettingsSchema, UpdateAppSettingsSchema,
    AppSettingItemSchema, BulkUpdateSchema,
)


@api_controller('/einstellungen', auth=RollenJWTAuth(), tags=['Einstellungen'])
class EinstellungenController:

    def _read_typed(self) -> dict:
        year_default = str(datetime.date.today().year)
        return {
            'aktuelles_sportjahr': int(AppSetting.get('aktuelles_sportjahr', year_default)),
        }

    def _list_all(self) -> list[AppSettingItemSchema]:
        return [
            AppSettingItemSchema(
                key=s.key,
                value=None if s.is_secret else s.value,
                is_secret=s.is_secret,
                is_set=bool(s.value),
            )
            for s in AppSetting.objects.all()
        ]

    # ── Typisierter Endpoint für den Frontend-Store ───────────────────────────

    @route.get('', response=AppSettingsSchema)
    def get_einstellungen(self, request):
        """Nicht-geheime Kern-Einstellungen — für alle eingeloggten Benutzer lesbar."""
        return self._read_typed()

    @route.patch('', response=AppSettingsSchema)
    def update_einstellungen(self, request, data: UpdateAppSettingsSchema):
        """Aktualisiert Kern-Einstellungen — nur für Admins."""
        if not request.user.is_staff:
            raise HttpError(403, 'Forbidden')
        if data.aktuelles_sportjahr is not None:
            AppSetting.set('aktuelles_sportjahr', str(data.aktuelles_sportjahr))
        return self._read_typed()

    # ── Generischer Admin-Endpoint für die Einstellungsseite ─────────────────

    @route.get('/alle', response=list[AppSettingItemSchema])
    def list_alle(self, request):
        """Alle Einstellungen inkl. is_set-Flag — Secret-Werte werden nie zurückgegeben."""
        if not request.user.is_staff:
            raise HttpError(403, 'Forbidden')
        return self._list_all()

    @route.patch('/alle', response=list[AppSettingItemSchema])
    def update_alle(self, request, data: BulkUpdateSchema):
        """Setzt beliebige Einstellungen. Leere Werte bei Secrets → kein Überschreiben."""
        if not request.user.is_staff:
            raise HttpError(403, 'Forbidden')
        for item in data.settings:
            if item.is_secret and not item.value:
                continue  # leeres Passwort-Feld = bestehenden Wert beibehalten
            AppSetting.set(item.key, item.value, item.is_secret)
        return self._list_all()
