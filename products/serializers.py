from rest_framework import serializers

from catalog.serializers import CategorySerializer, SubcategorySerializer, SubsubcategorySerializer
from faqs.serializers import FAQItemSerializer
from .models import Product, Brand, Manufacturer, ProductDynamicParameterValue, DynamicParameter, \
    ProductImage, DynemicParametrType, Document, PromoCode, Category, Subcategory, Tag, DynamicAttribute, ProductGroup, \
    ProductDynamicAttributeValue, Subsubcategory, ViewedProduct, FavoriteProduct, FavoriteList, ProductDocument, ProductPrices, GroupAttribute, \
    BoothCategory, BoothSubcategory, BoothImage, BoothProperty, BoothPropertyValue, ExtraOption, BoothOptionAssignment, \
    Booth, BoothPropertyChoice, BoothGroup


class DynamicAttributeSerializer(serializers.ModelSerializer):
    class Meta:
        model = DynamicAttribute
        fields = '__all__'

class DynamicParameterSerializer(serializers.ModelSerializer):
    class Meta:
        model = DynamicParameter
        fields = ['id', 'name', 'param_type']

class DynemicParametrTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = DynemicParametrType
        fields = '__all__'

class ProductDynamicParameterValueSerializer(serializers.ModelSerializer):
    dynamic_parameter = DynamicParameterSerializer()
    info = DynemicParametrTypeSerializer(read_only=True, source="type")
    class Meta:
        model = ProductDynamicParameterValue
        fields = ['dynamic_parameter', 'value', 'info']
class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = '__all__'

    def validate_document(self, value):
        """Валидация файла документа"""
        valid_extensions = ['.pdf', '.doc', '.docx', '.xls', '.xlsx', '.jpg', '.png']
        if not any(value.name.lower().endswith(ext) for ext in valid_extensions):
            raise serializers.ValidationError(
                'Неподдерживаемый формат файла. Разрешены: PDF, DOC, XLS, JPG, PNG'
            )
        return value

class BrandSerializer(serializers.ModelSerializer):
    # documents = DocumentSerializer(read_only=True, many=True)
    class Meta:
        model = Brand
        fields = '__all__'

        extra_kwargs = {
            'image': {'required': False},
            'slug': {'required': False}
        }

    def validate_slug(self, value):
        # При обновлении исключаем текущий объект из проверки
        if self.instance and Brand.objects.exclude(id=self.instance.id).filter(slug=value).exists():
            raise serializers.ValidationError("Бренд с таким slug уже существует")
        # При создании просто проверяем существование
        elif not self.instance and Brand.objects.filter(slug=value).exists():
            raise serializers.ValidationError("Бренд с таким slug уже существует")
        return value

class ManufacturerSerializer(serializers.ModelSerializer):

    class Meta:
        model = Manufacturer
        fields = '__all__'
class GroupAttributeSerializer(serializers.ModelSerializer):
    dynamic_parameter = DynamicParameterSerializer(read_only=True)
    type = DynemicParametrTypeSerializer(read_only=True)
    group = serializers.PrimaryKeyRelatedField(read_only=True)
    info = DynemicParametrTypeSerializer(read_only=True, source="type")

    class Meta:
        model = GroupAttribute
        fields = ["id", "dynamic_parameter", "value", "info", "image", "group", "type"]

class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = '__all__'
class ProductDynamicAttributeValueSerializer(serializers.ModelSerializer):
    # Используем source для указания правильного поля модели

    dynamic_parameter_info = serializers.SerializerMethodField()
    dynemic_parametr_type_info = serializers.SerializerMethodField()

    def get_dynamic_parameter_info(self, obj):
        if obj.dynamic_attribute:  # Используем dynamic_attribute из модели
            return DynamicParameterSerializer(obj.dynamic_attribute).data
        return None

    def get_dynemic_parametr_type_info(self, obj):
        if obj.dynamic_parameter:  # Используем dynamic_parameter из модели
            return DynemicParametrTypeSerializer(obj.dynamic_parameter).data
        return None

    class Meta:
        model = ProductDynamicAttributeValue
        fields = '__all__'

class ProductDocumentSerializer(serializers.ModelSerializer):
    file = serializers.SerializerMethodField()

    class Meta:
        model = ProductDocument
        fields = '__all__'

    def get_file(self, obj):
        if not obj.file:
            return None
        request = self.context.get('request')
        if request:
            from django.urls import reverse
            return request.build_absolute_uri(
                reverse('product-document-download', kwargs={'pk': obj.pk})
            )
        return obj.file.url

class ProductPricesSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductPrices
        fields = '__all__'

class ProductAttributeShortSerializer(serializers.ModelSerializer):
    dynamic_parameter = serializers.CharField(source="dynamic_parameter.name")
    info = DynemicParametrTypeSerializer(read_only=True, source="type")
    unit = serializers.SerializerMethodField()

    def get_unit(self, obj):
        if obj.type:
            return obj.type.name
        return None

    class Meta:
        model = ProductDynamicParameterValue
        fields = ["dynamic_parameter", "value", "info", "unit"]

class ProductShortSerializer(serializers.ModelSerializer):
    attributes = ProductAttributeShortSerializer(source="dynamic_parameter_values", many=True, read_only=True)

    class Meta:
        model = Product
        fields = ["id", "slug", "name", "article", "attributes", "price_on_request"]



class ProductSuperShortSerializer(serializers.ModelSerializer):
    prices = ProductPricesSerializer(read_only=True, many=True)
    recommended_products_info = serializers.SerializerMethodField()
    brand = BrandSerializer(read_only=True)
    manufacturer = ManufacturerSerializer(read_only=True)
    dynamic_parameter_values = ProductDynamicParameterValueSerializer(many=True, read_only=True)
    class Meta:
        model = Product
        # fields = ["id", "slug", "name", "article", "price", "discount", "product_count", "type", "recommended_products", "hit", "sale", "image", "price_m2", "price_m3", "price_m3", "price_kg", "price_li", "prices", "recommended_products_info"]
        fields = '__all__'
        # exclude = ['content', 'description']
    def get_recommended_products_info(self, obj):
        # Здесь SQL-запросов уже не будет, если prefetch_related("recommended_products")
        return [
            {"id": p.id, "name": p.name, "article": p.article}
            for p in obj.recommended_products.all()
        ]

class ProductFiltersSerializer(serializers.ModelSerializer):
    # 🔹 Только нужные поля
    prices = ProductPricesSerializer(read_only=True, many=True)
    # dynamic_parameter_values = ProductDynamicParameterValueSerializer(many=True, read_only=True)

    brand = BrandSerializer(read_only=True)
    manufacturer = ManufacturerSerializer(read_only=True)
    image = serializers.SerializerMethodField()
    recommended_products_info = serializers.SerializerMethodField()

    def get_image(self, obj):
        try:
            return obj.image.url if obj.image else None
        except Exception:
            return None

    def get_recommended_products_info(self, obj):
        # ⚡ Оптимизация: используем только нужные поля (values)
        return list(
            obj.recommended_products.values("id", "name", "article")
        )

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "article",
            "price",
            "prices",
            "discount",
            "hit",
            "sale",
            "brand",
            "manufacturer",
            "image",
            # "dynamic_parameter_values",
            "recommended_products_info",
            "slug",
            "price_on_request"
        ]











class ProductSerializer(serializers.ModelSerializer):
    dynamic_parameter_values = ProductDynamicParameterValueSerializer(many=True, read_only=True)
    images = ProductImageSerializer(many=True, read_only=True)

    groups = serializers.SerializerMethodField()

    def get_groups(self, obj):
        if not hasattr(obj, "groups") or obj.groups is None:
            return []
        return ProductGroupSerializer(obj.groups.all(), many=True).data

    recommended_products = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Product.objects.all(),
        required=False,
    )

    # для чтения (возвращаем подробности)
    recommended_products_info = serializers.SerializerMethodField()

    prices = ProductPricesSerializer(read_only=True, many=True)
    # image = serializers.SerializerMethodField()
    image = serializers.ImageField(
        required=False,
        allow_null=True
    )
    attributes = serializers.SerializerMethodField()
    # group = ProductGroupSerializer()

    # ... остальные поля ...

    documents = ProductDocumentSerializer(read_only=True, many=True)
    def get_attributes(self, obj):
        attributes = ProductDynamicAttributeValue.objects.filter(product=obj)
        return ProductDynamicAttributeValueSerializer(attributes, many=True).data
    def get_recommended_products_info(self, obj):
        return [
            {
                "id": p.id,
                "name": p.name,
                "article": p.article,
            }
            for p in obj.recommended_products.all()
        ]
    brand = BrandSerializer(read_only=True)
    manufacturer = ManufacturerSerializer(read_only=True)
    category = CategorySerializer(many=True, read_only=True)
    subcategory = SubcategorySerializer(many=True, read_only=True)
    sub_subcategory = SubsubcategorySerializer(read_only=True)
    # Для чтения тегов
    tags = TagSerializer(many=True, read_only=True)
    # Поля для записи (должны быть без read_only)
    brand_id = serializers.PrimaryKeyRelatedField(
        queryset=Brand.objects.all(),
        source='brand',
        write_only=True,
        required=False
    )
    manufacturer_id = serializers.PrimaryKeyRelatedField(
        queryset=Manufacturer.objects.all(),
        source='manufacturer',
        write_only=True,
        required=False
    )
    subsubcategory_id = serializers.PrimaryKeyRelatedField(
        queryset=Subsubcategory.objects.all(),
        source='sub_subcategory',
        write_only=True,
        required=False
    )
    category_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Category.objects.all(),
        source='category',
        write_only=True,
        required=False
    )
    subcategory_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Subcategory.objects.all(),
        source='subcategory',
        write_only=True,
        required=False
    )
    # Для записи тегов
    tags_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Tag.objects.all(),
        write_only=True,
        source='tags',  # Важно: указывает на поле модели
        required=False
    )

    faq = FAQItemSerializer(read_only=True, many=True)


    def get_image(self, obj):
        return obj.image.url if obj.image else None

    class Meta:
        model = Product
        fields = '__all__'
        extra_kwargs = {
            'image': {'required': False}
        }

class ProductGroupSerializer(serializers.ModelSerializer):
    # dynamic_attribute = DynamicAttributeSerializer(read_only=True)
    group_attributes = GroupAttributeSerializer(read_only=True, many=True)
    products = ProductShortSerializer(many=True, read_only=True)
    class Meta:
        model = ProductGroup
        fields = '__all__'


class ProductGroupLightSerializer(serializers.ModelSerializer):
    """Только метаданные группы — без списка товаров (для админки)."""
    class Meta:
        model = ProductGroup
        fields = ('id', 'name', 'article')


class ProductEditSerializer(ProductSerializer):
    """Сериализатор редактирования товара: groups без 100+ вложенных products."""

    def get_groups(self, obj):
        if not hasattr(obj, "groups") or obj.groups is None:
            return []
        return ProductGroupLightSerializer(obj.groups.all(), many=True).data

class SpecificationsSerializer(serializers.ModelSerializer):
    parametrs = DynemicParametrTypeSerializer(read_only=True, many=True)
    class Meta:
        model = DynamicParameter
        fields = '__all__'
class PromoCodeSerializer(serializers.ModelSerializer):
    valid_from = serializers.DateTimeField(format='%Y-%m-%d %H:%M')
    valid_to = serializers.DateTimeField(format='%Y-%m-%d %H:%M')
    class Meta:
        model = PromoCode
        fields = '__all__'
class DocumentsGroupSerializer(serializers.ModelSerializer):

    class Meta:
        model = Document
        fields = '__all__'

        extra_kwargs = {
            'document': {'required': True},
            'name': {'required': True}
        }

    def validate_document(self, value):
        """Валидация файла документа"""
        valid_extensions = ['.pdf', '.doc', '.docx', '.xls', '.xlsx', '.jpg', '.png']
        if not any(value.name.lower().endswith(ext) for ext in valid_extensions):
            raise serializers.ValidationError(
                'Неподдерживаемый формат файла. Разрешены: PDF, DOC, XLS, JPG, PNG'
            )
        return value



class ProductDetailSerializer(serializers.ModelSerializer):
    groups = serializers.SerializerMethodField()
    prices = ProductPricesSerializer(read_only=True, many=True)
    def get_groups(self, obj):
        if not hasattr(obj, "groups") or obj.groups is None:
            return []
        return ProductGroupSerializer(obj.groups.all(), many=True).data
    properties = ProductDynamicParameterValueSerializer(many=True, read_only=True)
    images = ProductImageSerializer(many=True, read_only=True)
    # options = BoothOptionAssignmentSerializer(many=True, read_only=True)
    group_navigation = serializers.SerializerMethodField()
    documents = ProductDocumentSerializer(read_only=True, many=True)
    faq = FAQItemSerializer(read_only=True, many=True)
    dynamic_parameter_values = ProductDynamicParameterValueSerializer(many=True, read_only=True)
    attributes = serializers.SerializerMethodField()
    def get_attributes(self, obj):
        attributes = ProductDynamicAttributeValue.objects.filter(product=obj)
        return ProductDynamicAttributeValueSerializer(attributes, many=True).data
    class Meta:
        model = Product
        fields = (
            'id', 'name', 'article', 'slug', 'groups', 'dynamic_parameter_values',
            'attributes', 'properties', 'faq', 'documents', 'content', 'description',
            'image', 'images', 'price', 'prices', 'discount', 'price_on_request',
            'seo_title', 'seo_description', 'group_navigation',
        )

    def get_group_navigation(self, obj):
        """
        Получает навигацию по группе
        """
        # Этот метод будет вызван только если данные не были добавлены в view
        # Лучше добавлять в view, как показано выше
        request = self.context.get('request')
        if request and hasattr(request, 'group_navigation'):
            return request.group_navigation
        return {}



class DocumentSerializer(serializers.ModelSerializer):
    brand = BrandSerializer()
    category = CategorySerializer()

    class Meta:
        model = Document
        fields = '__all__'
        extra_kwargs = {
            'document': {'required': True},
            'name': {'required': True}
        }

class ViewedProductSerializer(serializers.ModelSerializer):

    documents = ProductDocumentSerializer(read_only=True, many=True)
    class Meta:
        model = ViewedProduct
        fields = ['product', 'viewed_at']
        depth = 1  # Чтобы сразу вернулись данные продукта


class FavoriteListSerializer(serializers.ModelSerializer):
    items_count = serializers.SerializerMethodField()

    class Meta:
        model = FavoriteList
        fields = ['id', 'name', 'sort_order', 'created_at', 'items_count']
        read_only_fields = ['id', 'created_at', 'items_count']

    def get_items_count(self, obj):
        return obj.items.count()


class FavoriteProductSerializer(serializers.ModelSerializer):
    product = ProductSuperShortSerializer(read_only=True)
    list_id = serializers.PrimaryKeyRelatedField(
        source='list',
        queryset=FavoriteList.objects.none(),
        allow_null=True,
        required=False,
    )
    list_name = serializers.CharField(source='list.name', read_only=True, allow_null=True)

    class Meta:
        model = FavoriteProduct
        fields = ['id', 'product', 'list_id', 'list_name', 'created_at']
        read_only_fields = ['id', 'created_at', 'list_name']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get('request')
        if request and getattr(request, 'user', None) and request.user.is_authenticated:
            self.fields['list_id'].queryset = FavoriteList.objects.filter(user=request.user)





class BoothCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = BoothCategory
        fields = '__all__'


class BoothSubcategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = BoothSubcategory
        fields = '__all__'


class BoothImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = BoothImage
        fields = ['id', 'image']



class BoothPropertyChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = BoothPropertyChoice
        fields = ['id', 'name', 'value', 'booth_property']


class BoothPropertySerializer(serializers.ModelSerializer):
    choices = BoothPropertyChoiceSerializer(many=True, read_only=True)
    class Meta:
        model = BoothProperty
        fields = ['id', 'name', 'type', 'filter_type', 'choices']


class BoothPropertyValueSerializer(serializers.ModelSerializer):
    property = BoothPropertySerializer(read_only=True)
    property_id = serializers.PrimaryKeyRelatedField(
        queryset=BoothProperty.objects.all(),
        source='property',
        write_only=True
    )

    class Meta:
        model = BoothPropertyValue
        fields = ['id', 'property', 'property_id', 'value', 'position', 'choice_type', 'choice']



class ExtraOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExtraOption
        fields = ['id', 'name', 'price_type', 'price_value']


class BoothOptionAssignmentSerializer(serializers.ModelSerializer):
    option = ExtraOptionSerializer(read_only=True)
    option_id = serializers.PrimaryKeyRelatedField(
        queryset=ExtraOption.objects.all(),
        source='option',
        write_only=True
    )

    class Meta:
        model = BoothOptionAssignment
        fields = ['id', 'option', 'option_id', 'position']


# class BoothGroupSerializer(serializers.ModelSerializer):
#
#     class Meta:
#         model = BoothGroup
#         fields = '__all__'


class BoothSerializer(serializers.ModelSerializer):
    category = BoothCategorySerializer(read_only=True)
    subcategory = BoothSubcategorySerializer(read_only=True)

    images = BoothImageSerializer(many=True, read_only=True)
    properties = BoothPropertyValueSerializer(many=True, read_only=True)
    options = BoothOptionAssignmentSerializer(many=True, read_only=True)

    class Meta:
        model = Booth
        # fields = [
        #     'id', 'name', 'price', 'old_price', 'description', 'image',
        #     'category', 'subcategory', 'tags', 'content',
        #     'images', 'properties', 'options'
        # ]
        fields = '__all__'



# -----------------------
# Вспомогательные write-сериализаторы
# -----------------------

class BoothPropertyValueWriteSerializer(serializers.ModelSerializer):
    # Для записи принимаем property_id, но используем поле property в модели
    property_id = serializers.PrimaryKeyRelatedField(
        queryset=BoothProperty.objects.all(),
        source='property',
        write_only=True
    )

    class Meta:
        model = BoothPropertyValue
        # не включаем поле 'booth' — оно присваивается в create/update главного сериализатора
        fields = ['id', 'property_id', 'value', 'property']
        read_only_fields = ['id', 'property']
        extra_kwargs = {
            'value': {'required': True}
        }

    def to_representation(self, instance):
        # Если нужно возвращать структуру похожую на read-serializer
        return {
            'id': instance.id,
            'property': {
                'id': instance.property.id,
                'name': instance.property.name,
                'type': instance.property.type,
            },
            'value': instance.value
        }


class BoothOptionAssignmentWriteSerializer(serializers.ModelSerializer):
    option_id = serializers.PrimaryKeyRelatedField(
        queryset=ExtraOption.objects.all(),
        source='option',
        write_only=True
    )

    class Meta:
        model = BoothOptionAssignment
        fields = ['id', 'option_id', 'position', 'option']
        read_only_fields = ['id', 'option']

    def to_representation(self, instance):
        return {
            'id': instance.id,
            'option': {
                'id': instance.option.id,
                'name': instance.option.name,
                'price_type': instance.option.price_type,
                'price_value': str(instance.option.price_value),
            },
            'position': instance.position
        }


# -----------------------
# Главный write-сериализатор Booth (обновлённый)
# -----------------------

class BoothWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Booth
        fields = '__all__'






class BoothPropertySortValueSerializer(serializers.ModelSerializer):
    class Meta:
        model = BoothPropertyValue
        fields = ('property', 'value', 'choice')

    def to_representation(self, instance):
        return {instance.property.name: instance.value or instance.choice}

# Сериализатор товара внутри группы
class BoothInGroupSerializer(serializers.ModelSerializer):
    properties = BoothPropertySortValueSerializer(many=True, read_only=True)

    class Meta:
        model = Booth
        fields = ('id', 'name', 'slug', 'properties')

# Сериализатор группы с товарами
class BoothGroupSerializer(serializers.ModelSerializer):
    booths = BoothInGroupSerializer(many=True, read_only=True)

    class Meta:
        model = BoothGroup
        fields = ('id', 'article', 'name', 'booths')

# Сериализатор карточки товара с группой
class BoothDetailSerializer(serializers.ModelSerializer):
    group = BoothGroupSerializer(source='variant_groups', many=True, read_only=True)
    properties = BoothPropertySortValueSerializer(many=True, read_only=True)
    images = BoothImageSerializer(many=True, read_only=True)
    options = BoothOptionAssignmentSerializer(many=True, read_only=True)

    class Meta:
        model = Booth
        fields = ('id', 'name', 'article', 'slug', 'properties', 'group', 'image', 'images', 'options', 'price', 'discount')













class BoothsFiltersSerializer(serializers.ModelSerializer):
    # 🔹 Только нужные поля
    # prices = ProductPricesSerializer(read_only=True, many=True)
    # dynamic_parameter_values = ProductDynamicParameterValueSerializer(many=True, read_only=True)

    # brand = BrandSerializer(read_only=True)
    # manufacturer = ManufacturerSerializer(read_only=True)
    image = serializers.SerializerMethodField()
    # recommended_products_info = serializers.SerializerMethodField()

    def get_image(self, obj):
        try:
            return obj.image.url if obj.image else None
        except Exception:
            return None

    # def get_recommended_products_info(self, obj):
    #     # ⚡ Оптимизация: используем только нужные поля (values)
    #     return list(
    #         obj.recommended_products.values("id", "name", "article")
    #     )

    class Meta:
        model = Booth
        fields = [
            "id",
            "name",
            "article",
            "price",
            # "prices",
            "discount",
            # "brand",
            # "manufacturer",
            "image",
            # "dynamic_parameter_values",
            # "recommended_products_info",
            "slug",
            # "price_on_request"
        ]

