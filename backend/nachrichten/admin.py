from django.contrib import admin

from .models import Benachrichtigungseinstellung, Nachricht


@admin.register(Nachricht)
class NachrichtAdmin(admin.ModelAdmin):
    list_display = ('betreff', 'sender', 'empfaenger', 'erstellt_am', 'gelesen_am')
    list_filter = ('erstellt_am',)
    search_fields = ('betreff', 'text', 'sender__username', 'empfaenger__username')
    raw_id_fields = ('sender', 'empfaenger', 'parent')


@admin.register(Benachrichtigungseinstellung)
class BenachrichtigungseinstellungAdmin(admin.ModelAdmin):
    list_display = ('user', 'intervall', 'letzte_benachrichtigung_am')
    list_filter = ('intervall',)
    search_fields = ('user__username',)
