from django.db import transaction
from django.db.models import Count
from django.shortcuts import render
from django.utils.text import slugify
from django_filters.rest_framework import DjangoFilterBackend

# Create your views here.

from rest_framework import viewsets, status, serializers, filters
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.parsers import MultiPartParser, JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.utils import json
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination

from blog.models import Article, ArticleSubsubcategory, ArticleSubcategory, ArticleCategory, ArticleTag
from blog.serializers import ArticleSubcategorySerializer, ArticleCategorySerializer, ArticleSerializer, \
    ArticleTagSerializer  ##  ArticleSubsubcategorySerializer,

from django_filters import rest_framework as filterss

class ArticlePagination(PageNumberPagination):
    page_size = 9
    page_size_query_param = 'page_size'
    max_page_size = 100


class ArticleFilter(filterss.FilterSet):
    # Фильтрация по категории (по ID)
    article_category = filterss.ModelChoiceFilter(
        queryset=ArticleCategory.objects.all(),
        field_name='article_category',
        lookup_expr='exact'
    )

    # Фильтрация по категории (по slug)
    article_category_slug = filterss.CharFilter(
        field_name='article_category__slug',
        lookup_expr='exact'
    )

    # Фильтрация по категории (по name) - исправленное имя
    article_category_name = filterss.CharFilter(
        field_name='article_category__name',
        lookup_expr='icontains'  # Используем icontains для поиска по части имени
    )

    # Фильтрация по подкатегории (по ID)
    article_subcategory = filterss.ModelChoiceFilter(
        queryset=ArticleSubcategory.objects.all(),
        field_name='article_subcategory',
        lookup_expr='exact'
    )

    # Фильтрация по тегам (по ID)
    tags = filterss.ModelMultipleChoiceFilter(
        queryset=ArticleTag.objects.all(),
        field_name='tags',
        lookup_expr='exact'
    )

    # Фильтрация по тегам (по имени)
    tags_name = filterss.CharFilter(
        field_name='tags__name',
        lookup_expr='icontains'
    )

    # Фильтрация по дате создания
    created_after = filterss.DateFilter(
        field_name='created_at',
        lookup_expr='gte'
    )

    created_before = filterss.DateFilter(
        field_name='created_at',
        lookup_expr='lte'
    )

    class Meta:
        model = Article
        fields = []  # Пустой список, так как фильтры объявлены вручную

class ArticleViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = Article.objects.all().order_by('-created_at', '-id')
    serializer_class = ArticleSerializer
    parser_classes = [MultiPartParser, JSONParser]
    pagination_class = ArticlePagination  # Добавляем пагинацию

    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    search_fields = ['title']
    filterset_fields = ['article_category', 'tags']

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        print(request.data)  # Для отладки
        try:
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            headers = self.get_success_headers(serializer.data)
            return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)
        except serializers.ValidationError as e:
            return Response(e.detail, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['patch'], url_path='update')
    def update_article(self, request, pk=None):
        try:
            article = self.get_object()

            content_data = request.data.get('content', article.content)
            if isinstance(content_data, str):
                try:
                    content_data = json.loads(content_data)
                except json.JSONDecodeError:
                    pass

            data = request.data.copy()
            data['content'] = content_data


            serializer = self.get_serializer(article, data=data, partial=True)
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Article.DoesNotExist:
            return Response({'error': 'Статья не найдена'}, status=status.HTTP_404_NOT_FOUND)
        except serializers.ValidationError as e:
            return Response(e.detail, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'])
    def update_order(self, request):
        """
        Обновление порядка статей
        """
        try:
            order = request.data.get('order', [])
            if not order:
                return Response(
                    {'error': 'Order list is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            articles = {article.id: article for article in Article.objects.filter(id__in=order)}

            with transaction.atomic():
                for index, article_id in enumerate(order, start=1):
                    if article_id in articles:
                        articles[article_id].position = index
                        articles[article_id].save()

            return Response({'status': 'Order updated successfully'}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()

        # Берём контент из запроса или текущее значение
        content_data = request.data.get('content', instance.content)
        if isinstance(content_data, str):
            try:
                content_data = json.loads(content_data)
            except json.JSONDecodeError:
                pass  # можно добавить логирование ошибки

        # Готовим данные для обновления
        updated_data = {}
        for key, value in request.data.items():
            if key == 'slug' and value == instance.slug:
                continue
            if key == 'content':
                updated_data['content'] = content_data
            else:
                updated_data[key] = value

        serializer = self.get_serializer(instance, data=updated_data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)

    def validate_slug(self, value):
        # Если slug совпадает с текущим значением, пропускаем проверку
        if self.instance and self.instance.slug == value:
            return value
        # Если slug пустой - генерируем новый из title
        if not value:
            value = slugify(self.initial_data.get('title', ''))
            if not value:
                raise serializers.ValidationError("Не удалось сгенерировать slug из заголовка")
        # Проверяем уникальность
        if Article.objects.filter(slug=value).exclude(id=self.instance.id if self.instance else None).exists():
            raise serializers.ValidationError("Slug должен быть уникальным")
        return value

    def destroy(self, request, *args, **kwargs):
        """
        Удаление статьи с обработкой ошибок
        """
        try:
            instance = self.get_object()

            # Можно добавить дополнительные проверки перед удалением
            # if instance.has_related_objects():
            #     return Response(
            #         {'error': 'Нельзя удалить статью с привязанными объектами'},
            #         status=status.HTTP_400_BAD_REQUEST
            #     )

            self.perform_destroy(instance)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response(
                {'error': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        """
        Массовое удаление статей
        """
        ids = request.data.get('ids', [])
        if not ids:
            return Response(
                {'error': 'Не указаны ID статей для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Проверка существования статей
            existing_ids = Article.objects.filter(id__in=ids).values_list('id', flat=True)
            missing_ids = set(ids) - set(existing_ids)

            if missing_ids:
                return Response(
                    {
                        'error': 'Некоторые статьи не найдены',
                        'missing_ids': list(missing_ids)
                    },
                    status=status.HTTP_404_NOT_FOUND
                )

            # Дополнительные проверки перед удалением
            # articles_with_relations = Article.objects.filter(
            #     id__in=ids,
            #     # какие-то условия проверки связанных объектов
            # ).exists()
            # if articles_with_relations:
            #     return Response(...)

            deleted_count, _ = Article.objects.filter(id__in=ids).delete()
            return Response(
                {
                    'message': f'Удалено {deleted_count} статей',
                    'deleted_ids': ids
                },
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'error': f'Ошибка при массовом удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['GET'])
    def check_slug(self, request):
        """
        Проверка уникальности slug
        """
        slug = request.query_params.get('slug', '').strip()
        if not slug:
            return Response(
                {'error': 'Параметр slug обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = Article.objects.filter(slug=slug).exists()

        # При обновлении статьи - исключаем текущую статью из проверки
        exclude_id = request.query_params.get('exclude')
        if exclude_id:
            exists = Article.objects.filter(slug=slug).exclude(id=exclude_id).exists()

        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Статья с таким slug уже существует' if exists else 'Slug доступен'
        })
    parser_classes = [MultiPartParser, JSONParser]

    def create(self, request, *args, **kwargs):
        # Преобразуем JSON строку категорий в список, если нужно
        if isinstance(request.data.get('category'), str):
            try:
                request.data._mutable = True
                request.data['category'] = json.loads(request.data['category'])
                request.data._mutable = False
            except json.JSONDecodeError:
                pass

        return super().create(request, *args, **kwargs)

class ArticleViewSetSlug(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = Article.objects.all().order_by('-created_at', '-id')
    serializer_class = ArticleSerializer
    parser_classes = [MultiPartParser, JSONParser]
    pagination_class = ArticlePagination  # Добавляем пагинацию
    lookup_field = 'slug'
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    search_fields = ['title']
    filterset_fields = ['article_category', 'tags']
class CategoryViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = ArticleCategory.objects.all()
    serializer_class = ArticleCategorySerializer

    parser_classes = [MultiPartParser, JSONParser]

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()

            # Add any pre-deletion checks here
            # For example, check if category has articles:
            if instance.articles.exists():  # Assuming a related_name='articles'
                return Response(
                    {'detail': 'Cannot delete category with associated articles'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            self.perform_destroy(instance)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response(
                {'detail': f'Error deleting category: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        """
        Bulk delete categories
        """
        ids = request.data.get('ids', [])
        if not ids:
            return Response(
                {'detail': 'No IDs provided for deletion'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Check for categories with articles
            categories_with_articles = ArticleCategory.objects.filter(
                id__in=ids,
                articles__isnull=False
            ).distinct()

            if categories_with_articles.exists():
                return Response(
                    {
                        'detail': 'Some categories have associated articles',
                        'categories_with_articles': [
                            cat.id for cat in categories_with_articles
                        ]
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            deleted_count, _ = ArticleCategory.objects.filter(id__in=ids).delete()
            return Response(
                {
                    'detail': f'Successfully deleted {deleted_count} categories',
                    'deleted_ids': ids
                },
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'detail': f'Error during bulk delete: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['GET'])
    def check_slug(self, request):
        """
        Проверка уникальности slug
        """
        slug = request.query_params.get('slug', '').strip()
        if not slug:
            return Response(
                {'error': 'Параметр slug обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = ArticleCategory.objects.filter(slug=slug).exists()

        # При обновлении статьи - исключаем текущую статью из проверки
        exclude_id = request.query_params.get('exclude')
        if exclude_id:
            exists = ArticleCategory.objects.filter(slug=slug).exclude(id=exclude_id).exists()

        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Статья с таким slug уже существует' if exists else 'Slug доступен'
        })

class SubcategoryViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = ArticleSubcategory.objects.all()
    serializer_class = ArticleSubcategorySerializer
    parser_classes = [MultiPartParser, JSONParser]

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()

            # Проверка на наличие связанных статей
            if instance.articles.exists():  # Assuming a related_name='articles'
                return Response(
                    {'detail': 'Нельзя удалить подкатегорию с привязанными статьями'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            self.perform_destroy(instance)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении подкатегории: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        """
        Массовое удаление подкатегорий
        """
        ids = request.data.get('ids', [])
        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Проверяем подкатегории с привязанными статьями
            categories_with_articles = ArticleSubcategory.objects.filter(
                id__in=ids
            ).annotate(
                articles_count=Count('articles')
            ).filter(
                articles_count__gt=0
            )

            if categories_with_articles.exists():
                return Response(
                    {
                        'detail': 'Некоторые подкатегории содержат статьи',
                        'categories_with_articles': [
                            {'id': cat.id, 'name': cat.name}
                            for cat in categories_with_articles
                        ]
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            deleted_count, _ = ArticleSubcategory.objects.filter(id__in=ids).delete()
            return Response(
                {
                    'detail': f'Успешно удалено {deleted_count} подкатегорий',
                    'deleted_ids': ids
                },
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при массовом удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['GET'])
    def check_slug(self, request):
        """
        Проверка уникальности slug
        """
        slug = request.query_params.get('slug', '').strip()
        if not slug:
            return Response(
                {'error': 'Параметр slug обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = ArticleSubcategory.objects.filter(slug=slug).exists()

        # При обновлении - исключаем текущую запись из проверки
        exclude_id = request.query_params.get('exclude')
        if exclude_id:
            exists = ArticleSubcategory.objects.filter(slug=slug).exclude(id=exclude_id).exists()

        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Подкатегория с таким slug уже существует' if exists else 'Slug доступен'
        })

class ArticleTagViewset(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = ArticleTag.objects.all()
    serializer_class = ArticleTagSerializer
    parser_classes = [MultiPartParser, JSONParser]

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()

            # Проверка на наличие связанных статей
            if instance.articles.exists():  # Assuming a related_name='articles'
                return Response(
                    {'detail': 'Нельзя удалить подкатегорию с привязанными статьями'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            self.perform_destroy(instance)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении подкатегории: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        """
        Массовое удаление подкатегорий
        """
        ids = request.data.get('ids', [])
        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Проверяем подкатегории с привязанными статьями
            categories_with_articles = ArticleTag.objects.filter(
                id__in=ids
            ).annotate(
                articles_count=Count('articles')
            ).filter(
                articles_count__gt=0
            )

            if categories_with_articles.exists():
                return Response(
                    {
                        'detail': 'Некоторые подкатегории содержат статьи',
                        'categories_with_articles': [
                            {'id': cat.id, 'name': cat.name}
                            for cat in categories_with_articles
                        ]
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            deleted_count, _ = ArticleTag.objects.filter(id__in=ids).delete()
            return Response(
                {
                    'detail': f'Успешно удалено {deleted_count} подкатегорий',
                    'deleted_ids': ids
                },
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при массовом удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['GET'])
    def check_slug(self, request):
        """
        Проверка уникальности slug
        """
        slug = request.query_params.get('slug', '').strip()
        if not slug:
            return Response(
                {'error': 'Параметр slug обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = ArticleTag.objects.filter(slug=slug).exists()

        # При обновлении - исключаем текущую запись из проверки
        exclude_id = request.query_params.get('exclude')
        if exclude_id:
            exists = ArticleTag.objects.filter(slug=slug).exclude(id=exclude_id).exists()

        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Тег с таким slug уже существует' if exists else 'Slug доступен'
        })

# class SubsubcategoryViewSet(viewsets.ModelViewSet):
#     permission_classes = [AllowAny]
#     queryset = ArticleSubsubcategory.objects.all()
#     serializer_class = ArticleSubsubcategorySerializer

from django.db import models
class ArticlePartialUpdateView(APIView):
    permission_classes = [AllowAny]
    def patch(self, request, id):
        try:
            print(request.data)  # Для отладки
            # Получаем объект статьи по id
            article = Article.objects.get(id=id)
            # Обновляем только те поля, которые были переданы в запросе
            for key, value in request.data.items():
                if hasattr(article, key):
                    # Если это ForeignKey, получаем экземпляр по ID
                    if key == 'article_category':
                        article_category = ArticleCategory.objects.get(id=value)
                        article.article_category = article_category
                    elif key == 'article_subcategory':
                        article_subcategory = ArticleSubcategory.objects.get(id=value)
                        article.article_subcategory = article_subcategory
                    else:
                        # Для остальных полей
                        setattr(article, key, value)
            # Сохраняем изменения
            article.save()
            # Возвращаем обновленные данные
            return Response({"message": "Статья обновлена", "article": {
                "id": article.id,
                "title": article.title,
                "content": article.content,
                "slug": article.slug,
                "created_at": article.created_at,
                "in_navigation": article.in_navigation,
                "position": article.position,
                # добавьте другие поля, которые хотите вернуть
            }}, status=status.HTTP_200_OK)
        except Article.DoesNotExist:
            return Response({"error": "Статья не найдена"}, status=status.HTTP_404_NOT_FOUND)
        except ArticleCategory.DoesNotExist:
            return Response({"error": "Категория не найдена"}, status=status.HTTP_404_NOT_FOUND)
        except ArticleSubcategory.DoesNotExist:
            return Response({"error": "Подкатегория не найдена"}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)





@api_view(['PUT', 'PATCH'])
@permission_classes([AllowAny])
def update_article_raw(request, pk):
    try:
        article = Article.objects.get(pk=pk)
    except Article.DoesNotExist:
        return Response({'error': 'Article not found'}, status=status.HTTP_404_NOT_FOUND)

    # Заголовок
    title = request.data.get('title', article.title)
    article.title = title

    # Контент
    content_data = request.data.get('content', article.content)

    if isinstance(content_data, str):
        try:
            content_data = json.loads(content_data)  # строку превращаем в JSON
        except json.JSONDecodeError:
            return Response({'error': 'Invalid JSON in content'}, status=status.HTTP_400_BAD_REQUEST)

    article.content = content_data  # JSONField примет dict

    # Категория (если передаётся)
    article_category = request.data.get('article_category')
    if article_category:
        article.article_category_id = article_category

    # Теги
    tags = request.data.getlist('tags') if hasattr(request.data, 'getlist') else request.data.get('tags')
    if tags:
        article.tags.set(tags)

    # === Обработка картинки ===
    if 'image' in request.data:
        image = request.data.get('image')
        if image == '' or image is None:
            # пользователь удалил картинку
            article.image.delete(save=False)  # удаляем сам файл
            article.image = None
        elif hasattr(image, 'read'):
            # загружен новый файл
            article.image = image
        # если пришёл URL или что-то ещё — игнорируем (API не поддерживает)
    # ===========================

    article.save()

    return Response({
        'id': article.id,
        'title': article.title,
        'content': article.content,
        'article_category': article.article_category_id,
        'tags': list(article.tags.values_list('id', flat=True)),
        'image': article.image.url if article.image else None
    }, status=status.HTTP_200_OK)