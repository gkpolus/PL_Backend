from django.contrib import admin
from unfold.admin import ModelAdmin

from blog.models import Article, ArticleCategory, ArticleSubcategory


# Register your models here.

@admin.register(Article)
class ArticleAdmin(ModelAdmin):
    pass

@admin.register(ArticleCategory)
class ArticleCategoryAdmin(ModelAdmin):
    pass

@admin.register(ArticleSubcategory)
class ArticleSubcategoryAdmin(ModelAdmin):
    pass