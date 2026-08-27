from django.contrib import admin

from .models import Region, Verein, VereinsEinladung, Vereinsmitglied


@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    list_display = ('region_name', 'region_kuerzel', 'get_volles_kuerzel', 'region_typ', 'region_uebergeordnet')
    list_filter = ('region_typ',)
    search_fields = ('region_name', 'region_kuerzel')
    readonly_fields = ('get_volles_kuerzel',)

    @admin.display(description='Volles Kürzel (berechnet)')
    def get_volles_kuerzel(self, obj):
        return obj.get_volles_kuerzel()


@admin.register(Verein)
class VereinAdmin(admin.ModelAdmin):
    list_display = ('name', 'identifier', 'region', 'website')
    list_filter = ('region',)
    search_fields = ('name', 'identifier')


@admin.register(Vereinsmitglied)
class VereinsmitgliedAdmin(admin.ModelAdmin):
    list_display = ('nachname', 'vorname', 'mitgliedsnummer', 'verein', 'beitrittsdatum')
    list_filter = ('verein', 'nationalitaet')
    search_fields = ('vorname', 'nachname', 'mitgliedsnummer')


@admin.register(VereinsEinladung)
class VereinsEinladungAdmin(admin.ModelAdmin):
    # token bewusst nicht anzeigen — Klartext-Token wäre ein gültiger Registrierungslink.
    list_display = ('email', 'verein', 'rolle', 'eingeladen_von', 'erstellt_am')
    list_filter = ('rolle', 'verein')
    search_fields = ('email', 'verein__name')
    exclude = ('token',)
    readonly_fields = ('erstellt_am',)
