from django.core.exceptions import ValidationError
from django_ckeditor_5.fields import CKEditor5Field
from django.db import models
from django.utils.text import slugify
from django.utils import timezone

from users.models import CustomUser


class Category(models.Model):
    """
    Модель для категорий товаров.
    """
    name = models.CharField(max_length=100, unique=True, verbose_name='Название категории')
    description = models.TextField(blank=True, verbose_name='Описание категории')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')
    tags = models.ManyToManyField('Tag', related_name='categories', blank=True, null=True, verbose_name='Хэштеги')
    image = models.ImageField(upload_to='categories/images/%Y/%m/%d/', verbose_name='Изображение', blank=True, null=True)
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug')
    filter = models.ForeignKey('CatalogFilter', on_delete=models.CASCADE, verbose_name='Фильтр', blank=True, null=True)
    in_navigation = models.BooleanField(default=True, verbose_name='Отображать в навигации сайта')

    position = models.PositiveIntegerField(default=0, verbose_name='Позиция сортировки')
    seo_tags = models.CharField(max_length=255, blank=True, null=True)
    seo_description = models.CharField(max_length=255, blank=True, null=True)
    seo_keywords = models.CharField(max_length=255, blank=True, null=True)
    seo_title = models.CharField(max_length=255, blank=True, null=True)
    alt_image = models.CharField(max_length=255, blank=True, null=True)
    title_image = models.CharField(max_length=255, blank=True, null=True)
    meta_robots = models.BooleanField(default=False, blank=True, null=True)
    
    class Meta:
        verbose_name = '1. Категория'
        verbose_name_plural = '1. Категории'
        ordering = ['position']  # Сортировка по имени категории
    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # Автоматически заполняем slug на основе name
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1

            # Проверка на уникальность slug
            while Category.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1

            self.slug = slug  # Устанавливаем уникальный slug

        # Если позиция не указана, устанавливаем максимальную + 1
        if not self.position:
            max_position = Category.objects.aggregate(models.Max('position'))['position__max'] or 0
            self.position = max_position + 1

        super().save(*args, **kwargs)  # Вызываем метод родительского класса
class Subcategory(models.Model):
    """
    Модель для подкатегорий товаров.
    """
    name = models.CharField(max_length=100, null=True,  verbose_name='Название подкатегории')
    description = models.TextField(blank=True, null=True,  verbose_name='Описание подкатегории')
    category = models.ForeignKey(Category, related_name='subcategories', blank=True, null=True, on_delete=models.CASCADE, verbose_name='Категория')
    tags = models.ManyToManyField('Tag', related_name='subcategories', blank=True, null=True, verbose_name='Хэштеги')
    image = models.ImageField(upload_to='sub_categories/images/%Y/%m/%d/', verbose_name='Изображение', blank=True, null=True)
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug')
    filter = models.ForeignKey('CatalogFilter', on_delete=models.CASCADE, verbose_name='Фильтр', blank=True, null=True)

    position = models.PositiveIntegerField(default=0, verbose_name='Позиция сортировки')

    seo_tags = models.CharField(max_length=255, blank=True, null=True)
    seo_description = models.CharField(max_length=255, blank=True, null=True)
    seo_keywords = models.CharField(max_length=255, blank=True, null=True)
    seo_title = models.CharField(max_length=255, blank=True, null=True)
    alt_image = models.CharField(max_length=255, blank=True, null=True)
    title_image = models.CharField(max_length=255, blank=True, null=True)
    meta_robots = models.BooleanField(default=False, blank=True, null=True)
    in_navigation = models.BooleanField(default=True, verbose_name='Отображать в навигации сайта')
    class Meta:
        verbose_name = '2. Подкатегория'
        verbose_name_plural = '2. Подкатегории'
        ordering = ['position']
    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # Автоматически заполняем slug на основе name
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1

            # Проверка на уникальность slug
            while Subcategory.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1

            self.slug = slug  # Устанавливаем уникальный slug

        # Если позиция не указана, устанавливаем максимальную + 1
        if not self.position:
            max_position = Subcategory.objects.aggregate(models.Max('position'))['position__max'] or 0
            self.position = max_position + 1


        super().save(*args, **kwargs)  # Вызываем метод родительского класса
class Subsubcategory(models.Model):
    """
    Модель для подкатегорий товаров.
    """
    name = models.CharField(max_length=100, null=True,  verbose_name='Название подкатегории')
    description = models.TextField(blank=True, null=True,  verbose_name='Описание подкатегории')
    subcategory = models.ForeignKey(Subcategory, related_name='sub_subcategories', blank=True, null=True, on_delete=models.CASCADE, verbose_name='Категория подкатегории')
    tags = models.ManyToManyField('Tag', related_name='sub_subcategories', blank=True, null=True, verbose_name='Хэштеги')
    image = models.ImageField(upload_to='sub_categories/images/%Y/%m/%d/', verbose_name='Изображение', blank=True, null=True)
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug')
    filter = models.ForeignKey('CatalogFilter', on_delete=models.CASCADE, verbose_name='Фильтр', blank=True, null=True)



    position = models.PositiveIntegerField(default=0, verbose_name='Позиция сортировки')

    seo_tags = models.CharField(max_length=255, blank=True, null=True)
    seo_description = models.CharField(max_length=255, blank=True, null=True)
    seo_keywords = models.CharField(max_length=255, blank=True, null=True)
    seo_title = models.CharField(max_length=255, blank=True, null=True)
    alt_image = models.CharField(max_length=255, blank=True, null=True)
    title_image = models.CharField(max_length=255, blank=True, null=True)
    meta_robots = models.BooleanField(default=False, blank=True, null=True)

    class Meta:
        verbose_name = '2. Подкатегория'
        verbose_name_plural = '2. Подкатегории'
        ordering = ['position']
    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # Автоматически заполняем slug на основе name
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1

            # Проверка на уникальность slug
            while Subsubcategory.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1

            self.slug = slug  # Устанавливаем уникальный slug

        # Если позиция не указана, устанавливаем максимальную + 1
        if not self.position:
            max_position = Subsubcategory.objects.aggregate(models.Max('position'))['position__max'] or 0
            self.position = max_position + 1


        super().save(*args, **kwargs)  # Вызываем метод родительского класса
class PromoCode(models.Model):
    code = models.CharField(
        max_length=255,
        unique=True,
        verbose_name="Промокод"
    )
    valid_from = models.DateTimeField(
        verbose_name="Действителен с",
        null=True, blank=True
    )
    valid_to = models.DateTimeField(
        verbose_name="Действителен до",
        null=True, blank=True
    )
    discount = models.IntegerField(
        default=0,
        verbose_name="Скидка в %"
    )

    activation_count = models.BooleanField(default=False)
    activation_count_number = models.IntegerField(default=0, blank=True, null=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.code

    class Meta:
        verbose_name = "Промокод"
        verbose_name_plural = "Промокоды"

    def is_valid(self):
        now = timezone.now()
        return self.valid_from <= now <= self.valid_to
class Manufacturer(models.Model):
    name = models.CharField(max_length=200, blank=True, null=True)
    image = models.ImageField(upload_to='manufacturers/images/%Y/%m/%d/', verbose_name='Изображение', blank=True, null=True)
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug', blank=False, null=False)
    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'Производитель'
        verbose_name_plural = 'Производители'

    def save(self, *args, **kwargs):
        # Автоматически заполняем slug на основе name
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1

            # Проверка на уникальность slug
            while Manufacturer.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1

            self.slug = slug
        super().save(*args, **kwargs)
class Brand(models.Model):
    name = models.CharField(max_length=200, blank=True, null=True)
    image = models.ImageField(upload_to='brands/images/%Y/%m/%d/', verbose_name='Изображение', blank=True, null=True)
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug', blank=False, null=False)
    def __str__(self):
        return self.name

    class Meta:
        verbose_name = '9. Бренд'
        verbose_name_plural = '9. Бренды'

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)

        # Проверка уникальности перед сохранением
        if Brand.objects.filter(slug=self.slug).exclude(id=self.id).exists():
            raise ValidationError("Бренд с таким slug уже существует")

        super().save(*args, **kwargs)
class ProductTemplate(models.Model):
    name = models.CharField(max_length=100, verbose_name='Название шаблона')
    dynamic_parameters = models.ForeignKey('DynamicAttribute', blank=True, null=True, verbose_name='Связывающий атрибут', on_delete=models.CASCADE)
    # category = models.ForeignKey(Category, related_name='templates', on_delete=models.CASCADE, verbose_name='Категория', blank=True, null=True)
    article = models.CharField(max_length=249, unique=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = '3. Группа товаров'
        verbose_name_plural = '3. Группы товаров'


class ProductGroup(models.Model):
    name = models.CharField(max_length=100, verbose_name='Название группы')
    # dynamic_attribute = models.ForeignKey('DynamicParameter', blank=True, null=True, verbose_name='Связывающий атрибут', on_delete=models.CASCADE)
    # dynamic_attribute = models.ManyToManyField('DynamicParameter', blank=True, null=True, verbose_name='Связывающий атрибут', related_name="group") #, on_delete=models.CASCADE
    products = models.ManyToManyField('Product',blank=True, verbose_name='Товар группы', related_name="groups")
    # category = models.ForeignKey(Category, related_name='templates', on_delete=models.CASCADE, verbose_name='Категория', blank=True, null=True)
    article = models.CharField(max_length=249, unique=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = '3. Группа товаров'
        verbose_name_plural = '3. Группы товаров'

class GroupAttribute(models.Model):
    group = models.ForeignKey(ProductGroup, related_name="group_attributes", blank=True, null=True, on_delete=models.CASCADE)
    dynamic_parameter = models.ForeignKey('DynamicParameter', on_delete=models.CASCADE, verbose_name='Характеристика', related_name="attributes")
    value = models.CharField(max_length=200, verbose_name='Параметры', blank=True, null=True)
    type = models.ForeignKey('DynemicParametrType', verbose_name='Значение', blank=True, null=True, on_delete=models.CASCADE)
    image = models.ImageField(upload_to="products/groups/attributes/%Y/%m/%d/", blank=True, null=True)
    def __str__(self):
        return f"{self.group.name}"
    class Meta:
        verbose_name = 'Атрибут группы'
        verbose_name_plural = 'Атрибуты групп'

class Product(models.Model):
    image = models.ImageField(upload_to='products/%Y/%m/%d/', verbose_name='Изображение', blank=True, null=True)
    name = models.CharField(max_length=200, unique=False, verbose_name='Название продукта')
    article = models.CharField(max_length=200, unique=True, verbose_name='Артикул')
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug', blank=False, null=False)
    # common_parameter = models.CharField(max_length=100, blank=True, null=True, verbose_name='Что-то общее')  # Общий параметр
    category = models.ManyToManyField(to=Category, related_name='products', verbose_name='Категория', blank=True, null=True)
    subcategory = models.ManyToManyField(to=Subcategory, related_name='products', verbose_name='Подкатегория', blank=True, null=True)
    sub_subcategory = models.ForeignKey(to=Subsubcategory, blank=True, null=True,  related_name='subsubproducts', verbose_name='Подкатегория подкатегории', on_delete=models.CASCADE)
    manufacturer = models.ForeignKey(Manufacturer, blank=True, null=True, on_delete=models.CASCADE, verbose_name='Производитель')
    brand = models.ForeignKey(Brand, on_delete=models.CASCADE, verbose_name='Бренд', blank=True, null=True)
    tags = models.ManyToManyField('Tag', verbose_name='Теги', blank=True, null=True)
    hit = models.BooleanField(default=False, blank=True, null=True, verbose_name='Хит')
    sale = models.BooleanField(default=False, blank=True, null=True, verbose_name='Распродажа')
    # attributes = models.ManyToManyField(AttributeValue, related_name='products', blank=True, verbose_name='Характеристики')
    PI = 'PI'
    BO = 'BO'
    PA = 'PA'
    PL = 'PL'
    RN = 'RN'
    LT = 'LT'
    BL = 'BL'

    PRODUCT_TYPE = [
        (PI, 'Штука'),
        (BO, 'Упаковка'),
        (PA, 'Паллет'),
        (PL, 'Поддон'),
        (RN, 'Рулон'),
        (LT, 'Лист'),
        (BL, 'Баллон')
    ]

    description = CKEditor5Field(verbose_name='Описание', blank=True, null=True)

    seo_tags = models.CharField(max_length=255, blank=True, null=True)
    seo_description = models.CharField(max_length=255, blank=True, null=True)
    seo_keywords = models.CharField(max_length=255, blank=True, null=True)
    seo_title = models.CharField(max_length=255, blank=True, null=True)
    alt_image = models.CharField(max_length=255, blank=True, null=True)
    title_image = models.CharField(max_length=255, blank=True, null=True)
    meta_robots = models.BooleanField(default=False, blank=True, null=True)


    price_m2 = models.IntegerField(default=0, verbose_name='Цена м2.', blank=True, null=True)
    price_m3 = models.IntegerField(default=0, verbose_name='Цена м3', blank=True, null=True)
    price_kg = models.IntegerField(default=0, verbose_name='Цена кг', blank=True, null=True)
    price_li = models.IntegerField(default=0, verbose_name='Цена ли', blank=True, null=True)
    # template = models.ForeignKey(to=ProductTemplate, on_delete=models.CASCADE, verbose_name='Группа товаров', blank=True, null=True)
    # group = models.ForeignKey(to=ProductGroup, on_delete=models.CASCADE, verbose_name='Группа товаров', blank=True, null=True)
    product_count = models.IntegerField(default=1, verbose_name='Количество')
    price = models.IntegerField(default=0, verbose_name='Цена шт.', db_index=True)
    discount = models.IntegerField(default=0, blank=True, null=True, verbose_name='Скидка в процентах, %')
    type = models.CharField(max_length=2, choices=PRODUCT_TYPE, default=BO, verbose_name='Тип продукта')
    price_on_request = models.BooleanField(default=False)
    content = models.JSONField(blank=True, null=True)
    recommended_products = models.ManyToManyField(
        'self',
        blank=True,
        symmetrical=False,
        related_name='recommended_for'
    )
    # characteristic = models.ForeignKey('ProductCaracteristic', blank=True, null=True, verbose_name='Основная характеристика', on_delete=models.CASCADE)
    def __str__(self):
        return f"{self.article} - {self.name}"

    class Meta:
        verbose_name = '8. Товар'
        verbose_name_plural = '8. Товары'

    def save(self, *args, **kwargs):
        # Автоматически заполняем slug на основе name
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1

            # Проверка на уникальность slug
            while Product.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1

            self.slug = slug  # Устанавливаем уникальный slug
        super().save(*args, **kwargs)  # Вызываем метод родительского класса

class ProductPrices(models.Model):
    price_names = [
        ('м2', 'м2'),
        ('м3', 'м3'),
        ('л', 'л'),
        ('кг', 'кг'),
    ]
    name = models.CharField(max_length=200, choices=price_names, default='м2')
    price = models.IntegerField(default=0)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, blank=True, null=True, related_name='prices')

    def __str__(self):
        return self.name

class ProductImage(models.Model):
    product = models.ForeignKey(Product, related_name='images', on_delete=models.CASCADE, verbose_name='Продукт')
    image = models.ImageField(upload_to='products/images/%Y/%m/%d/', verbose_name='Изображение')

    def __str__(self):
        return f"Изображение для {self.product.name}"

    class Meta:
        verbose_name = 'Изображение продукта'
        verbose_name_plural = 'Изображения продуктов'

class ProductDocument(models.Model):
    name = models.CharField(max_length=249, blank=True, null=True)
    product = models.ForeignKey('Product', related_name='documents', on_delete=models.CASCADE, verbose_name='Продукт')
    file = models.FileField(upload_to='products/documents/%Y/%m/%d/', verbose_name='Документ')

    def __str__(self):
        return f"Документ для {self.product.name}"

    class Meta:
        verbose_name = 'Документ продукта'
        verbose_name_plural = 'Документы продуктов'
# Аналог BoothPropertyValue
class ProductDynamicParameterValue(models.Model):
    product = models.ForeignKey(Product, related_name='dynamic_parameter_values', on_delete=models.CASCADE, verbose_name='Продукт')
    dynamic_parameter = models.ForeignKey('DynamicParameter', on_delete=models.CASCADE, verbose_name='Характеристика')
    value = models.CharField(max_length=200, verbose_name='Параметры', blank=True, null=True)
    type = models.ForeignKey('DynemicParametrType', verbose_name='Значение', blank=True, null=True, on_delete=models.CASCADE)
    position = models.PositiveIntegerField(default=0, verbose_name='Позиция сортировки')
    def __str__(self):
        return f"{self.dynamic_parameter.name}: {self.product.name}"
    class Meta:
        verbose_name = 'Характеристика'
        verbose_name_plural = 'Характеристики'
        ordering = ['position']

    def save(self, *args, **kwargs):
        # Если позиция не указана, устанавливаем максимальную + 1
        if not self.position:
            max_position = ProductDynamicParameterValue.objects.aggregate(models.Max('position'))['position__max'] or 0
            self.position = max_position + 1

        super().save(*args, **kwargs)  # Вызываем метод родительского класса

class ProductCaracteristic(models.Model):
    product = models.ForeignKey(Product, related_name='product_caracteristic', on_delete=models.CASCADE, verbose_name='Продукт', blank=True, null=True)
    dynamic_parameter = models.ForeignKey('DynamicParameter', on_delete=models.CASCADE, verbose_name='Характеристика', blank=True, null=True)
    value = models.CharField(max_length=200, verbose_name='Параметры', null=True, blank=True)
    type = models.ForeignKey('DynemicParametrType', verbose_name='Значение', blank=True, null=True, on_delete=models.CASCADE)
    def __str__(self):
        return f"{self.dynamic_parameter.name}"
    class Meta:
        verbose_name = 'Характеристика'
        verbose_name_plural = 'Характеристики'
class Tag(models.Model):
    """
    Модель для хэштегов.
    """
    name = models.CharField(max_length=50, unique=True, verbose_name='Название хэштега')
    image = models.ImageField(upload_to='tegs/images/%Y/%m/%d/', verbose_name='Изображение', blank=True, null=True)
    class Meta:
        verbose_name = '4. Хэштег'
        verbose_name_plural = '4. Хэштеги'
        ordering = ['name']  # Сортировка по имени хэштега
    def __str__(self):
        return self.name
class CatalogFilter(models.Model):
    # catalog = models.ForeignKey(Category, on_delete=models.CASCADE, blank=True, null=True, verbose_name='Фильтр для категории')
    # sub_category = models.ForeignKey(Subcategory, on_delete=models.CASCADE, blank=True, null=True, verbose_name='Фильтр для подкатегории')
    specifications = models.ManyToManyField('DynamicParameter', related_name='specifications', verbose_name='Параметры фильтра')
    name = models.CharField(max_length=249, verbose_name='Название фильтра')
    manufacturer = models.ManyToManyField(Manufacturer, related_name='manufacturers', verbose_name='Производители')
    brand = models.ManyToManyField(Brand, related_name='brands', verbose_name='Бренды',)

    def __str__(self):
        return 'Фильтр'

    class Meta:
        verbose_name = '7. Фильтр'
        verbose_name_plural = '7. Фильтры'
class DynemicParametrType(models.Model):
    name = models.CharField(max_length=249, verbose_name='Единица измерения', unique=True)
    type = models.ManyToManyField('DynamicParameter', verbose_name='Тип характеристики', related_name='parametrs')

    class Meta:
        verbose_name = 'Единица измерения'
        verbose_name_plural = 'Единицы измерения'
    def __str__(self):
        return self.name


    def clean(self):
        # Приводим имя к нижнему регистру
        name_lower = self.name.lower()
        # Проверяем, существует ли уже объект с таким именем (независимо от регистра)
        if DynemicParametrType.objects.exclude(pk=self.pk).filter(name__iexact=name_lower).exists():
            raise ValidationError({'name': 'Это название характеристики уже существует.'})
    def save(self, *args, **kwargs):
        # Приводим имя к нижнему регистру перед сохранением
        # self.name = self.name.lower()
        self.name = self.name
        super().save(*args, **kwargs)

class CharacteristicGroup(models.Model):
    """Группа строк в таблице сравнения: «Общие параметры», «Заводские данные»."""

    name = models.CharField(max_length=150, verbose_name='Название')
    position = models.PositiveIntegerField(default=0, verbose_name='Порядок')

    class Meta:
        ordering = ['position', 'id']
        verbose_name = 'Группа характеристик'
        verbose_name_plural = 'Группы характеристик'

    def __str__(self):
        return self.name


# Аналог BoothProperty
class DynamicParameter(models.Model):
    COMPARE_NONE = 'none'
    COMPARE_HIGHER = 'higher'
    COMPARE_LOWER = 'lower'
    COMPARE_DIRECTION = [
        (COMPARE_NONE, 'Не сравнивать'),
        (COMPARE_HIGHER, 'Больше лучше'),
        (COMPARE_LOWER, 'Меньше лучше'),
    ]

    name = models.CharField(max_length=100, verbose_name='Название характеристики', unique=True)
    param_type = models.CharField(max_length=10, choices=[('checkbox', 'Чекбокс'), ('text', 'Текст')])
    group = models.ForeignKey(
        'CharacteristicGroup',
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='parameters',
        verbose_name='Группа в сравнении',
    )
    position = models.PositiveIntegerField(default=0, verbose_name='Порядок в сравнении')
    show_in_compare = models.BooleanField(default=True, verbose_name='Показывать в сравнении')
    compare_direction = models.CharField(
        max_length=10,
        choices=COMPARE_DIRECTION,
        default=COMPARE_NONE,
        verbose_name='Правило сравнения',
    )
    def clean(self):
        # Приводим имя к нижнему регистру
        name_lower = self.name.lower()
        # Проверяем, существует ли уже объект с таким именем (независимо от регистра)
        if DynamicParameter.objects.exclude(pk=self.pk).filter(name__iexact=name_lower).exists():
            raise ValidationError({'name': 'Это название характеристики уже существует.'})
    def save(self, *args, **kwargs):
        # Приводим имя к нижнему регистру перед сохранением
        # self.name = self.name.lower()
        self.name = self.name
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name
    class Meta:
        verbose_name = '4. Характеристика'
        verbose_name_plural = '4. Характеристики'
class DynamicAttribute(models.Model):
    name = models.CharField(max_length=100, verbose_name='Название атрибута', unique=True)

    def clean(self):
        # Приводим имя к нижнему регистру
        name_lower = self.name.lower()
        # Проверяем, существует ли уже объект с таким именем (независимо от регистра)
        if DynamicAttribute.objects.exclude(pk=self.pk).filter(name__iexact=name_lower).exists():
            raise ValidationError({'name': 'Это название атрибута уже существует.'})
    def save(self, *args, **kwargs):
        # Приводим имя к нижнему регистру перед сохранением
        # self.name = self.name.lower()
        self.name = self.name
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name
    class Meta:
        verbose_name = '5. Атрибут'
        verbose_name_plural = '5. Атрибуты'
class TemplateDynamicParameterValue(models.Model):
    template = models.ForeignKey(ProductTemplate, related_name='template_dynamic_parameter_values', on_delete=models.CASCADE, verbose_name='Шаблон')
    dynamic_parameter = models.ForeignKey('DynamicParameter', on_delete=models.CASCADE, verbose_name='Характеристика')
    value = models.CharField(max_length=200, verbose_name='Значение')
    def __str__(self):
        return f"{self.dynamic_parameter.name}: {self.value}"
    class Meta:
        verbose_name = 'Характеристика'
        verbose_name_plural = 'Характеристики'
class ProductDynamicAttributeValue(models.Model):
    product = models.ForeignKey(Product, related_name='dynemic_attribute_values', on_delete=models.CASCADE, verbose_name='Продукт')
    image = models.ImageField(upload_to='products/attributes/%Y/%m/%d/', blank=True, null=True, verbose_name='Изображение')
    dynamic_attribute = models.ForeignKey(to='DynamicParameter', blank=True, null=True, on_delete=models.CASCADE, verbose_name='Атрибут')
    dynamic_parameter = models.ForeignKey(to='DynemicParametrType', blank=True, null=True, on_delete=models.CASCADE, verbose_name='Параметр')
    # value = models.CharField(max_length=200, verbose_name='Значение')
    def __str__(self):
        return f"{self.dynamic_attribute}: {self.product.name}"
    class Meta:
        verbose_name = 'Атрибут'
        verbose_name_plural = 'Атрибуты'
class Document(models.Model):
    name = models.CharField(max_length=249)
    brand = models.ForeignKey(Brand, blank=True, null=True, on_delete=models.CASCADE, related_name="documents")
    document = models.FileField(upload_to="documents/%Y/%m/%d/", blank=True, null=True)
    category = models.ForeignKey(Category, blank=True, null=True, on_delete=models.CASCADE)

    def __str__(self):
        # return self.document.name
        return self.name

    class Meta:
        verbose_name = 'Документ'
        verbose_name_plural = 'Документы'
class ViewedProduct(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    viewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-viewed_at']


class FavoriteList(models.Model):
    """Пользовательский список покупок внутри избранного."""

    user = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='favorite_lists',
        verbose_name='Пользователь',
    )
    name = models.CharField(max_length=120, verbose_name='Название списка')
    sort_order = models.PositiveIntegerField(default=0, verbose_name='Порядок')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создан')

    class Meta:
        ordering = ['sort_order', 'created_at']
        verbose_name = 'Список избранного'
        verbose_name_plural = 'Списки избранного'

    def __str__(self):
        return self.name


class FavoriteProduct(models.Model):
    """Товар в избранном пользователя (не более одной записи на пару user + product)."""

    user = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='favorite_entries',
        verbose_name='Пользователь',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='favorite_entries',
        verbose_name='Товар',
    )
    list = models.ForeignKey(
        FavoriteList,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='items',
        verbose_name='Список',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Добавлено')

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Избранный товар'
        verbose_name_plural = 'Избранные товары'
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'product'],
                name='products_favoriteproduct_unique_user_product',
            ),
        ]

    def __str__(self):
        return f'{self.user_id} → {self.product_id}'


class CompareItem(models.Model):
    """Текущий список сравнения авторизованного пользователя. Одна запись на товар."""

    user = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='compare_items',
        verbose_name='Пользователь',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='compare_items',
        verbose_name='Товар',
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name='compare_items',
        verbose_name='Категория',
    )
    position = models.PositiveIntegerField(default=0, verbose_name='Порядок')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Добавлено')

    class Meta:
        ordering = ['position', 'id']
        verbose_name = 'Товар в сравнении'
        verbose_name_plural = 'Сравнение товаров'
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'product'],
                name='products_compareitem_unique_user_product',
            ),
        ]

    def __str__(self):
        return f'{self.user_id} → {self.product_id}'


class BoothGroup(models.Model):
    name = models.CharField(max_length=100, verbose_name='Название группы')
    # dynamic_attribute = models.ForeignKey('DynamicParameter', blank=True, null=True, verbose_name='Связывающий атрибут', on_delete=models.CASCADE)
    # dynamic_attribute = models.ManyToManyField('DynamicParameter', blank=True, null=True, verbose_name='Связывающий атрибут', related_name="group") #, on_delete=models.CASCADE
    booths = models.ManyToManyField('Booth',blank=True, verbose_name='Товар группы', related_name="variant_groups")
    # category = models.ForeignKey(Category, related_name='templates', on_delete=models.CASCADE, verbose_name='Категория', blank=True, null=True)
    article = models.CharField(max_length=249, unique=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = '3. Группа товаров'
        verbose_name_plural = '3. Группы товаров'

class BoothDocument(models.Model):
    name = models.CharField(max_length=249, blank=True, null=True)
    booth = models.ForeignKey('Booth', related_name='documents', on_delete=models.CASCADE, verbose_name='Продукт')
    file = models.FileField(upload_to='booths/documents/%Y/%m/%d/', verbose_name='Документ')

    def __str__(self):
        return f"Документ для {self.product.name}"

    class Meta:
        verbose_name = 'Документ продукта'
        verbose_name_plural = 'Документы продуктов'
class BoothCategory(models.Model):
    name = models.CharField(max_length=255)
    image = models.ImageField(upload_to='booths/category/', blank=True, null=True)
    in_navigation = models.BooleanField(default=True, verbose_name='Отображать в навигации сайта')
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug')
    position = models.PositiveIntegerField(default=0, verbose_name='Позиция сортировки')
    description = models.TextField(blank=True, verbose_name='Описание категории')
    tags = models.ManyToManyField('Tag', related_name='booth_categories', blank=True, null=True, verbose_name='Хэштеги')
    seo_tags = models.CharField(max_length=255, blank=True, null=True)
    seo_description = models.CharField(max_length=255, blank=True, null=True)
    seo_keywords = models.CharField(max_length=255, blank=True, null=True)
    seo_title = models.CharField(max_length=255, blank=True, null=True)
    alt_image = models.CharField(max_length=255, blank=True, null=True)
    title_image = models.CharField(max_length=255, blank=True, null=True)
    meta_robots = models.BooleanField(default=False, blank=True, null=True)
    in_navigation = models.BooleanField(default=True, verbose_name='Отображать в навигации сайта')

    def save(self, *args, **kwargs):
        # Автоматически заполняем slug на основе name
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1

            # Проверка на уникальность slug
            while BoothCategory.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1

            self.slug = slug  # Устанавливаем уникальный slug

        # Если позиция не указана, устанавливаем максимальную + 1
        if not self.position:
            max_position = BoothCategory.objects.aggregate(models.Max('position'))['position__max'] or 0
            self.position = max_position + 1

        super().save(*args, **kwargs)  # Вызываем метод родительского класса

class BoothSubcategory(models.Model):
    name = models.CharField(max_length=255)
    image = models.ImageField(upload_to='booths/subcategory/', blank=True, null=True)
    position = models.PositiveIntegerField(default=0, verbose_name='Позиция сортировки')
    description = models.TextField(blank=True, null=True,  verbose_name='Описание подкатегории')
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug')
    tags = models.ManyToManyField('Tag', related_name='booth_subcategories', blank=True, null=True, verbose_name='Хэштеги')
    seo_tags = models.CharField(max_length=255, blank=True, null=True)
    seo_description = models.CharField(max_length=255, blank=True, null=True)
    seo_keywords = models.CharField(max_length=255, blank=True, null=True)
    seo_title = models.CharField(max_length=255, blank=True, null=True)
    alt_image = models.CharField(max_length=255, blank=True, null=True)
    title_image = models.CharField(max_length=255, blank=True, null=True)
    meta_robots = models.BooleanField(default=False, blank=True, null=True)
    in_navigation = models.BooleanField(default=True, verbose_name='Отображать в навигации сайта')
    def save(self, *args, **kwargs):
        # Автоматически заполняем slug на основе name
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1

            # Проверка на уникальность slug
            while BoothSubcategory.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1

            self.slug = slug  # Устанавливаем уникальный slug

        # Если позиция не указана, устанавливаем максимальную + 1
        if not self.position:
            max_position = BoothSubcategory.objects.aggregate(models.Max('position'))['position__max'] or 0
            self.position = max_position + 1


        super().save(*args, **kwargs)  # Вызываем метод родительского класса


class Booth(models.Model):
    name = models.CharField(max_length=255, blank=True, null=True)
    article = models.CharField(max_length=200, unique=True, verbose_name='Артикул', blank=True, null=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    old_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    description = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to='booths/', blank=True)
    category = models.ForeignKey(BoothCategory, on_delete=models.CASCADE, blank=True, null=True, related_name='booths_category')
    subcategory = models.ForeignKey(BoothCategory, on_delete=models.CASCADE, blank=True, null=True, related_name='booths_subcategory')
    tags = models.ManyToManyField(Tag, blank=True, null=True)
    content = models.JSONField(blank=True, null=True)
    slug = models.SlugField(max_length=200, unique=True, verbose_name='Slug', blank=False, null=False)
    seo_tags = models.CharField(max_length=255, blank=True, null=True)
    seo_description = models.CharField(max_length=255, blank=True, null=True)
    seo_keywords = models.CharField(max_length=255, blank=True, null=True)
    seo_title = models.CharField(max_length=255, blank=True, null=True)
    alt_image = models.CharField(max_length=255, blank=True, null=True)
    title_image = models.CharField(max_length=255, blank=True, null=True)
    meta_robots = models.BooleanField(default=False, blank=True, null=True)
    hit = models.BooleanField(default=False, blank=True, null=True, verbose_name='Хит')
    sale = models.BooleanField(default=False, blank=True, null=True, verbose_name='Распродажа')
    discount = models.IntegerField(default=0, blank=True, null=True, verbose_name='Скидка в процентах, %')


    def __str__(self):
        return self.name


class BoothImage(models.Model):
    booth = models.ForeignKey(Booth, related_name='images', on_delete=models.CASCADE, verbose_name='Продукт')
    image = models.ImageField(upload_to='products/images/%Y/%m/%d/', verbose_name='Изображение')

    def __str__(self):
        return f"Изображение для {self.booth.name}"

    class Meta:
        verbose_name = 'Изображение продукта'
        verbose_name_plural = 'Изображения продуктов'

# Аналог DynamicAttribute
class BoothProperty(models.Model):
    name = models.CharField(max_length=100, unique=True)

    TYPE_CHOICES = [
        ('text', 'text'),
        ('text_unit', 'text_unit'),
        ('text_choice', 'text_choice'),
        ('text_choice_unit', 'text_choice_unit'),
        ('choice', 'choice'),
    ]

    type = models.CharField(max_length=16, default='text', choices=TYPE_CHOICES, blank=True, null=True)

    TYPE_FILTER = [
        ('checkbox', 'checkbox'),
        ('input', 'input')
    ]

    filter_type = models.CharField(max_length=9, default='checkbox', choices=TYPE_FILTER, blank=True, null=True)

    def __str__(self):
        return self.name


class BoothPropertyChoice(models.Model):
    name = models.CharField(max_length=249)
    value = models.CharField(max_length=100, blank=True, null=True)
    booth_property = models.ForeignKey(BoothProperty, on_delete=models.CASCADE, related_name='choices')

    def __str__(self):
        return f"{self.name} - {self.value}"
    
# Аналог ProductDynamicParameterValue
class BoothPropertyValue(models.Model):
    booth = models.ForeignKey(Booth, on_delete=models.CASCADE, related_name="properties")
    property = models.ForeignKey(BoothProperty, on_delete=models.CASCADE)
    value = models.CharField(max_length=200, blank=True, null=True)
    choice = models.CharField(max_length=200, blank=True, null=True)
    choice_type = models.BooleanField(default=False)
    position = models.PositiveIntegerField(default=0, verbose_name='Позиция сортировки')

    class Meta:
        unique_together = ("booth", "property")

    def __str__(self):
        return f"{self.property.name}: {self.value}"


    def save(self, *args, **kwargs):
        # Если позиция не указана, устанавливаем максимальную + 1
        if not self.position:
            max_position = BoothPropertyValue.objects.aggregate(models.Max('position'))['position__max'] or 0
            self.position = max_position + 1
            #
            # max_position = BoothPropertyValue.objects.aggregate(
            #     models.Max('position')
            # )['position__max'] or 0

        super().save(*args, **kwargs)  # Вызываем метод родительского класса



class ExtraOption(models.Model):
    name = models.CharField(max_length=255)

    PRICE_TYPE = [
        ('sum', 'Сумма'),
        ('percent', 'Процент'),
    ]

    price_type = models.CharField(max_length=10, choices=PRICE_TYPE, default='sum')
    price_value = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        suffix = "%" if self.price_type == 'percent' else "₽"
        return f"{self.name} ({self.price_value}{suffix})"



class BoothOptionAssignment(models.Model):
    booth = models.ForeignKey(Booth, on_delete=models.CASCADE, related_name='options')
    option = models.ForeignKey(ExtraOption, on_delete=models.CASCADE)
    position = models.PositiveIntegerField(default=0, verbose_name='Позиция сортировки')

    class Meta:
        unique_together = ('booth', 'option')

    def save(self, *args, **kwargs):
        # Если позиция не указана, устанавливаем максимальную + 1
        if not self.position:
            max_position = BoothOptionAssignment.objects.aggregate(models.Max('position'))['position__max'] or 0
            self.position = max_position + 1

        super().save(*args, **kwargs)  # Вызываем метод родительского класса

# СТАНДАРТНЫЕ ПАРАМЕТРЫ-ХАРАКТЕРИСТИКИ БЫТОВКИ (ВЕС, РАЗМЕР И ТАК ДАЛЕЕ)
class BoothDynamicParameter(models.Model):
    name = models.CharField(max_length=100, verbose_name='Название характеристики', unique=True)
    param_type = models.CharField(max_length=10, choices=[('checkbox', 'Чекбокс'), ('text', 'Текст')])
    def clean(self):
        # Приводим имя к нижнему регистру
        # name_lower = self.name.lower()
        # Проверяем, существует ли уже объект с таким именем (независимо от регистра)
        if BoothDynamicParameter.objects.exclude(pk=self.pk).filter(name__iexact=self.name).exists():
            raise ValidationError({'name': 'Это название характеристики уже существует.'})
    def save(self, *args, **kwargs):
        # Приводим имя к нижнему регистру перед сохранением
        # self.name = self.name.lower()
        self.name = self.name
        super().save(*args, **kwargs)
    def __str__(self):
        return self.name
    class Meta:
        verbose_name = '4. Характеристика'
        verbose_name_plural = '4. Характеристики'
class BoothDynamicParameterValue(models.Model):
    booth = models.ForeignKey(Booth, related_name='booth_dynamic_parameter_values', on_delete=models.CASCADE, verbose_name='Бытовка')
    dynamic_parameter = models.ForeignKey('BoothDynamicParameter', on_delete=models.CASCADE, verbose_name='Характеристика')
    value = models.CharField(max_length=200, verbose_name='Параметры', blank=True, null=True)
    type = models.ForeignKey('BoothDynamicParametrType', verbose_name='Значение', blank=True, null=True, on_delete=models.CASCADE)
    position = models.PositiveIntegerField(default=0, verbose_name='Позиция сортировки')
    def __str__(self):
        return f"{self.dynamic_parameter.name}: {self.product.name}"
    class Meta:
        verbose_name = 'Характеристика'
        verbose_name_plural = 'Характеристики'
        ordering = ['position']

    def save(self, *args, **kwargs):
        # Если позиция не указана, устанавливаем максимальную + 1
        if not self.position:
            max_position = ProductDynamicParameterValue.objects.aggregate(models.Max('position'))['position__max'] or 0
            self.position = max_position + 1

        super().save(*args, **kwargs)  # Вызываем метод родительского класса
class BoothDynamicParametrType(models.Model):
    name = models.CharField(max_length=249, verbose_name='Единица измерения', unique=True)
    type = models.ManyToManyField('BoothDynamicParameter', verbose_name='Тип характеристики', related_name='booth_parametrs')
    class Meta:
        verbose_name = 'Единица измерения'
        verbose_name_plural = 'Единицы измерения'
    def __str__(self):
        return self.name

# ДОПОЛНИТЕЛЬНЫЕ ОПЦИИ ВЛИЯЮЩИЕ НА ЦЕНУ

class AttributeChoice(models.Model):
    '''
    "Металл"
    "Металлочерепица"
    "Профлист С-8"
    "Сайдинг"
    "Белый"
    "Синий"
    "Коричневый"
    "ПИР-плита"
    "Минвата"
    "Гладкая"
    "Рифлёная"
    и т.д.
    '''
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name

class BoothDynamicAttribute(models.Model):
    '''
    Тип кровли, Толщина, Размер, Сечение, Утепление и т д
    '''
    name = models.CharField(max_length=100)
    display_order = models.PositiveIntegerField(default=0)
    param_type = models.CharField(max_length=10, choices=[('checkbox', 'Чекбокс'), ('text', 'Текст')])

    VALUE_KIND_CHOICES = [
        ('text', 'Значение'),
        # ('number', 'Число'),
        ('text_with_unit', 'Значение + единица измерения')
    ]

    value_kind = models.CharField(
        max_length=20,
        choices=VALUE_KIND_CHOICES,
        default='text'
    )

    allows_choice = models.BooleanField(default=True)  # Можно выбирать из списка
    allows_number = models.BooleanField(default=False) # Можно вводить цифры
    allows_color = models.BooleanField(default=False)  # Если нужен цвет HEX

    def __str__(self):
        return self.name
class MeasurementUnit(models.Model):
    name = models.CharField(max_length=50, unique=True)  # миллиметры
    symbol = models.CharField(max_length=10)             # мм

    def __str__(self):
        return self.symbol
class BoothDynamicAttributeType(models.Model):
    '''
    Единицы измерения атрибутов: мм, см, м2, м3, метал, черепица, сайдинг, плитка, литры, пеноплекс, эковата и т д
    '''
    name = models.CharField(max_length=249, verbose_name='Единица измерения', unique=True)
    type = models.ManyToManyField('BoothDynamicAttribute', verbose_name='Тип характеристики',
                                  related_name='booth_parametrs')

    class Meta:
        verbose_name = 'Единица измерения'
        verbose_name_plural = 'Единицы измерения'

    def __str__(self):
        return self.name

class BoothDynamicAttributeValue(models.Model):
    '''
    Глобальные варианты для всех бытовок
    '''
    attribute = models.ForeignKey(BoothDynamicAttribute, on_delete=models.CASCADE, related_name='values')
    value = models.CharField(max_length=100)
    type = models.ForeignKey('BoothDynamicAttributeType', verbose_name='Значение', blank=True, null=True, on_delete=models.CASCADE)

    TYPE_PRICE = [
        ('procent', 'Проценты'),
        ('summ', 'Сумма')
    ]
    type_price_delta = models.CharField(choices=TYPE_PRICE, max_length=10, default='summ')

    price_delta = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    unit = models.ForeignKey(MeasurementUnit, blank=True, null=True, on_delete=models.SET_NULL)

    choice = models.ForeignKey(AttributeChoice, null=True, blank=True, on_delete=models.SET_NULL)

    def __str__(self):
        return f"{self.attribute.name} — {self.value} ({self.price_delta:+}₽)"
class BoothAttributeAssignment(models.Model):
    booth = models.ForeignKey(Booth, on_delete=models.CASCADE)
    attribute = models.ForeignKey(BoothDynamicAttributeValue, on_delete=models.CASCADE)
    position = models.PositiveIntegerField(default=0, verbose_name='Позиция сортировки')

    class Meta:
        unique_together = ('booth', 'attribute')

    def __str__(self):
        return f"{self.booth.name} — {self.attribute.value}"





