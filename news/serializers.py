from rest_framework import serializers

from .models import NewsCategory, NewsItem, NewsSubcategory, NewsTag


class NewsTagSerializer(serializers.ModelSerializer):
    class Meta:
        model = NewsTag
        fields = '__all__'


class NewsSubcategorySerializer(serializers.ModelSerializer):
    news_category_id = serializers.PrimaryKeyRelatedField(
        queryset=NewsCategory.objects.all(),
        source='news_category',
        write_only=True,
        required=False,
    )

    class Meta:
        model = NewsSubcategory
        fields = '__all__'

    def create(self, validated_data):
        news_category = validated_data.pop('news_category', None)
        if news_category is None:
            raise serializers.ValidationError({'news_category': 'Категория обязательна'})
        return NewsSubcategory.objects.create(news_category=news_category, **validated_data)

    def update(self, instance, validated_data):
        if 'news_category' in validated_data:
            instance.news_category = validated_data.pop('news_category')
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance


class NewsCategorySerializer(serializers.ModelSerializer):
    news_subcategory = NewsSubcategorySerializer(many=True, read_only=True, source='subcategories')

    class Meta:
        model = NewsCategory
        fields = '__all__'
        extra_kwargs = {
            'slug': {'required': False},
        }


class NewsItemSerializer(serializers.ModelSerializer):
    news_category_info = NewsCategorySerializer(source='news_category', read_only=True)
    news_subcategory_info = NewsSubcategorySerializer(source='news_subcategory', read_only=True)
    news_category = serializers.PrimaryKeyRelatedField(
        queryset=NewsCategory.objects.all(), write_only=True, required=False, allow_null=True
    )
    news_subcategory = serializers.PrimaryKeyRelatedField(
        queryset=NewsSubcategory.objects.all(), write_only=True, required=False, allow_null=True
    )

    class Meta:
        model = NewsItem
        fields = [
            'id',
            'title',
            'content',
            'slug',
            'image',
            'created_at',
            'in_navigation',
            'position',
            'news_category',
            'news_category_info',
            'news_subcategory',
            'news_subcategory_info',
            'tags',
            'seo_tags',
            'seo_description',
            'seo_keywords',
            'seo_title',
            'alt_image',
            'title_image',
            'meta_robots',
        ]
