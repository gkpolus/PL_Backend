import json

from django.db import transaction
from django.db.models import Count
from django_filters import rest_framework as filterss
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, serializers, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from news.models import NewsCategory, NewsItem, NewsSubcategory, NewsTag
from news.serializers import (
    NewsCategorySerializer,
    NewsItemSerializer,
    NewsSubcategorySerializer,
    NewsTagSerializer,
)


class NewsItemPagination(PageNumberPagination):
    page_size = 9
    page_size_query_param = 'page_size'
    max_page_size = 100


class NewsItemFilter(filterss.FilterSet):
    news_category = filterss.ModelChoiceFilter(
        queryset=NewsCategory.objects.all(),
        field_name='news_category',
        lookup_expr='exact',
    )
    news_category_slug = filterss.CharFilter(
        field_name='news_category__slug',
        lookup_expr='exact',
    )
    news_category_name = filterss.CharFilter(
        field_name='news_category__name',
        lookup_expr='icontains',
    )
    news_subcategory = filterss.ModelChoiceFilter(
        queryset=NewsSubcategory.objects.all(),
        field_name='news_subcategory',
        lookup_expr='exact',
    )
    tags = filterss.ModelMultipleChoiceFilter(
        queryset=NewsTag.objects.all(),
        field_name='tags',
        lookup_expr='exact',
    )
    tags_name = filterss.CharFilter(
        field_name='tags__name',
        lookup_expr='icontains',
    )
    created_after = filterss.DateFilter(field_name='created_at', lookup_expr='gte')
    created_before = filterss.DateFilter(field_name='created_at', lookup_expr='lte')

    class Meta:
        model = NewsItem
        fields = []


class NewsItemViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = NewsItem.objects.all()
    serializer_class = NewsItemSerializer
    parser_classes = [MultiPartParser, JSONParser]
    pagination_class = NewsItemPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    search_fields = ['title']
    filterset_class = NewsItemFilter

    def create(self, request, *args, **kwargs):
        data = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
        content_data = data.get('content')
        if isinstance(content_data, str):
            try:
                data['content'] = json.loads(content_data)
            except json.JSONDecodeError:
                pass
        serializer = self.get_serializer(data=data)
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
    def update_news_item(self, request, pk=None):
        try:
            news_item = self.get_object()
            content_data = request.data.get('content', news_item.content)
            if isinstance(content_data, str):
                try:
                    content_data = json.loads(content_data)
                except json.JSONDecodeError:
                    pass
            data = request.data.copy()
            data['content'] = content_data
            serializer = self.get_serializer(news_item, data=data, partial=True)
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except NewsItem.DoesNotExist:
            return Response({'error': 'Новость не найдена'}, status=status.HTTP_404_NOT_FOUND)
        except serializers.ValidationError as e:
            return Response(e.detail, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'])
    def update_order(self, request):
        try:
            order = request.data.get('order', [])
            if not order:
                return Response({'error': 'Order list is required'}, status=status.HTTP_400_BAD_REQUEST)
            items = {item.id: item for item in NewsItem.objects.filter(id__in=order)}
            with transaction.atomic():
                for index, item_id in enumerate(order, start=1):
                    if item_id in items:
                        items[item_id].position = index
                        items[item_id].save()
            return Response({'status': 'Order updated successfully'}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        content_data = request.data.get('content', instance.content)
        if isinstance(content_data, str):
            try:
                content_data = json.loads(content_data)
            except json.JSONDecodeError:
                pass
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

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            self.perform_destroy(instance)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response(
                {'error': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])
        if not ids:
            return Response(
                {'error': 'Не указаны ID новостей для удаления'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            existing_ids = NewsItem.objects.filter(id__in=ids).values_list('id', flat=True)
            missing_ids = set(ids) - set(existing_ids)
            if missing_ids:
                return Response(
                    {'error': 'Некоторые новости не найдены', 'missing_ids': list(missing_ids)},
                    status=status.HTTP_404_NOT_FOUND,
                )
            deleted_count, _ = NewsItem.objects.filter(id__in=ids).delete()
            return Response(
                {'message': f'Удалено {deleted_count} новостей', 'deleted_ids': ids},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            return Response(
                {'error': f'Ошибка при массовом удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=['GET'])
    def check_slug(self, request):
        slug = request.query_params.get('slug', '').strip()
        if not slug:
            return Response({'error': 'Параметр slug обязателен'}, status=status.HTTP_400_BAD_REQUEST)
        exclude_id = request.query_params.get('exclude')
        qs = NewsItem.objects.filter(slug=slug)
        if exclude_id:
            qs = qs.exclude(id=exclude_id)
        exists = qs.exists()
        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Новость с таким slug уже существует' if exists else 'Slug доступен',
        })


class NewsItemViewSetSlug(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = NewsItem.objects.all()
    serializer_class = NewsItemSerializer
    parser_classes = [MultiPartParser, JSONParser]
    pagination_class = NewsItemPagination
    lookup_field = 'slug'
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    search_fields = ['title']
    filterset_class = NewsItemFilter


class NewsCategoryViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = NewsCategory.objects.all()
    serializer_class = NewsCategorySerializer
    parser_classes = [MultiPartParser, JSONParser]

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            if instance.items.exists():
                return Response(
                    {'detail': 'Cannot delete category with associated news items'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            self.perform_destroy(instance)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response(
                {'detail': f'Error deleting category: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])
        if not ids:
            return Response({'detail': 'No IDs provided for deletion'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            categories_with_items = NewsCategory.objects.filter(
                id__in=ids, items__isnull=False
            ).distinct()
            if categories_with_items.exists():
                return Response(
                    {
                        'detail': 'Some categories have associated news items',
                        'categories_with_articles': [cat.id for cat in categories_with_items],
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            deleted_count, _ = NewsCategory.objects.filter(id__in=ids).delete()
            return Response(
                {'detail': f'Successfully deleted {deleted_count} categories', 'deleted_ids': ids},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            return Response(
                {'detail': f'Error during bulk delete: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=['GET'])
    def check_slug(self, request):
        slug = request.query_params.get('slug', '').strip()
        if not slug:
            return Response({'error': 'Параметр slug обязателен'}, status=status.HTTP_400_BAD_REQUEST)
        exclude_id = request.query_params.get('exclude')
        qs = NewsCategory.objects.filter(slug=slug)
        if exclude_id:
            qs = qs.exclude(id=exclude_id)
        exists = qs.exists()
        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Категория с таким slug уже существует' if exists else 'Slug доступен',
        })


class NewsSubcategoryViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = NewsSubcategory.objects.all()
    serializer_class = NewsSubcategorySerializer
    parser_classes = [MultiPartParser, JSONParser]

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            if instance.items.exists():
                return Response(
                    {'detail': 'Нельзя удалить подкатегорию с привязанными новостями'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            self.perform_destroy(instance)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении подкатегории: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])
        if not ids:
            return Response({'detail': 'Не предоставлены ID для удаления'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            with_items = NewsSubcategory.objects.filter(id__in=ids).annotate(
                items_count=Count('items')
            ).filter(items_count__gt=0)
            if with_items.exists():
                return Response(
                    {
                        'detail': 'Некоторые подкатегории содержат новости',
                        'categories_with_articles': [
                            {'id': cat.id, 'name': cat.name} for cat in with_items
                        ],
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            deleted_count, _ = NewsSubcategory.objects.filter(id__in=ids).delete()
            return Response(
                {'detail': f'Успешно удалено {deleted_count} подкатегорий', 'deleted_ids': ids},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при массовом удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=['GET'])
    def check_slug(self, request):
        slug = request.query_params.get('slug', '').strip()
        if not slug:
            return Response({'error': 'Параметр slug обязателен'}, status=status.HTTP_400_BAD_REQUEST)
        exclude_id = request.query_params.get('exclude')
        qs = NewsSubcategory.objects.filter(slug=slug)
        if exclude_id:
            qs = qs.exclude(id=exclude_id)
        exists = qs.exists()
        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Подкатегория с таким slug уже существует' if exists else 'Slug доступен',
        })


class NewsTagViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = NewsTag.objects.all()
    serializer_class = NewsTagSerializer
    parser_classes = [MultiPartParser, JSONParser]

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            if instance.items.exists():
                return Response(
                    {'detail': 'Нельзя удалить тег с привязанными новостями'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            self.perform_destroy(instance)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении тега: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])
        if not ids:
            return Response({'detail': 'Не предоставлены ID для удаления'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            with_items = NewsTag.objects.filter(id__in=ids).annotate(
                items_count=Count('items')
            ).filter(items_count__gt=0)
            if with_items.exists():
                return Response(
                    {
                        'detail': 'Некоторые теги содержат новости',
                        'categories_with_articles': [
                            {'id': tag.id, 'name': tag.name} for tag in with_items
                        ],
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            deleted_count, _ = NewsTag.objects.filter(id__in=ids).delete()
            return Response(
                {'detail': f'Успешно удалено {deleted_count} тегов', 'deleted_ids': ids},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при массовом удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=['GET'])
    def check_slug(self, request):
        slug = request.query_params.get('slug', '').strip()
        if not slug:
            return Response({'error': 'Параметр slug обязателен'}, status=status.HTTP_400_BAD_REQUEST)
        exclude_id = request.query_params.get('exclude')
        qs = NewsTag.objects.filter(slug=slug)
        if exclude_id:
            qs = qs.exclude(id=exclude_id)
        exists = qs.exists()
        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Тег с таким slug уже существует' if exists else 'Slug доступен',
        })


class NewsItemPartialUpdateView(APIView):
    permission_classes = [AllowAny]

    def patch(self, request, id):
        try:
            news_item = NewsItem.objects.get(id=id)
            for key, value in request.data.items():
                if not hasattr(news_item, key):
                    continue
                if key == 'news_category':
                    news_item.news_category = NewsCategory.objects.get(id=value)
                elif key == 'news_subcategory':
                    news_item.news_subcategory = NewsSubcategory.objects.get(id=value)
                else:
                    setattr(news_item, key, value)
            news_item.save()
            return Response(
                {
                    'message': 'Новость обновлена',
                    'item': {
                        'id': news_item.id,
                        'title': news_item.title,
                        'content': news_item.content,
                        'slug': news_item.slug,
                        'created_at': news_item.created_at,
                        'in_navigation': news_item.in_navigation,
                        'position': news_item.position,
                    },
                },
                status=status.HTTP_200_OK,
            )
        except NewsItem.DoesNotExist:
            return Response({'error': 'Новость не найдена'}, status=status.HTTP_404_NOT_FOUND)
        except NewsCategory.DoesNotExist:
            return Response({'error': 'Категория не найдена'}, status=status.HTTP_404_NOT_FOUND)
        except NewsSubcategory.DoesNotExist:
            return Response({'error': 'Подкатегория не найдена'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


@api_view(['PUT', 'PATCH'])
@permission_classes([AllowAny])
def update_news_item_raw(request, pk):
    try:
        news_item = NewsItem.objects.get(pk=pk)
    except NewsItem.DoesNotExist:
        return Response({'error': 'News item not found'}, status=status.HTTP_404_NOT_FOUND)

    title = request.data.get('title', news_item.title)
    news_item.title = title

    content_data = request.data.get('content', news_item.content)
    if isinstance(content_data, str):
        try:
            content_data = json.loads(content_data)
        except json.JSONDecodeError:
            return Response({'error': 'Invalid JSON in content'}, status=status.HTTP_400_BAD_REQUEST)
    news_item.content = content_data

    news_category = request.data.get('news_category')
    if news_category:
        news_item.news_category_id = news_category

    news_subcategory = request.data.get('news_subcategory')
    if news_subcategory:
        news_item.news_subcategory_id = news_subcategory

    tags = request.data.getlist('tags') if hasattr(request.data, 'getlist') else request.data.get('tags')
    if tags is not None:
        if tags == '' or tags == []:
            news_item.tags.clear()
        else:
            news_item.tags.set(tags)

    if 'image' in request.data:
        image = request.data.get('image')
        if image == '' or image is None:
            news_item.image.delete(save=False)
            news_item.image = None
        elif hasattr(image, 'read'):
            news_item.image = image

    for field in (
        'slug', 'in_navigation', 'position', 'seo_tags', 'seo_description',
        'seo_keywords', 'seo_title', 'alt_image', 'title_image', 'meta_robots',
    ):
        if field in request.data:
            setattr(news_item, field, request.data.get(field))

    news_item.save()
    return Response(
        {
            'id': news_item.id,
            'title': news_item.title,
            'content': news_item.content,
            'news_category': news_item.news_category_id,
            'tags': list(news_item.tags.values_list('id', flat=True)),
            'image': news_item.image.url if news_item.image else None,
        },
        status=status.HTTP_200_OK,
    )
