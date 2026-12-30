from django.db import models

# Create your models here.


import json


class ArticleTag(models.Model):
    name = models.CharField(max_length=200, blank=True, null=True)
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug', blank=True, null=True)
    def __str__(self):
        return self.name

class Article(models.Model):
    title = models.CharField(max_length=255)
    content = models.JSONField()  # Для хранения JSON из Editor.js
    created_at = models.DateTimeField(auto_now_add=True)
    article_category = models.ForeignKey("ArticleCategory", on_delete=models.CASCADE, blank=True, null=True, related_name='articles')
    article_subcategory = models.ForeignKey("ArticleSubcategory",on_delete=models.CASCADE, blank=True, null=True,  related_name='articles')
    ##subsubcategory = models.ForeignKey("ArticleSubsubcategory", on_delete=models.CASCADE, blank=True, null=True, )
    in_navigation = models.BooleanField(default=True, verbose_name='Отображать в навигации сайта')
    position = models.PositiveIntegerField(default=0, verbose_name='Позиция сортировки')
    seo_tags = models.CharField(max_length=255, blank=True, null=True)
    seo_description = models.CharField(max_length=255, blank=True, null=True)
    seo_keywords = models.CharField(max_length=255, blank=True, null=True)
    seo_title = models.CharField(max_length=255, blank=True, null=True)
    alt_image = models.CharField(max_length=255, blank=True, null=True)
    title_image = models.CharField(max_length=255, blank=True, null=True)
    meta_robots = models.BooleanField(default=False, blank=True, null=True)
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug')
    image = models.ImageField(upload_to='images/%Y/%m/%d/', blank=True, null=True)
    tags = models.ManyToManyField(ArticleTag, related_name="articles")

    def __str__(self):
        return self.title


class ArticleCategory(models.Model):
    name = models.CharField(max_length=249)
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug')
    seo_tags = models.CharField(max_length=255, blank=True, null=True)
    seo_description = models.CharField(max_length=255, blank=True, null=True)
    seo_keywords = models.CharField(max_length=255, blank=True, null=True)
    seo_title = models.CharField(max_length=255, blank=True, null=True)
    alt_image = models.CharField(max_length=255, blank=True, null=True)
    title_image = models.CharField(max_length=255, blank=True, null=True)
    meta_robots = models.BooleanField(default=False, blank=True, null=True)

    def __str__(self):
        return self.name  # Возвращаем название категории
class ArticleSubcategory(models.Model):
    name = models.CharField(max_length=249)
    article_category = models.ForeignKey(ArticleCategory, related_name='subcategories', on_delete=models.CASCADE)
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug')
    seo_tags = models.CharField(max_length=255, blank=True, null=True)
    seo_description = models.CharField(max_length=255, blank=True, null=True)
    seo_keywords = models.CharField(max_length=255, blank=True, null=True)
    seo_title = models.CharField(max_length=255, blank=True, null=True)
    alt_image = models.CharField(max_length=255, blank=True, null=True)
    title_image = models.CharField(max_length=255, blank=True, null=True)
    meta_robots = models.BooleanField(default=False, blank=True, null=True)
    def __str__(self):
        return self.name  # Возвращаем название категории
class ArticleSubsubcategory(models.Model):
    name = models.CharField(max_length=249)
    article_subcategory = models.ForeignKey(ArticleSubcategory, related_name='subsubcategories', on_delete=models.CASCADE)
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug')
    seo_tags = models.CharField(max_length=255, blank=True, null=True)
    seo_description = models.CharField(max_length=255, blank=True, null=True)
    seo_keywords = models.CharField(max_length=255, blank=True, null=True)
    seo_title = models.CharField(max_length=255, blank=True, null=True)
    alt_image = models.CharField(max_length=255, blank=True, null=True)
    title_image = models.CharField(max_length=255, blank=True, null=True)
    meta_robots = models.BooleanField(default=False, blank=True, null=True)
    def __str__(self):
        return self.name  # Возвращаем название категории


