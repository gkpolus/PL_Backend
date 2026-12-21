# from django.db import models
# from django.utils.text import slugify
#
# from products.models import CatalogFilter, Tag
#
#
# # Create your models here.
# class Category(models.Model):
#     """
#     Модель для категорий товаров.
#     """
#     name = models.CharField(max_length=100, unique=True, verbose_name='Название категории')
#     description = models.TextField(blank=True, verbose_name='Описание категории')
#     created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
#     updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')
#     tags = models.ManyToManyField(Tag, related_name='categories', blank=True, verbose_name='Хэштеги')
#     image = models.ImageField(upload_to='categories/images/%Y/%m/%d/', verbose_name='Изображение', blank=True, null=True)
#     slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug')
#     filter = models.ForeignKey(CatalogFilter, on_delete=models.CASCADE, verbose_name='Фильтр', blank=True, null=True)
#     class Meta:
#         verbose_name = '1. Категория'
#         verbose_name_plural = '1. Категории'
#         ordering = ['name']  # Сортировка по имени категории
#     def __str__(self):
#         return self.name
#
#     def save(self, *args, **kwargs):
#         # Автоматически заполняем slug на основе name
#         if not self.slug:
#             base_slug = slugify(self.name)
#             slug = base_slug
#             counter = 1
#
#             # Проверка на уникальность slug
#             while Category.objects.filter(slug=slug).exists():
#                 slug = f"{base_slug}-{counter}"
#                 counter += 1
#
#             self.slug = slug  # Устанавливаем уникальный slug
#         super().save(*args, **kwargs)  # Вызываем метод родительского класса
# class Subcategory(models.Model):
#     """
#     Модель для подкатегорий товаров.
#     """
#     name = models.CharField(max_length=100, verbose_name='Название подкатегории')
#     description = models.TextField(blank=True, verbose_name='Описание подкатегории')
#     category = models.ForeignKey(Category, related_name='subcategories', on_delete=models.CASCADE, verbose_name='Категория')
#     tags = models.ManyToManyField(Tag, related_name='subcategories', blank=True, verbose_name='Хэштеги')
#     image = models.ImageField(upload_to='sub_categories/images/%Y/%m/%d/', verbose_name='Изображение', blank=True, null=True)
#     slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug')
#     filter = models.ForeignKey(CatalogFilter, on_delete=models.CASCADE, verbose_name='Фильтр', blank=True, null=True)
#     class Meta:
#         verbose_name = '2. Подкатегория'
#         verbose_name_plural = '2. Подкатегории'
#         ordering = ['name']  # Сортировка по имени подкатегории
#     def __str__(self):
#         return self.name
#
#     def save(self, *args, **kwargs):
#         # Автоматически заполняем slug на основе name
#         if not self.slug:
#             base_slug = slugify(self.name)
#             slug = base_slug
#             counter = 1
#
#             # Проверка на уникальность slug
#             while Subcategory.objects.filter(slug=slug).exists():
#                 slug = f"{base_slug}-{counter}"
#                 counter += 1
#
#             self.slug = slug  # Устанавливаем уникальный slug
#         super().save(*args, **kwargs)  # Вызываем метод родительского класса
#
# # class CatalogFilter(models.Model):
# #     # catalog = models.ForeignKey(Category, on_delete=models.CASCADE, blank=True, null=True, verbose_name='Фильтр для категории')
# #     # sub_category = models.ForeignKey(Subcategory, on_delete=models.CASCADE, blank=True, null=True, verbose_name='Фильтр для подкатегории')
# #     # specifications = models.ManyToManyField(DynamicParameter, related_name='specifications')
# #     name = models.CharField(max_length=249)
# #     def __str__(self):
# #         return 'Фильтр'
# #
# #
# #
# #     class Meta:
# #         verbose_name = 'Фильтр'
# #         verbose_name_plural = 'Фильтры'