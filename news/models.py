from django.db import models


class NewsTag(models.Model):
    name = models.CharField(max_length=200, blank=True, null=True)
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug', blank=True, null=True)

    def __str__(self):
        return self.name or ''


class NewsCategory(models.Model):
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
        return self.name


class NewsSubcategory(models.Model):
    name = models.CharField(max_length=249)
    news_category = models.ForeignKey(
        NewsCategory, related_name='subcategories', on_delete=models.CASCADE
    )
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug')
    seo_tags = models.CharField(max_length=255, blank=True, null=True)
    seo_description = models.CharField(max_length=255, blank=True, null=True)
    seo_keywords = models.CharField(max_length=255, blank=True, null=True)
    seo_title = models.CharField(max_length=255, blank=True, null=True)
    alt_image = models.CharField(max_length=255, blank=True, null=True)
    title_image = models.CharField(max_length=255, blank=True, null=True)
    meta_robots = models.BooleanField(default=False, blank=True, null=True)

    def __str__(self):
        return self.name


class NewsItem(models.Model):
    title = models.CharField(max_length=255)
    content = models.JSONField()  # Editor.js JSON
    created_at = models.DateTimeField(auto_now_add=True)
    news_category = models.ForeignKey(
        NewsCategory,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='items',
    )
    news_subcategory = models.ForeignKey(
        NewsSubcategory,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='items',
    )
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
    tags = models.ManyToManyField(NewsTag, related_name='items', blank=True)

    class Meta:
        ordering = ['position', '-created_at']

    def __str__(self):
        return self.title
