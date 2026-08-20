from django.contrib import admin

from .models import AppSetting


@admin.register(AppSetting)
class AppSettingAdmin(admin.ModelAdmin):
    list_display = ('key', 'masked_value', 'is_secret')
    list_filter = ('is_secret',)
    search_fields = ('key',)

    @admin.display(description='Wert')
    def masked_value(self, obj):
        return '***' if obj.is_secret else obj.value
