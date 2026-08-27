from django.contrib import admin

from .models import HomepageConfig, HomepageWidgetBild


@admin.register(HomepageConfig)
class HomepageConfigAdmin(admin.ModelAdmin):
    list_display = ('id',)


@admin.register(HomepageWidgetBild)
class HomepageWidgetBildAdmin(admin.ModelAdmin):
    list_display = ('widget_id', 'bild')
    search_fields = ('widget_id',)
