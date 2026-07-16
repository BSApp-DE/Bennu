from django.contrib import admin

from .models import Disziplin, Liga, Veranstaltung, Wettkampftag, Mannschaft, Mannschaftsmitglied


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
    list_display = ('name', 'sportjahr', 'liga', 'phase', 'meldedeadline', 'groesse', 'ligaleiter')
    list_filter = ('sportjahr', 'phase', 'liga__disziplin')
    search_fields = ('name',)
    raw_id_fields = ('ligaleiter',)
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
