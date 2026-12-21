from django.contrib import admin

from pages.models import Achievement


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ('title', 'kind', 'position', 'is_published', 'created_at')
    list_filter = ('kind', 'is_published')
    search_fields = ('title',)
    list_editable = ('position', 'is_published')
