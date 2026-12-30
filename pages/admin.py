from django.contrib import admin

from pages.models import Achievement, HomeSlide, SiteScript


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ('title', 'kind', 'position', 'is_published', 'created_at')
    list_filter = ('kind', 'is_published')
    search_fields = ('title',)
    list_editable = ('position', 'is_published')


@admin.register(HomeSlide)
class HomeSlideAdmin(admin.ModelAdmin):
    list_display = ('title', 'placement', 'position', 'is_published')
    list_filter = ('placement', 'is_published')
    search_fields = ('title', 'title_accent', 'text')
    list_editable = ('position', 'is_published')


@admin.register(SiteScript)
class SiteScriptAdmin(admin.ModelAdmin):
    list_display = ('title', 'placement', 'is_enabled', 'sort_order', 'updated_at')
    list_filter = ('placement', 'is_enabled')
    search_fields = ('title', 'code')
    list_editable = ('is_enabled', 'sort_order')
