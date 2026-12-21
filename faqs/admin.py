from django.contrib import admin

# Register your models here.

from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import FAQ, FAQItem


@admin.register(FAQ)
class FAQAdmin(ModelAdmin):
    list_display = ('question',)  # Отображаем только вопрос в списке
    search_fields = ('question',)  # Поиск по вопросу

@admin.register(FAQItem)
class FAQItemAdmin(ModelAdmin):
    list_display = ('question', )
    search_fields = ('question', )