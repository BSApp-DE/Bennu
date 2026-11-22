from django.contrib import admin

from .models import (
    AltdatenMapping,
    Disziplin,
    DruckVorlage,
    Liga,
    LigaDatei,
    Mannschaft,
    MannschaftVorteil,
    Mannschaftsmitglied,
    Match,
    Passe,
    Veranstaltung,
    VeranstaltungDruckVorlage,
    Wettkampftag,
    WettkampftagPin,
    WettkampftagToken,
)


@admin.register(Disziplin)
class DisziplinAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')
    search_fields = ('name',)


class WettkampftagInline(admin.TabularInline):
    model = Wettkampftag
    extra = 0
    fields = ('tag', 'datum', 'ortsname', 'beginn', 'ausrichter')


@admin.register(Liga)
class LigaAdmin(admin.ModelAdmin):
    list_display = ('name', 'disziplin', 'region', 'uebergeordnete_liga', 'verantwortlicher')
    list_filter = ('disziplin', 'region')
    search_fields = ('name',)
    autocomplete_fields = ('uebergeordnete_liga',)
    raw_id_fields = ('verantwortlicher',)


@admin.register(Veranstaltung)
class VeranstaltungAdmin(admin.ModelAdmin):
    list_display = ('name', 'sportjahr', 'liga', 'phase', 'meldedeadline', 'groesse')
    list_filter = ('sportjahr', 'phase', 'liga__disziplin')
    search_fields = ('name',)
    inlines = [WettkampftagInline]


@admin.register(Wettkampftag)
class WettkampftagAdmin(admin.ModelAdmin):
    list_display = ('veranstaltung', 'tag', 'datum', 'ortsname', 'beginn', 'ausrichter')
    list_filter = ('veranstaltung__sportjahr',)
    search_fields = ('veranstaltung__name', 'ortsname')


class MannschaftsmitgliedInline(admin.TabularInline):
    model = Mannschaftsmitglied
    extra = 0
    fields = ('vereinsmitglied', 'rueckennummer')
    autocomplete_fields = ('vereinsmitglied',)


@admin.register(Mannschaft)
class MannschaftAdmin(admin.ModelAdmin):
    list_display = ('verein', 'nummer', 'sportjahr', 'veranstaltung')
    list_filter = ('sportjahr', 'verein')
    search_fields = ('verein__name',)
    inlines = [MannschaftsmitgliedInline]


@admin.register(Mannschaftsmitglied)
class MannschaftsmitgliedAdmin(admin.ModelAdmin):
    list_display = ('mannschaft', 'vereinsmitglied', 'rueckennummer')
    search_fields = ('vereinsmitglied__vorname', 'vereinsmitglied__nachname')


@admin.register(LigaDatei)
class LigaDateiAdmin(admin.ModelAdmin):
    list_display = ('name', 'liga', 'uploaded_at')
    list_filter = ('liga',)
    search_fields = ('name', 'liga__name')


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ('wettkampftag', 'nr', 'begegnung', 'mannschaft', 'scheibennummer', 'satzpunkte', 'matchpunkte')
    list_filter = ('wettkampftag__veranstaltung__sportjahr',)
    search_fields = ('mannschaft__verein__name',)
    raw_id_fields = ('wettkampftag', 'mannschaft', 'bracket_parent_home', 'bracket_parent_away')


@admin.register(MannschaftVorteil)
class MannschaftVorteilAdmin(admin.ModelAdmin):
    list_display = ('mannschaft', 'wettkampftag', 'erstellt_am')
    search_fields = ('mannschaft__verein__name',)


@admin.register(Passe)
class PasseAdmin(admin.ModelAdmin):
    list_display = ('match', 'mannschaftsmitglied', 'lfd_nr', 'ringzahl_pfeil1', 'ringzahl_pfeil2')
    raw_id_fields = ('match', 'mannschaftsmitglied')


@admin.register(WettkampftagToken)
class WettkampftagTokenAdmin(admin.ModelAdmin):
    # token bewusst nicht anzeigen — Klartext-Token ist gültiger Bearer-Token für externe App.
    list_display = ('wettkampftag', 'geraetename', 'connected_since', 'last_active', 'expires_at')
    search_fields = ('geraetename', 'wettkampftag__veranstaltung__name')
    exclude = ('token',)
    readonly_fields = (
        'wettkampftag', 'geraetename', 'expires_at', 'created_at', 'connected_since', 'last_active', 'created_by',
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(WettkampftagPin)
class WettkampftagPinAdmin(admin.ModelAdmin):
    list_display = ('wettkampftag', 'valid_until', 'created_by', 'created_at')
    readonly_fields = ('wettkampftag', 'code', 'valid_until', 'created_at', 'created_by')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AltdatenMapping)
class AltdatenMappingAdmin(admin.ModelAdmin):
    list_display = ('import_quelle', 'tabelle', 'alt_id', 'neu_typ', 'neu_id')
    list_filter = ('import_quelle', 'tabelle', 'neu_typ')
    search_fields = ('import_quelle', 'tabelle')


@admin.register(DruckVorlage)
class DruckVorlageAdmin(admin.ModelAdmin):
    list_display = ('name', 'dokument_typ', 'sichtbarkeit', 'owner', 'ist_standard', 'aktualisiert_am')
    list_filter = ('dokument_typ', 'sichtbarkeit', 'ist_standard')
    search_fields = ('name',)


@admin.register(VeranstaltungDruckVorlage)
class VeranstaltungDruckVorlageAdmin(admin.ModelAdmin):
    list_display = ('veranstaltung', 'dokument_typ', 'vorlage')
    list_filter = ('dokument_typ',)
    search_fields = ('veranstaltung__name',)
