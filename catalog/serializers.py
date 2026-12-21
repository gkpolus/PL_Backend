from django.db.models import Count, Prefetch
from rest_framework import serializers

from products.models import Tag, Category, Subcategory, Subsubcategory, CatalogFilter, Brand, Manufacturer, \
    DynamicParameter


def _annotated_subsubcategories_queryset():
    return Subsubcategory.objects.annotate(
        annotated_products_count=Count('subsubproducts')
    ).order_by('position')


def _annotated_subcategories_queryset():
    return Subcategory.objects.annotate(
        annotated_products_count=Count(
            'sub_subcategories__subsubproducts',
            distinct=True
        )
    ).prefetch_related(
        Prefetch('sub_subcategories', queryset=_annotated_subsubcategories_queryset())
    ).order_by('position')


# from products.serializers import FilterSerializer
class TagsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = '__all__'

class SimpleCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ('id', 'name', 'slug')


# Сериализатор для чтения
class CatalogFilterReadSerializer(serializers.ModelSerializer):
    specifications = serializers.SerializerMethodField()

    def get_specifications(self, obj):
        from products.serializers import DynamicParameterSerializer
        return DynamicParameterSerializer(obj.specifications.all(), many=True).data

    class Meta:
        model = CatalogFilter
        fields = '__all__'

# Сериализатор для записи
class CatalogFilterWriteSerializer(serializers.ModelSerializer):
    specifications = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=DynamicParameter.objects.all(),
        required=False
    )
    manufacturer = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Manufacturer.objects.all(),
        required=False
    )
    brand = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Brand.objects.all(),
        required=False
    )
    name = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = CatalogFilter
        fields = ['id', 'name', 'specifications', 'manufacturer', 'brand']

class SubsubcategorySerializer(serializers.ModelSerializer):
    tags = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Tag.objects.all(),
        required=False
    )
    tags_info = TagsSerializer(source='tags', read_only=True, many=True)
    # category = CategorySerializer(read_only=True)
    subcategory_info = SimpleCategorySerializer(read_only=True, source='subcategory')
    subcategory = serializers.PrimaryKeyRelatedField(queryset=Subcategory.objects.all(), write_only=True)
    filter = CatalogFilterReadSerializer(read_only=True)
    filter_write = serializers.PrimaryKeyRelatedField(
        source='filter',  # связываем с модельным полем filter
        queryset=CatalogFilter.objects.all(),
        required=False,
        allow_null=True,
        write_only=True
    )
    products_count = serializers.SerializerMethodField()

    class Meta:
        model = Subsubcategory
        fields = '__all__'
        extra_kwargs = {
            'image': {'required': False, 'allow_null': True},
            'slug': {'required': False},
            'filter': {'required': False, 'allow_null': True},
            'position': {'required': False},
            'subcategory_info': {'required': False},
        }

    def get_products_count(self, obj):
        annotated = getattr(obj, 'annotated_products_count', None)
        if annotated is not None:
            return annotated
        return obj.subsubproducts.count()

    def validate_slug(self, value):
        if self.instance and self.instance.slug == value:
            return value

        if Subsubcategory.objects.filter(slug=value).exists():
            raise serializers.ValidationError("Категория третьего уровня с таким slug уже существует")
        return value

class SubcategorySerializer(serializers.ModelSerializer):
    tags = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Tag.objects.all(),
        required=False
    )
    tags_info = TagsSerializer(source='tags', read_only=True, many=True)
    # category = CategorySerializer(read_only=True)
    category_info = SimpleCategorySerializer(read_only=True, source='category')
    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.all(), write_only=True)

    sub_subcategories = serializers.SerializerMethodField()
    products_count = serializers.SerializerMethodField()
    filter = CatalogFilterReadSerializer(read_only=True)
    filter_write = serializers.PrimaryKeyRelatedField(
        source='filter',  # связываем с модельным полем filter
        queryset=CatalogFilter.objects.all(),
        required=False,
        allow_null=True,
        write_only=True
    )
    class Meta:
        model = Subcategory
        fields = '__all__'
        extra_kwargs = {
            'image': {'required': False, 'allow_null': True},
            'slug': {'required': False},
            'filter': {'required': False, 'allow_null': True},
            'position': {'required': False},
            'category_info': {'required': False},
        }

    def get_products_count(self, obj):
        annotated = getattr(obj, 'annotated_products_count', None)
        if annotated is not None:
            return annotated
        return obj.sub_subcategories.aggregate(
            total=Count('subsubproducts')
        )['total'] or 0

    def get_sub_subcategories(self, obj):
        prefetched = getattr(obj, '_prefetched_objects_cache', {}).get('sub_subcategories')
        if prefetched is not None:
            return SubsubcategorySerializer(prefetched, many=True).data
        qs = _annotated_subsubcategories_queryset().filter(subcategory=obj)
        return SubsubcategorySerializer(qs, many=True).data

    def validate_slug(self, value):
        if self.instance and self.instance.slug == value:
            return value

        if Subcategory.objects.filter(slug=value).exists():
            raise serializers.ValidationError("Категория с таким slug уже существует")
        return value

class CategorySerializer(serializers.ModelSerializer):
    subcategories = serializers.SerializerMethodField()
    products_count = serializers.SerializerMethodField()
    tags = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Tag.objects.all(),
        required=False
    )
    tags_info = TagsSerializer(source='tags', read_only=True, many=True)

    filter = CatalogFilterReadSerializer(read_only=True)
    # Для записи — только ID
    filter_write = serializers.PrimaryKeyRelatedField(
        source='filter',  # связываем с модельным полем filter
        queryset=CatalogFilter.objects.all(),
        required=False,
        allow_null=True,
        write_only=True
    )
    class Meta:
        model = Category
        fields = '__all__'
        extra_kwargs = {
            'image': {'required': False, 'allow_null': True},
            'slug': {'required': False},
            'filter': {'required': False, 'allow_null': True},
            'position': {'required': False},
            'subcategories': {'required': False}
        }

    def get_products_count(self, obj):
        annotated = getattr(obj, 'annotated_products_count', None)
        if annotated is not None:
            return annotated
        return obj.subcategories.aggregate(
            total=Count('sub_subcategories__subsubproducts', distinct=True)
        )['total'] or 0

    def get_subcategories(self, obj):
        prefetched = getattr(obj, '_prefetched_objects_cache', {}).get('subcategories')
        if prefetched is not None:
            return SubcategorySerializer(prefetched, many=True).data
        qs = _annotated_subcategories_queryset().filter(category=obj)
        return SubcategorySerializer(qs, many=True).data

    def validate_slug(self, value):
        # При обновлении исключаем текущий объект из проверки
        if self.instance and Category.objects.exclude(id=self.instance.id).filter(slug=value).exists():
            raise serializers.ValidationError("Бренд с таким slug уже существует")
        # При создании просто проверяем существование
        elif not self.instance and Category.objects.filter(slug=value).exists():
            raise serializers.ValidationError("Бренд с таким slug уже существует")
        return value

