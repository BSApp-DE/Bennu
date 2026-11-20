from django.conf import settings
from ninja_extra import NinjaExtraAPI

from backend.schemas import VersionSchema
from benachrichtigungen.api import TelegramLinkController, TelegramWebhookController
from benachrichtigungen.config import telegram_bot_username

from accounts.api import AuthController
from einstellungen.api import EinstellungenController
from homepage.api import HomepageController
from homepage.liga_berichte import LigaBerichteController
from kiassistent.api import KiController
from nachrichten.public_api import ZugangAnfrageController
from nachrichten.api import NachrichtController
from user_management.api import GroupController, PermissionController, UserController
from vereinsverwaltung.api import RegionController, VereinController, VereinsmigliedController
from wettkampf.api import (
    DisziplinController, LigaController, VeranstaltungController, WettkampftagController,
    MannschaftController, MannschaftsmitgliedController,
    TabelleController, SpielplanController, SchusszettelController,
    VorteilController,
    DruckvorlageController, DruckdatenScaffoldController,
)
from wettkampf.extern_api import ExternController
from wettkampf.public_api import PublicController

api = NinjaExtraAPI(
    title='BSApp - Bennu API',
    version='1.0.0',
    description='BSApp - Bennu API',
)

api.register_controllers(AuthController)
api.register_controllers(UserController)
api.register_controllers(GroupController)
api.register_controllers(PermissionController)
api.register_controllers(RegionController)
api.register_controllers(VereinController)
api.register_controllers(VereinsmigliedController)
api.register_controllers(DisziplinController)
api.register_controllers(LigaController)
api.register_controllers(VeranstaltungController)
api.register_controllers(WettkampftagController)
api.register_controllers(MannschaftController)
api.register_controllers(MannschaftsmitgliedController)
api.register_controllers(TabelleController)
api.register_controllers(SpielplanController)
api.register_controllers(SchusszettelController)
api.register_controllers(VorteilController)
api.register_controllers(DruckvorlageController)
api.register_controllers(DruckdatenScaffoldController)
api.register_controllers(EinstellungenController)
api.register_controllers(PublicController)
api.register_controllers(ExternController)
api.register_controllers(HomepageController)
api.register_controllers(LigaBerichteController)
api.register_controllers(KiController)
api.register_controllers(NachrichtController)
api.register_controllers(ZugangAnfrageController)
api.register_controllers(TelegramWebhookController)
api.register_controllers(TelegramLinkController)


@api.get('/config', auth=None, tags=['Config'])
def get_config(request):
    import datetime
    from einstellungen.models import AppSetting
    year_default = str(datetime.date.today().year)
    return {
        'allow_registration': getattr(settings, 'ALLOW_REGISTRATION', False),
        'aktuelles_sportjahr': int(AppSetting.get('aktuelles_sportjahr', year_default)),
        'impressum_url': getattr(settings, 'IMPRESSUM_URL', ''),
        'datenschutz_url': getattr(settings, 'DATENSCHUTZ_URL', ''),
        'telegram_bot_username': telegram_bot_username(),
    }


@api.get('/version', auth=None, response=VersionSchema, tags=['Config'])
def get_version(request):
    return {
        'version': getattr(settings, 'APP_VERSION', 'dev'),
        'build_date': getattr(settings, 'APP_BUILD_DATE', None),
    }
