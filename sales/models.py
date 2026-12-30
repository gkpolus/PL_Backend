from django.db import models
from django.utils.text import slugify

# Create your models here.

from django_ckeditor_5.fields import CKEditor5Field
class Promotion(models.Model):
    title = models.CharField(max_length=255, verbose_name='Название акции')
    description = CKEditor5Field(verbose_name='Описание акции', blank=True, null=True)
    short_description = models.CharField(max_length=249, verbose_name='Краткое описание', blank=True, null=True)
    start_date = models.DateTimeField(verbose_name='Дата начала', blank=True, null=True)
    end_date = models.DateTimeField(verbose_name='Дата окончания', blank=True, null=True)
    image = models.ImageField(upload_to='promotions/%Y/%m/%d/', verbose_name='Изображение акции', blank=True, null=True)
    this_promotion_is_always_valid = models.BooleanField(default=True, verbose_name='Действует всегда', blank=True, null=True)
    what_the_promotion_is_valid_for = models.CharField(max_length=249, blank=True, null=True)
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug', blank=False, null=False)
    def __str__(self):
        return self.title
    class Meta:
        verbose_name = 'Акция'
        verbose_name_plural = 'Акции'

    def save(self, *args, **kwargs):
        # Автоматически заполняем slug на основе name
        if not self.slug:
            base_slug = slugify(self.title)
            slug = base_slug
            counter = 1

            # Проверка на уникальность slug
            while Promotion.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1

            self.slug = slug
        super().save(*args, **kwargs)