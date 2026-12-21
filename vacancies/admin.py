from django.contrib import admin
from unfold.admin import ModelAdmin

from vacancies.models import Vacancy, VacancyApplication


@admin.register(Vacancy)
class VacancyAdmin(ModelAdmin):
    list_display = ('title', 'city', 'employment_type', 'is_published', 'position', 'created_at')
    list_filter = ('is_published', 'employment_type', 'city')
    search_fields = ('title', 'slug', 'city')
    prepopulated_fields = {'slug': ('title',)}


@admin.register(VacancyApplication)
class VacancyApplicationAdmin(ModelAdmin):
    list_display = ('id', 'vacancy', 'user_name', 'phone', 'email', 'status', 'creation_date')
    list_filter = ('status',)
    search_fields = ('user_name', 'phone', 'email')
