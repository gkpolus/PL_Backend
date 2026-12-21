from django.contrib import admin
from unfold.admin import ModelAdmin

from news.models import NewsCategory, NewsItem, NewsSubcategory, NewsTag


@admin.register(NewsItem)
class NewsItemAdmin(ModelAdmin):
    pass


@admin.register(NewsCategory)
class NewsCategoryAdmin(ModelAdmin):
    pass


@admin.register(NewsSubcategory)
class NewsSubcategoryAdmin(ModelAdmin):
    pass


@admin.register(NewsTag)
class NewsTagAdmin(ModelAdmin):
    pass
