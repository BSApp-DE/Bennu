from django.contrib import admin

from .models import PasswortResetToken, UserTOTP


@admin.register(UserTOTP)
class UserTOTPAdmin(admin.ModelAdmin):
    # secret bewusst nicht in list_display/Formular sichtbar — Anzeige würde Admin
    # faktisch MFA-Umgehung für jeden User ermöglichen (verstößt gegen "MFA-Pflicht
    # darf nicht umgangen werden"). Read-only: Reset läuft über den bestehenden
    # Endpoint DELETE /api/users/{id}/totp, nicht über den Admin.
    list_display = ('user', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('user__username',)
    exclude = ('secret',)
    readonly_fields = ('user', 'is_active', 'created_at')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(PasswortResetToken)
class PasswortResetTokenAdmin(admin.ModelAdmin):
    # token bewusst nicht anzeigen — Klartext-Token wäre ein gültiger Passwort-Reset-Link.
    list_display = ('user', 'erstellt_am', 'ablauf_zeit', 'verwendet')
    list_filter = ('verwendet',)
    search_fields = ('user__username',)
    exclude = ('token',)
    readonly_fields = ('user', 'erstellt_am', 'ablauf_zeit', 'verwendet')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
