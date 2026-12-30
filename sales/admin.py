from django.contrib import admin
from unfold.admin import ModelAdmin

# Register your models here.
from .models import Promotion



import pymorphy3
morph = pymorphy3.MorphAnalyzer()
def decline_word(word, case='nominative'):
    parsed = morph.parse(word)[0]
    if case == 'nominative':
        return parsed.inflect({'nomn'}).word
    elif case == 'genitive':
        return parsed.inflect({'gent'}).word
    elif case == 'dative':
        return parsed.inflect({'datv'}).word
    elif case == 'accusative':
        return parsed.inflect({'accs'}).word
    elif case == 'instrumental':
        return parsed.inflect({'ablt'}).word
    elif case == 'prepositional':
        return parsed.inflect({'loct'}).word
    else:
        return word


@admin.register(Promotion)
class PromotionAdmin(ModelAdmin):
    # Переопределяем метку для кнопки "Добавить"
    def get_add_button_label(self):
        return f"Добавить {decline_word('Акция', case='accusative')}"
    def changelist_view(self, request, extra_context=None):
        if extra_context is None:
            extra_context = {}
        extra_context['add_button_label'] = self.get_add_button_label()
        return super().changelist_view(request, extra_context=extra_context)
    def get_urls(self):
        urls = super().get_urls()
        return urls
    list_display = ('title', 'start_date', 'end_date')
    search_fields = ('title',)
    prepopulated_fields = {'slug': ('title', ), }