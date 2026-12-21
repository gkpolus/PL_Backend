from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

# Create your views here.
from rest_framework import viewsets, status, serializers
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from django.db.models import Count, Prefetch

from products.models import Category, Subcategory, Subsubcategory, CatalogFilter
from .serializers import CategorySerializer, SubcategorySerializer, SubsubcategorySerializer, \
    CatalogFilterReadSerializer, CatalogFilterWriteSerializer, \
    _annotated_subcategories_queryset, _annotated_subsubcategories_queryset


class CategoryViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = Category.objects.all().order_by('position')
    serializer_class = CategorySerializer
    lookup_field = 'slug'

    @action(detail=False, methods=['post'])
    def update_order(self, request):
        try:
            order = request.data.get('order', [])
            print(f"Received order: {order}")  # Логирование
            for index, cat_id in enumerate(order, start=1):
                print(f"Updating category ID {cat_id} to position {index}")  # Логирование
                Category.objects.filter(id=cat_id).update(position=index)
            return Response({'status': 'success'}, status=status.HTTP_200_OK)
        except Exception as e:
            print(f"Error: {str(e)}")  # Логирование
            return Response({'status': 'error', 'message': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def get_queryset(self):
        """
        Один раз считаем товары и подтягиваем дерево категорий — без N+1.
        """
        return Category.objects.annotate(
            annotated_products_count=Count(
                'subcategories__sub_subcategories__subsubproducts',
                distinct=True
            )
        ).prefetch_related(
            Prefetch('subcategories', queryset=_annotated_subcategories_queryset())
        ).order_by('position')

    @action(detail=False, methods=['GET'])
    def check_slug(self, request):
        """
        Проверка уникальности slug
        Пример запроса: /api/brands/check-slug/?slug=test-slug
        """
        slug = request.query_params.get('slug', '').strip()
        if not slug:
            return Response(
                {'detail': 'Параметр slug обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = Category.objects.filter(slug=slug).exists()

        # При обновлении бренда исключаем текущий бренд из проверки
        if 'exclude' in request.query_params:
            exists = Category.objects.filter(slug=slug).exclude(id=request.query_params['exclude']).exists()

        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Бренд с таким slug уже существует' if exists else 'Slug доступен'
        })

    parser_classes = [MultiPartParser, JSONParser]  # Добавляем поддержку multipart/form-data

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        print(request.data)
        try:
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            headers = self.get_success_headers(serializer.data)
            return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)
        except serializers.ValidationError as e:
            return Response(e.detail, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    def update(self, request, *args, **kwargs):
        """
        Обновление бренда с проверкой slug
        """
        instance = self.get_object()
        new_slug = request.data.get('slug')

        if new_slug and new_slug != instance.slug:
            if Category.objects.filter(slug=new_slug).exclude(id=instance.id).exists():
                return Response(
                    {'slug': ['Бренд с таким slug уже существует']},
                    status=status.HTTP_400_BAD_REQUEST
                )

        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        kwargs['partial'] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            self.perform_destroy(instance)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['POST'])
    def bulk_create(self, request):
        """
        Массовое создание брендов с валидацией
        """
        serializer = self.get_serializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)

        # Дополнительная проверка slug'ов
        slugs = [item.get('slug') for item in request.data if item.get('slug')]
        if slugs and Category.objects.filter(slug__in=slugs).exists():
            return Response(
                {'detail': 'Некоторые slug уже существуют'},
                status=status.HTTP_400_BAD_REQUEST
            )

        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED,
            headers=headers
        )

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        """
        Массовое удаление брендов
        """
        ids = request.data.get('ids', [])
        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Оптимизированная проверка существования брендов
            existing_ids = set(Category.objects.filter(id__in=ids).values_list('id', flat=True))
            missing_ids = set(ids) - existing_ids

            if missing_ids:
                return Response(
                    {
                        'detail': 'Некоторые объекты не найдены',
                        'missing_ids': list(missing_ids)
                    },
                    status=status.HTTP_404_NOT_FOUND
                )

            deleted_count, _ = Category.objects.filter(id__in=ids).delete()
            return Response(
                {
                    'detail': f'Успешно удалено {deleted_count} брендов',
                    'deleted_ids': ids
                },
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=True, methods=['GET', 'PUT'])
    def detail_edit(self, request, slug=None):
        """
        Детальное редактирование с дополнительной логикой
        """
        category = self.get_object()

        if request.method == 'GET':
            serializer = self.get_serializer(category)
            return Response(serializer.data)

        elif request.method == 'PUT':
            serializer = self.get_serializer(
                category,
                data=request.data,
                partial=True,
                context={'request': request}
            )
            serializer.is_valid(raise_exception=True)

            # Дополнительная проверка slug
            new_slug = serializer.validated_data.get('slug')
            if new_slug and new_slug != category.slug:
                if Category.objects.filter(slug=new_slug).exists():
                    return Response(
                        {'slug': ['Бренд с таким slug уже существует']},
                        status=status.HTTP_400_BAD_REQUEST
                    )

            serializer.save()
            return Response(serializer.data)





class SubcategoryViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = Subcategory.objects.all().order_by('position')
    serializer_class = SubcategorySerializer
    lookup_field = 'slug'

    @action(detail=False, methods=['post'])
    def update_order(self, request):
        try:
            order = request.data.get('order', [])
            print(f"Received order: {order}")  # Логирование
            for index, cat_id in enumerate(order, start=1):
                print(f"Updating category ID {cat_id} to position {index}")  # Логирование
                Subcategory.objects.filter(id=cat_id).update(position=index)
            return Response({'status': 'success'}, status=status.HTTP_200_OK)
        except Exception as e:
            print(f"Error: {str(e)}")  # Логирование
            return Response({'status': 'error', 'message': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def get_queryset(self):
        qs = _annotated_subcategories_queryset()
        category = self.request.query_params.get('category')
        if category:
            if str(category).isdigit():
                qs = qs.filter(category_id=category)
            else:
                qs = qs.filter(category__slug=category)
        return qs

    @action(detail=False, methods=['GET'])
    def check_slug(self, request):
        """
        Проверка уникальности slug
        Пример запроса: /api/brands/check-slug/?slug=test-slug
        """
        slug = request.query_params.get('slug', '').strip()
        if not slug:
            return Response(
                {'detail': 'Параметр slug обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = Subcategory.objects.filter(slug=slug).exists()

        # При обновлении бренда исключаем текущий бренд из проверки
        if 'exclude' in request.query_params:
            exists = Subcategory.objects.filter(slug=slug).exclude(id=request.query_params['exclude']).exists()

        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Бренд с таким slug уже существует' if exists else 'Slug доступен'
        })

    parser_classes = [MultiPartParser, JSONParser]  # Добавляем поддержку multipart/form-data

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        print(request.data)
        try:
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            headers = self.get_success_headers(serializer.data)
            return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)
        except serializers.ValidationError as e:
            return Response(e.detail, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    def update(self, request, *args, **kwargs):
        """
        Обновление бренда с проверкой slug
        """
        instance = self.get_object()
        new_slug = request.data.get('slug')

        if new_slug and new_slug != instance.slug:
            if Subcategory.objects.filter(slug=new_slug).exclude(id=instance.id).exists():
                return Response(
                    {'slug': ['Бренд с таким slug уже существует']},
                    status=status.HTTP_400_BAD_REQUEST
                )

        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        kwargs['partial'] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            self.perform_destroy(instance)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['POST'])
    def bulk_create(self, request):
        """
        Массовое создание брендов с валидацией
        """
        serializer = self.get_serializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)

        # Дополнительная проверка slug'ов
        slugs = [item.get('slug') for item in request.data if item.get('slug')]
        if slugs and Subcategory.objects.filter(slug__in=slugs).exists():
            return Response(
                {'detail': 'Некоторые slug уже существуют'},
                status=status.HTTP_400_BAD_REQUEST
            )

        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED,
            headers=headers
        )

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        """
        Массовое удаление брендов
        """
        ids = request.data.get('ids', [])
        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Оптимизированная проверка существования брендов
            existing_ids = set(Subcategory.objects.filter(id__in=ids).values_list('id', flat=True))
            missing_ids = set(ids) - existing_ids

            if missing_ids:
                return Response(
                    {
                        'detail': 'Некоторые объекты не найдены',
                        'missing_ids': list(missing_ids)
                    },
                    status=status.HTTP_404_NOT_FOUND
                )

            deleted_count, _ = Subcategory.objects.filter(id__in=ids).delete()
            return Response(
                {
                    'detail': f'Успешно удалено {deleted_count} брендов',
                    'deleted_ids': ids
                },
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=True, methods=['GET', 'PUT'])
    def detail_edit(self, request, slug=None):
        """
        Детальное редактирование с дополнительной логикой
        """
        category = self.get_object()

        if request.method == 'GET':
            serializer = self.get_serializer(category)
            return Response(serializer.data)

        elif request.method == 'PUT':
            serializer = self.get_serializer(
                category,
                data=request.data,
                partial=True,
                context={'request': request}
            )
            serializer.is_valid(raise_exception=True)

            # Дополнительная проверка slug
            new_slug = serializer.validated_data.get('slug')
            if new_slug and new_slug != brand.slug:
                if Category.objects.filter(slug=new_slug).exists():
                    return Response(
                        {'slug': ['Бренд с таким slug уже существует']},
                        status=status.HTTP_400_BAD_REQUEST
                    )

            serializer.save()
            return Response(serializer.data)

class SubsubcategoryViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = Subsubcategory.objects.all().order_by('position')
    serializer_class = SubsubcategorySerializer
    lookup_field = 'slug'

    @action(detail=False, methods=['post'])
    def update_order(self, request):
        try:
            order = request.data.get('order', [])
            print(f"Received order: {order}")  # Логирование
            for index, cat_id in enumerate(order, start=1):
                print(f"Updating category ID {cat_id} to position {index}")  # Логирование
                Subsubcategory.objects.filter(id=cat_id).update(position=index)
            return Response({'status': 'success'}, status=status.HTTP_200_OK)
        except Exception as e:
            print(f"Error: {str(e)}")  # Логирование
            return Response({'status': 'error', 'message': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def get_queryset(self):
        qs = _annotated_subsubcategories_queryset()
        subcategory = self.request.query_params.get('subcategory')
        if subcategory:
            if str(subcategory).isdigit():
                qs = qs.filter(subcategory_id=subcategory)
            else:
                qs = qs.filter(subcategory__slug=subcategory)
        return qs

    @action(detail=False, methods=['GET'])
    def check_slug(self, request):
        """
        Проверка уникальности slug
        Пример запроса: /api/brands/check-slug/?slug=test-slug
        """
        slug = request.query_params.get('slug', '').strip()
        if not slug:
            return Response(
                {'detail': 'Параметр slug обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = Subsubcategory.objects.filter(slug=slug).exists()

        # При обновлении бренда исключаем текущий бренд из проверки
        if 'exclude' in request.query_params:
            exists = Subsubcategory.objects.filter(slug=slug).exclude(id=request.query_params['exclude']).exists()

        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Бренд с таким slug уже существует' if exists else 'Slug доступен'
        })

    parser_classes = [MultiPartParser, JSONParser]  # Добавляем поддержку multipart/form-data

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        print(request.data)
        try:
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            headers = self.get_success_headers(serializer.data)
            return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)
        except serializers.ValidationError as e:
            return Response(e.detail, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        new_slug = request.data.get('slug')

        print("DATA:", request.data)

        if new_slug and new_slug != instance.slug:
            if Subsubcategory.objects.filter(slug=new_slug).exclude(id=instance.id).exists():
                return Response(
                    {'slug': ['Категория третьего уровня с таким slug уже существует']},
                    status=status.HTTP_400_BAD_REQUEST
                )

        serializer = self.get_serializer(instance, data=request.data, partial=True)
        try:
            serializer.is_valid(raise_exception=True)
        except serializers.ValidationError as e:
            print("VALIDATION ERROR:", e.detail)
            return Response(e.detail, status=status.HTTP_400_BAD_REQUEST)

        self.perform_update(serializer)
        return Response(serializer.data)

    def partial_update(self, request, *args, **kwargs):
        kwargs['partial'] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            self.perform_destroy(instance)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['POST'])
    def bulk_create(self, request):
        """
        Массовое создание брендов с валидацией
        """
        serializer = self.get_serializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)

        # Дополнительная проверка slug'ов
        slugs = [item.get('slug') for item in request.data if item.get('slug')]
        if slugs and Subsubcategory.objects.filter(slug__in=slugs).exists():
            return Response(
                {'detail': 'Некоторые slug уже существуют'},
                status=status.HTTP_400_BAD_REQUEST
            )

        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED,
            headers=headers
        )

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        """
        Массовое удаление брендов
        """
        ids = request.data.get('ids', [])
        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Оптимизированная проверка существования брендов
            existing_ids = set(Subsubcategory.objects.filter(id__in=ids).values_list('id', flat=True))
            missing_ids = set(ids) - existing_ids

            if missing_ids:
                return Response(
                    {
                        'detail': 'Некоторые объекты не найдены',
                        'missing_ids': list(missing_ids)
                    },
                    status=status.HTTP_404_NOT_FOUND
                )

            deleted_count, _ = Subsubcategory.objects.filter(id__in=ids).delete()
            return Response(
                {
                    'detail': f'Успешно удалено {deleted_count} брендов',
                    'deleted_ids': ids
                },
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=True, methods=['GET', 'PUT'])
    def detail_edit(self, request, slug=None):
        """
        Детальное редактирование с дополнительной логикой
        """
        subsubcategory = self.get_object()

        if request.method == 'GET':
            serializer = self.get_serializer(subsubcategory)
            return Response(serializer.data)

        elif request.method == 'PUT':
            print(request.data)
            serializer = self.get_serializer(
                subsubcategory,
                data=request.data,
                partial=True,
                context={'request': request}
            )
            serializer.is_valid(raise_exception=True)

            # Дополнительная проверка slug
            new_slug = serializer.validated_data.get('slug')
            if new_slug and new_slug != subsubcategory.slug:
                if Subsubcategory.objects.filter(slug=new_slug).exists():
                    return Response(
                        {'slug': ['Бренд с таким slug уже существует']},
                        status=status.HTTP_400_BAD_REQUEST
                    )

            serializer.save()
            return Response(serializer.data)





from django.http import JsonResponse
import json


# @csrf_exempt
# @require_POST
# def update_category_order(request):
#     try:
#         data = json.loads(request.body)
#         order = data.get('order', [])
#
#         # Update positions for all categories
#         for index, cat_id in enumerate(order, start=1):
#             Category.objects.filter(id=cat_id).update(position=index)
#
#         return JsonResponse({'status': 'success'})
#     except Exception as e:
#         return JsonResponse({'status': 'error', 'message': str(e)}, status=400)

class UpdateCategoryViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = Category.objects.all()
    serializer_class = CategorySerializer

# class CatalogFilterViewSet(viewsets.ModelViewSet):
#     queryset = CatalogFilter.objects.all()
#     serializer_class = CatalogFilterSerializer
#     permission_classes = [AllowAny]

class CatalogFilterViewSet(viewsets.ModelViewSet):
    queryset = CatalogFilter.objects.all()
    permission_classes = [AllowAny]

    def get_serializer_class(self):
        if self.action in ['list', 'retrieve']:
            return CatalogFilterReadSerializer
        return CatalogFilterWriteSerializer