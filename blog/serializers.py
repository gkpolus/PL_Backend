from django.utils.text import slugify
from rest_framework import serializers
from blog.models import Article, ArticleCategory, ArticleSubcategory, ArticleSubsubcategory

from .models import *

class ArticleTagSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArticleTag
        fields = '__all__'

class ArticleSubcategorySerializer(serializers.ModelSerializer):
    # subsubcategories = ArticleSubsubcategorySerializer(many=True, read_only=True)

    article_category_id = serializers.PrimaryKeyRelatedField(
        queryset=ArticleCategory.objects.all(),
        source='article_category',
        write_only=True,
        required=False
    )

    class Meta:
        model = ArticleSubcategory
        # fields = ['id', 'name'] #, 'subsubcategories'
        fields = '__all__'

        def validate_slug(self, value):
            if self.instance and self.instance.slug == value:
                return value

            if ArticleSubcategory.objects.filter(slug=value).exists():
                raise serializers.ValidationError("Категория с таким slug уже существует")
            return value

    def create(self, validated_data):
        article_category = validated_data.pop('article_category')
        subcategory = ArticleSubcategory.objects.create(
            article_category=article_category,
            **validated_data
        )
        return subcategory

    def update(self, instance, validated_data):
        # Если в данных есть article_category - обновляем родительскую категорию
        if 'article_category' in validated_data:
            instance.article_category = validated_data.pop('article_category')

        # Обновляем остальные поля
        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        instance.save()
        return instance

class ArticleCategorySerializer(serializers.ModelSerializer):
    article_subcategory = ArticleSubcategorySerializer(many=True, read_only=True)

    class Meta:
        model = ArticleCategory
        fields = '__all__'
        extra_kwargs = {
            'slug': {'required': False},
            'article_subcategory': {'required': False}
        }
        def validate_slug(self, value):
            if self.instance and self.instance.slug == value:
                return value

            if ArticleCategory.objects.filter(slug=value).exists():
                raise serializers.ValidationError("Категория с таким slug уже существует")
            return value





class ArticleSerializer(serializers.ModelSerializer):
    # Для вывода полных данных (read_only)

    article_category_info = ArticleCategorySerializer(
        source='article_category',
       # many=True,
        read_only=True

    )
    article_subcategory_info = ArticleSubcategorySerializer(
        source='article_subcategory',
       # many=True,
        read_only=True
    )
    article_category = serializers.PrimaryKeyRelatedField(queryset=ArticleCategory.objects.all(), write_only=True)
    article_subcategory = serializers.PrimaryKeyRelatedField(queryset=ArticleSubcategory.objects.all(), write_only=True)

    class Meta:
        model = Article
        fields = [
            'id', 'title', 'content', 'slug', 'image',
            'created_at', 'in_navigation', 'position',
            'article_category', 'article_category_info',
            'article_subcategory', 'article_subcategory_info',
            # остальные поля...
        ]