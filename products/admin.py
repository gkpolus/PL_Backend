from django.contrib import admin
from django.utils.html import format_html
# Register your models here.
from django.contrib import admin

from .models import ProductTemplate, Product, Manufacturer, Brand, ProductImage, ProductDocument, \
    ProductDynamicParameterValue, PromoCode, DynamicParameter, ProductDynamicAttributeValue, \
    TemplateDynamicParameterValue, DynamicAttribute, Tag, Category, CatalogFilter, Subcategory, DynemicParametrType, \
    ProductCaracteristic, Document, ProductPrices, BoothProperty, BoothPropertyChoice, BoothPropertyValue, \
    CharacteristicGroup, CompareItem
from unfold.admin import ModelAdmin, TabularInline, StackedInline

@admin.register(ProductPrices)
class ProductPricesAdmin(ModelAdmin):
    pass

@admin.register(CatalogFilter)
class AdminCatalogFilter(ModelAdmin):
    search_fields = ('name', )
    list_display = ('name', )
    autocomplete_fields = ('specifications', 'manufacturer', 'brand')
    save_as = True
@admin.register(Tag)
class AdminTag(ModelAdmin):
    search_fields = ('id', 'name', )
    list_display = ('id', 'name', )
    save_as = True

@admin.register(Document)
class AdminDocument(ModelAdmin):
    search_fields = ('id', 'name', )

@admin.register(BoothProperty)
class BoothPropertyAdmin(ModelAdmin):
    list_display = ('id', 'name', )
    search_fields = ('id', 'name', )

@admin.register(BoothPropertyChoice)
class BoothPropertyChoiceAdmin(ModelAdmin):
    list_display = ('id', 'booth_property', 'name', )
    search_fields = ('id', 'booth_property__name', 'name', )

@admin.register(BoothPropertyValue)
class BoothPropertyValueAdmin(ModelAdmin):
    list_display = ('id', 'booth', 'booth', 'value', )
    search_fields = ('id', 'booth', 'value', )

# @admin.register(AttributeValue)
# class AttributeValueAdmin(admin.ModelAdmin):
#     list_display = ('group__name', )

# @admin.register(AttributeGroup)
# class AttributeGroupAdmin(admin.ModelAdmin):
#     list_display = ('name', )
# class AttributeValueInline(admin.TabularInline):
#     model = Product.attributes.through  # Используем промежуточную модель для ManyToMany
#     extra = 1  # Количество пустых полей для добавления
#
# class AttributeGroupAdmin(ModelAdmin):
#     inlines = [AttributeValueInline]

@admin.register(Category)
class AdminCategory(ModelAdmin):
    search_fields = ('name', 'tags')
    list_display = ('name', )
    autocomplete_fields = ('filter', 'tags')
    prepopulated_fields = {'slug': ('name', )}
    save_as = True

@admin.register(Subcategory)
class AdminSubcategory(ModelAdmin):
    search_fields = ('name', 'tags')
    list_display = ('name', )
    autocomplete_fields = ('filter', 'tags')
    prepopulated_fields = {'slug': ('name', )}
    save_as = True

class ProductDocumentInline(TabularInline):
    model = ProductDocument
    extra = 2

class ProductImageInline(TabularInline):
    model = ProductImage
    extra = 2  # Количество пустых форм для добавления новых изображений

class ProductDynamicParameterValueInline(TabularInline):
    model = ProductDynamicParameterValue
    extra = 4  # Количество пустых форм для добавления новых значений
    verbose_name = "Дополнительный параметр"
    verbose_name_plural = "Дополнительные параметры"

class ProductCaracteristicValueInline(TabularInline):
    model = ProductCaracteristic
    extra = 1  # Количество пустых форм для добавления новых значений
    verbose_name = "Дополнительный параметр"
    verbose_name_plural = "Дополнительные параметры"

class ProductDynamicAttributeValueInline(TabularInline):
    list_display = ('dynamic_attribute__name',)
    model = ProductDynamicAttributeValue
    extra = 1  # Количество пустых форм для добавления новых значений
    max_num = 1
    # autocomplete_fields = ('dynamic_attribute', )
    verbose_name = "Связывающий атрибут для группы товаров"
    verbose_name_plural = "Связывающие атрибуты для групп товаров"

class TemplateDynamicParameterValueInline(TabularInline):
    model = TemplateDynamicParameterValue
    extra = 4  # Количество пустых форм для добавления новых значений



@admin.register(DynemicParametrType)
class DynemicParametrTypeAdmin(ModelAdmin):
    list_display = ('id', 'name')
    search_fields = ('id', 'name')
@admin.register(CharacteristicGroup)
class CharacteristicGroupAdmin(ModelAdmin):
    list_display = ('name', 'position')
    list_editable = ('position',)
    search_fields = ('name',)
    ordering = ('position', 'id')


@admin.register(DynamicParameter)
class DynamicParameterAdmin(ModelAdmin):
    list_display = ('id', 'name', 'group', 'position', 'show_in_compare', 'compare_direction')
    list_editable = ('group', 'position', 'show_in_compare', 'compare_direction')
    list_filter = ('show_in_compare', 'compare_direction', 'group')
    search_fields = ('name',)


@admin.register(CompareItem)
class CompareItemAdmin(ModelAdmin):
    list_display = ('user', 'product', 'category', 'position', 'created_at')
    search_fields = ('user__phone', 'user__email', 'product__name', 'product__article', 'category__name')
    autocomplete_fields = ('user', 'product', 'category')
    list_filter = ('category',)


@admin.register(DynamicAttribute)
class DynamicAttributeAdmin(ModelAdmin):
    list_display = ('id', 'name')
    search_fields = ('name',)


@admin.register(ProductTemplate)
class ProductTemplateAdmin(ModelAdmin):
    list_display = ('id', 'name')
    search_fields = ('name',)
    # filter_horizontal = ('dynamic_parameters',)
    # inlines = [TemplateDynamicParameterValueInline]


@admin.register(PromoCode)
class PromoCode(ModelAdmin):
    list_display = ('code', 'is_active')
    search_fields = ('code', 'activation_count')
# @admin.register(ProductCaracteristic)
# class ProductCaracteristicAdmin(ModelAdmin):
#     list_display = ('dynamic_parameter', 'value', 'type')
#     autocomplete_fields = ('dynamic_parameter', 'type')  # Если вы хотите использовать автозаполнение
#     search_fields = ('dynamic_parameter__name', 'value')

class ProductCaracteristicInline(StackedInline):
    model = ProductCaracteristic
    extra = 1  # Количество пустых форм для добавления новых значений
    max_num = 2
    verbose_name = "Параметр"
    verbose_name_plural = "Основные параметры для расчёта цен"


@admin.register(Product)
class ProductAdmin(ModelAdmin):
    readonly_fields = ('price_m2', 'price_m3')
    list_display = ('id', 'thumbnail', 'article', 'name', 'brand', 'price', 'type', 'view_on_site') ## 'category', 'template',
    fieldsets = (
        ('Основная информация', {
            'fields': ('image', 'name', 'article', 'slug',),
        }),
        ('Категории товара', {
            'fields': ('category', 'subcategory', 'tags', 'brand', 'manufacturer', 'recommended_products'),
        }),
        ('Seo', {
            'fields': ('seo_title', 'seo_tags', 'seo_description', 'seo_keywords', 'alt_image', 'title_image', 'meta_robots', 'description')
        }),
        ('Цены', {
            'fields': ('type', 'price', 'discount', 'hit', 'sale') ##'template',
        }),
    )
    inlines = [ProductCaracteristicInline, ProductDynamicAttributeValueInline, ProductDynamicParameterValueInline, ProductImageInline,
               ProductDocumentInline,]
    # Определяем порядок полей с помощью fieldsets
    # fieldsets = (
    #     (None, {
    #         'fields': ('image',)  # Укажите, что это второе поле
    #     }),
    #     (None, {
    #         'fields': ('name',)  # Укажите, что это первое поле
    #     }),
    #     (None, {
    #         'fields': ('article',)  # Укажите, что это второе поле
    #     }),
    #     (None, {
    #         'fields': ('slug',)  # Укажите, что это второе поле
    #     }),
    #     (None, {
    #         'fields': ('category',)  # Укажите, что это второе поле
    #     }),
    #     (None, {
    #         'fields': ('subcategory',)  # Укажите, что это второе поле
    #     }),
    #     (None, {
    #         'fields': ('manufacturer',)  # Укажите, что это второе поле
    #     }),
    #     (None, {
    #         'fields': ('brand',)  # Укажите, что это второе поле
    #     }),
    #     (None, {
    #         'fields': ('hit',)  # Укажите, что это второе поле
    #     }),
    #     (None, {
    #         'fields': ('sale',)  # Укажите, что это второе поле
    #     }),
    #
    #     (None, {
    #         'fields': ('tags',)  # Укажите, что это второе поле
    #     }),
    #     (None, {
    #         'fields': ('description',)  # Укажите, что это второе поле
    #     }),
    #     (None, {
    #         'fields': ('description',)  # Укажите, что это второе поле
    #     }),
    #     (None, {
    #         'fields': ('description',)  # Укажите, что это второе поле
    #     }),
    #
    #
    #
    #
    #     # Добавьте другие поля по мере необходимости
    # )
    # search_fields = ('common_parameter',), 'common_parameter'
    list_filter = ('article', 'id', 'brand', 'name', 'price', 'type')
    # filter_horizontal = ('attributes',)  # Удобный интерфейс для выбора характеристикAttributeValueInline

    search_fields = ('id', 'article', 'name', 'brand__name', 'price', 'type')

    list_display_links = ('id', 'thumbnail')
    list_editable = ('name', 'price', 'article', 'brand', 'type')
    autocomplete_fields = ('category', 'subcategory', 'tags') ##'template',
    save_as = True
    prepopulated_fields = {'slug': ('name', 'article'), }


    def view_on_site(self, obj):
        # Предполагаем, что у вас есть маршрут /products/<product_id>
        url = f'http://localhost:3000/products/{obj.id}'  # Замените localhost:3000 на ваш домен
        return format_html('<a class="button" href="{}" target="_blank">Смотреть на сайте</a>', url)
    view_on_site.short_description = 'Действия'

    def thumbnail(self, obj):
        if obj.image:
            return format_html('<img src="{}" style="width: 50px; height: auto;" />', obj.image.url)
        return "Нет изображения"

    thumbnail.short_description = 'Миниатюра'  # Название столбца в админке

    def display_images(self, obj):
        images = obj.images.all()  # Предполагается, что у вас есть связь с изображениями
        if images.exists():
            return format_html(''.join(
                f'<img src="{image.image.url}" style="width: 50px; height: auto; margin-right: 5px;" />' for image in
                images
            ))
        return "Нет изображений"

    display_images.short_description = 'Изображения'  # Название поля в карточке товара


@admin.register(Manufacturer)
class ManufacturerTemplateAdmin(ModelAdmin):
    list_display = ('id', 'name')
    search_fields = ('name',)
    # filter_horizontal = ('name',)
    prepopulated_fields = {'slug': ('name',), }


class DocumentInline(TabularInline):
    model = Document
    extra = 2

@admin.register(Brand)
class BrandAdmin(ModelAdmin):
    list_display = ('id', 'name',)
    search_fields = ('name',)
    list_filter = ('name',)
    prepopulated_fields = {'slug': ('name',), }
    inlines = [DocumentInline]
# admin.site.register(DynamicParameter, DynamicParameterAdmin)
# admin.site.register(ProductTemplate, ProductTemplateAdmin)
# admin.site.register(Product, ProductAdmin)
# admin.site.register(Manufacturer)
# admin.site.register(Brand)

@admin.register(ProductDynamicAttributeValue)
class ProductDynamicAttributeValueAdmin(ModelAdmin):
    pass