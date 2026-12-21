from django.contrib import admin

# Register your models here.

from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import TicketCalculationQuantityOfMaterials
class TicketCalculationAdmin(ModelAdmin):
    list_display = ('phone', 'creation_date', 'status')  # Поля, которые будут отображаться в списке
    search_fields = ('phone',)  # Поля, по которым можно будет искать
    list_filter = ('status',)  # Фильтрация по статусу
admin.site.register(TicketCalculationQuantityOfMaterials, TicketCalculationAdmin)