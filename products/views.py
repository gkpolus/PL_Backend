import io
import zipfile
from datetime import datetime

from django.contrib.postgres.search import SearchQuery, SearchVector, SearchRank, TrigramSimilarity
from django.core.files.storage import default_storage
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponse, QueryDict
from django.shortcuts import render, get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.vary import vary_on_headers
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser

from rest_framework.pagination import PageNumberPagination
from django.db.models import Q
# Create your views here.
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework import viewsets, generics, serializers
from rest_framework import filters
from rest_framework.utils import json

from catalog.serializers import TagsSerializer, CategorySerializer, SubcategorySerializer, SubsubcategorySerializer
from faqs.models import FAQItem
from .filters import ProductFilter, BoothFilter
from .models import Product, Brand, Manufacturer, PromoCode, Tag, ProductDynamicParameterValue, DynamicParameter, \
    DynemicParametrType, ProductImage, ProductPrices, DynamicAttribute, ProductGroup, ProductDynamicAttributeValue, \
    Document, Subsubcategory, ViewedProduct, FavoriteProduct, FavoriteList, ProductDocument, GroupAttribute, Subcategory, Booth, BoothCategory, \
    BoothSubcategory, BoothProperty, ExtraOption, BoothImage, BoothOptionAssignment, BoothDocument, BoothPropertyValue, \
    BoothGroup, BoothPropertyChoice, CatalogFilter
from .serializers import ProductSerializer, ManufacturerSerializer, BrandSerializer, PromoCodeSerializer, \
    ProductDynamicParameterValueSerializer, DynamicParameterSerializer, DynemicParametrTypeSerializer, \
    DynamicAttributeSerializer, ProductGroupSerializer, ProductDynamicAttributeValueSerializer, DocumentSerializer, \
    ViewedProductSerializer, FavoriteProductSerializer, FavoriteListSerializer, GroupAttributeSerializer, ProductSuperShortSerializer, ProductFiltersSerializer, \
    BoothWriteSerializer, BoothSerializer, BoothCategorySerializer, BoothSubcategorySerializer, BoothPropertySerializer, \
    ExtraOptionSerializer, BoothDetailSerializer, BoothGroupSerializer, BoothsFiltersSerializer, ProductDetailSerializer, \
    ProductEditSerializer, ProductGroupLightSerializer

from rest_framework import viewsets
from rest_framework import status
from rest_framework.response import Response
from .models import Product
from .serializers import ProductSerializer, BoothPropertyChoiceSerializer
from rest_framework.decorators import action, api_view, permission_classes
from .csv_io import csv_template_bytes, export_products_csv, import_products_file

class ProductPagination(PageNumberPagination):
    page_size = 30  # по 30 товаров на страницу
    page_size_query_param = 'page_size'  # можно менять через ?page_size=
    max_page_size = 100

# class ProductViewSet(viewsets.ModelViewSet):
#     queryset = Product.objects.all()
#     serializer_class = ProductSerializer
#     filter_backends = [filters.SearchFilter, filters.OrderingFilter]
#     search_fields = ['name', 'article']
#     ordering_fields = ['price', 'product_count', 'created_at']
#     ordering = ['name']  # Значение по умолчанию для сортировки

from rest_framework.views import APIView
# @method_decorator(cache_page(60 * 10), name="dispatch")  # ⏱ кэш 10 минут
# class ProductFilterOptionsView(APIView):
#     """
#     Возвращает список доступных фильтров (характеристик) для товаров в категории.
#     Включает динамические параметры (с type и unit), бренды и производителей отдельно.
#     """
#     permission_classes = [AllowAny]
#
#     def get(self, request):
#         category_slug = request.query_params.get("category")
#         subcategory_slug = request.query_params.get("subcategory")
#         subsubcategory_slug = request.query_params.get("subsubcategory")
#
#         # 1️⃣ Базовый queryset
#         products_qs = (
#             Product.objects
#             .only("id", "brand", "manufacturer")
#             .select_related("category", "subcategory", "sub_subcategory", "brand", "manufacturer")
#         )
#
#         # 2️⃣ Фильтруем по категориям
#         if category_slug:
#             products_qs = products_qs.filter(category__slug=category_slug)
#         if subcategory_slug:
#             products_qs = products_qs.filter(subcategory__slug=subcategory_slug)
#         if subsubcategory_slug:
#             products_qs = products_qs.filter(sub_subcategory__slug=subsubcategory_slug)
#
#         product_ids = list(products_qs.values_list("id", flat=True))
#         if not product_ids:
#             return Response({"filters": {"parameters": {}, "brand": None, "manufacturer": None}}, status=200)
#
#         # 3️⃣ Динамические параметры с type и unit
#         param_values = (
#             ProductDynamicParameterValue.objects
#             .filter(product_id__in=product_ids)
#             .values(
#                 "dynamic_parameter__name",
#                 "value",
#                 "dynamic_parameter__param_type",
#                 "type__name"
#             )
#             .distinct()
#         )
#
#         dynamic_filters = {}
#         for pv in param_values:
#             pname = pv["dynamic_parameter__name"]
#             pvalue = pv["value"]
#             ptype = pv["dynamic_parameter__param_type"]
#             unit = pv["type__name"]
#             if pname and pvalue:
#                 if pname not in dynamic_filters:
#                     dynamic_filters[pname] = {"type": ptype, "unit": unit, "values": set()}
#                 dynamic_filters[pname]["values"].add(pvalue)
#
#         # Преобразуем множества в отсортированные списки
#         for k, v in dynamic_filters.items():
#             v["values"] = sorted(list(v["values"]))
#
#         # 4️⃣ Бренды отдельно
#         brands = products_qs.values_list("brand__name", flat=True).distinct()
#         brand_filter = {"type": "str", "unit": None, "values": sorted(filter(None, brands))} if brands else None
#
#         # 5️⃣ Производители отдельно
#         manufacturers = products_qs.values_list("manufacturer__name", flat=True).distinct()
#         manufacturer_filter = {"type": "str", "unit": None, "values": sorted(filter(None, manufacturers))} if manufacturers else None
#
#         # 6️⃣ Финальный объект filters
#         filters = {
#             "parameters": dynamic_filters,
#             "brand": brand_filter,
#             "manufacturer": manufacturer_filter
#         }
#
#         return Response({"filters": filters})


# @method_decorator(cache_page(60 * 10), name="dispatch")  # ⏱ кэш 10 минут
class ProductFilterOptionsView(APIView):
    """
    Возвращает список доступных фильтров (характеристик) для товаров в категории.
    Включает динамические параметры (с type и unit), бренды и производителей отдельно.
    """
    permission_classes = [AllowAny]

    def get(self, request):
        category_slug = request.query_params.get("category")
        subcategory_slug = request.query_params.get("subcategory")
        subsubcategory_slug = request.query_params.get("subsubcategory")

        # 1️⃣ Базовый queryset
        products_qs = (
            Product.objects
            .only("id", "brand", "manufacturer")
            .select_related("category", "subcategory", "sub_subcategory", "brand", "manufacturer")
        )

        # 2️⃣ Фильтруем по категориям
        if category_slug:
            products_qs = products_qs.filter(category__slug=category_slug)
        if subcategory_slug:
            products_qs = products_qs.filter(subcategory__slug=subcategory_slug)
        if subsubcategory_slug:
            products_qs = products_qs.filter(sub_subcategory__slug=subsubcategory_slug)

        product_ids = list(products_qs.values_list("id", flat=True))
        print(f"Filtered product IDs: {product_ids}")

        if not product_ids:
            print("No products found for given categories/subcategories")
            return Response(
                {"filters": {"parameters": {}, "brand": None, "manufacturer": None}},
                status=200
            )

        # ------------------------------------------------------------------
        # 🔹 ПОЛУЧАЕМ CatalogFilter И РАЗРЕШЁННЫЕ DynamicParameter
        # ------------------------------------------------------------------
        catalog_filter_id = None

        if subsubcategory_slug:
            catalog_filter_id = products_qs.values_list(
                "sub_subcategory__filter", flat=True
            ).first()
        elif subcategory_slug:
            catalog_filter_id = products_qs.values_list(
                "subcategory__filter", flat=True
            ).first()
        elif category_slug:
            catalog_filter_id = products_qs.values_list(
                "category__filter", flat=True
            ).first()

        print(f"Selected catalog_filter_id: {catalog_filter_id}")

        allowed_param_ids = None
        if catalog_filter_id:
            try:
                catalog_filter = CatalogFilter.objects.get(id=catalog_filter_id)
                allowed_param_ids = set(
                    catalog_filter.specifications.values_list("id", flat=True)
                )
                print(f"Allowed parameter IDs: {allowed_param_ids}")
                print("Specifications for filter:")
                for s in catalog_filter.specifications.all():
                    print(f" - {s.id}: {s.name} ({s.param_type})")
            except CatalogFilter.DoesNotExist:
                print("CatalogFilter not found")

        # ------------------------------------------------------------------
        # 3️⃣ Динамические параметры (ТОЛЬКО разрешённые)
        # ------------------------------------------------------------------
        param_qs = ProductDynamicParameterValue.objects.filter(
            product_id__in=product_ids
        )

        if allowed_param_ids:
            param_qs = param_qs.filter(
                dynamic_parameter_id__in=allowed_param_ids
            )

        print(f"Queryset count for dynamic parameter values: {param_qs.count()}")

        param_values = (
            param_qs
            .values(
                "dynamic_parameter__id",
                "dynamic_parameter__name",
                "dynamic_parameter__param_type",
                "value",
                "type__name"
            )
            .distinct()
        )

        dynamic_filters = {}
        print("Param values retrieved:")
        for pv in param_values:
            print(pv)
            pid = pv["dynamic_parameter__id"]
            pname = pv["dynamic_parameter__name"]
            ptype = pv["dynamic_parameter__param_type"]
            pvalue = pv["value"]
            unit = pv["type__name"]

            if not pname or pvalue in (None, ""):
                continue

            if pid not in dynamic_filters:
                dynamic_filters[pid] = {
                    "id": pid,
                    "name": pname,
                    "type": ptype,
                    "unit": unit,
                    "values": set()
                }

            dynamic_filters[pid]["values"].add(pvalue)

        # sets → lists
        for v in dynamic_filters.values():
            v["values"] = sorted(list(v["values"]))

        print("Final dynamic filters prepared:")
        for k, v in dynamic_filters.items():
            print(f"{k}: {v}")

        # ------------------------------------------------------------------
        # 4️⃣ Бренды
        # ------------------------------------------------------------------
        brands = products_qs.values_list("brand__name", flat=True).distinct()
        brand_filter = {
            "type": "str",
            "unit": None,
            "values": sorted(filter(None, brands))
        } if brands else None

        # ------------------------------------------------------------------
        # 5️⃣ Производители
        # ------------------------------------------------------------------
        manufacturers = products_qs.values_list(
            "manufacturer__name", flat=True
        ).distinct()
        manufacturer_filter = {
            "type": "str",
            "unit": None,
            "values": sorted(filter(None, manufacturers))
        } if manufacturers else None

        # ------------------------------------------------------------------
        # 6️⃣ Финальный объект filters
        # ------------------------------------------------------------------
        filters = {
            "parameters": dynamic_filters,
            "brand": brand_filter,
            "manufacturer": manufacturer_filter
        }

        return Response({"filters": filters})
class ProductViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = Product.objects.prefetch_related("recommended_products")
    # serializer_class = ProductSerializer
    serializer_class = ProductSuperShortSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'article', 'brand__name', 'category__name']
    ordering_fields = ['price', 'product_count', 'created_at']
    ordering = ['name']  # Значение по умолчанию для сортировки
    pagination_class = ProductPagination

    @action(detail=False, methods=['post'], url_path='get-by-slug')
    def retrieve_by_slug(self, request):
        slug = request.data.get('slug')
        if not slug:
            return Response({"error": "Slug is required."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            product = Product.objects.get(slug=slug)
            serializer = self.get_serializer(product)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Product.DoesNotExist:
            return Response({"error": "Product not found."}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=False, methods=['get'], url_path='export-csv')
    def export_csv(self, request):
        queryset = self.filter_queryset(self.get_queryset())
        content = export_products_csv(queryset)
        filename = datetime.now().strftime('products-%Y%m%d-%H%M.csv')
        response = HttpResponse(content, content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response

    @action(detail=False, methods=['get'], url_path='csv-template')
    def csv_template(self, request):
        response = HttpResponse(csv_template_bytes(), content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="products-template.csv"'
        return response

    @action(detail=False, methods=['post'], url_path='import-csv', parser_classes=[MultiPartParser, FormParser])
    def import_csv(self, request):
        upload = request.FILES.get('file')
        if not upload:
            return Response({'detail': 'Прикрепите Excel или CSV-файл'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            result = import_products_file(upload)
        except Exception as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(result, status=status.HTTP_200_OK)

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])

        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Проверяем, что все ID существуют
            existing_count = self.queryset.filter(id__in=ids).count()
            if existing_count != len(ids):
                return Response(
                    {'detail': 'Некоторые объекты не найдены'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Массовое удаление
            deleted_count, _ = self.queryset.filter(id__in=ids).delete()

            return Response(
                {'detail': f'Успешно удалено {deleted_count} объектов'},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['GET'])
    def check_slug(self, request):
        """
        Проверка уникальности slug
        Пример запроса: /api/products/check_slug/?slug=test-slug
        """
        slug = request.query_params.get('slug', '').strip()
        if not slug:
            return Response(
                {'detail': 'Параметр slug обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = Product.objects.filter(slug=slug).exists()

        # При обновлении бренда исключаем текущий бренд из проверки
        if 'exclude' in request.query_params:
            exists = Product.objects.filter(slug=slug).exclude(id=request.query_params['exclude']).exists()

        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Продукт с таким slug уже существует' if exists else 'Slug доступен'
        })

    @action(detail=False, methods=['GET'])
    def check_article(self, request):
        """
        Проверка уникальности article
        Пример запроса: /api/products/check_article/?article=test-slug
        """
        article = request.query_params.get('article', '').strip()
        if not article:
            return Response(
                {'detail': 'Параметр article обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = Product.objects.filter(article=article).exists()

        # При обновлении бренда исключаем текущий бренд из проверки
        if 'exclude' in request.query_params:
            exists = Product.objects.filter(article=article).exclude(id=request.query_params['exclude']).exists()

        return Response({
            'exists': exists,
            'article': article,
            'message': 'Продукт с таким article уже существует' if exists else 'article доступен'
        })

    @action(detail=False, methods=['GET'], url_path='picker-search')
    def picker_search(self, request):
        """Лёгкий поиск для админки (группы товаров): только id, name, article."""
        query = request.query_params.get('q', '').strip()
        if len(query) < 2:
            return Response({'results': [], 'has_more': False})

        try:
            limit = min(int(request.query_params.get('limit', 100)), 100)
            offset = max(int(request.query_params.get('offset', 0)), 0)
        except (TypeError, ValueError):
            limit = 100
            offset = 0

        qs = (
            Product.objects
            .filter(Q(name__icontains=query) | Q(article__icontains=query))
            .only('id', 'name', 'article')
            .order_by('name')
        )

        products = list(qs[offset:offset + limit + 1])
        has_more = len(products) > limit
        products = products[:limit]

        return Response({
            'results': [
                {'id': p.id, 'name': p.name, 'article': p.article}
                for p in products
            ],
            'has_more': has_more,
        })

class ProductViewSetItem(viewsets.ModelViewSet):
    # queryset = Product.objects.all()
    queryset = (
        Product.objects
        .select_related(
            'brand',
            'manufacturer',
            'sub_subcategory'
        )
        .prefetch_related(
            'faq',
            'images',
            'tags',
            'category',
            'subcategory',
            'recommended_products',
            'documents',
            'dynamic_parameter_values',
        )
    )
    serializer_class = ProductSerializer
    lookup_field = 'slug'


from collections import defaultdict
from typing import Dict, List, Set, Optional
import re


class ProductDetailView(viewsets.ModelViewSet):
    queryset = (
        Product.objects
        .select_related(
            'brand',
            'manufacturer',
            # 'sub_subcategory'
        )
        .prefetch_related(
            'faq',
            'images',
            'tags',
            'prices',
            # 'category',
            # 'subcategory',
            'recommended_products',
            'documents',
            'dynamic_parameter_values__dynamic_parameter',
            'dynamic_parameter_values__type',
            'groups'
        )
    )
    serializer_class = ProductDetailSerializer
    lookup_field = 'slug'

    def retrieve(self, request, *args, **kwargs):
        """Переопределяем метод retrieve для добавления навигации по группе"""
        instance = self.get_object()
        serializer = self.get_serializer(instance)

        # Получаем данные для навигации по группе
        navigation_data = self.get_group_navigation(instance)

        # Добавляем навигацию в ответ
        response_data = serializer.data
        response_data['group_navigation'] = navigation_data



        return Response(response_data)

    def _normalize_param_name(self, name: Optional[str]) -> str:
        """
        Нормализует имя параметра для сопоставления:
        - приводит к нижнему регистру
        - убирает лишние пробелы
        """
        if not name:
            return ''
        # Заменяем последовательности пробелов одним и обрезаем по краям
        normalized = re.sub(r'\s+', ' ', str(name)).strip()
        return normalized.lower()

    def get_group_navigation(self, product: Product) -> Dict:
        """
        Получает навигацию по группе для текущего товара
        """
        # Получаем группы, в которых состоит товар
        groups = product.groups.all()

        if not groups.exists():
            return {}

        # Берем первую группу (или можно добавить логику выбора группы)
        group = groups.first()

        # Получаем все товары группы с их характеристиками
        group_products = group.products.prefetch_related(
            'dynamic_parameter_values__dynamic_parameter',
            'dynamic_parameter_values__type'
        ).all()

        # Определяем, какие характеристики использовать для навигации
        # Можно взять из GroupAttribute или использовать все общие характеристики
        navigation_params = self.get_navigation_parameters(group)

        # Строим навигацию
        navigation = self.build_product_navigation(
            current_product=product,
            group_products=group_products,
            navigation_params=navigation_params
        )

        return navigation

    def get_navigation_parameters(self, group: 'ProductGroup') -> List[str]:
        """
        Определяет, какие характеристики использовать для навигации
        Можно брать из GroupAttribute или использовать настройки
        """
        # Вариант 1: Берем из GroupAttribute
        group_attrs = group.group_attributes.select_related('dynamic_parameter').all()
        if group_attrs.exists():
            # Нормализуем имена параметров из группы
            return [
                self._normalize_param_name(attr.dynamic_parameter.name)
                for attr in group_attrs
            ]

        # Вариант 2: Используем характеристики, которые есть у всех товаров группы
        # или задаем вручную
        # Используем нормализованные значения по умолчанию
        default_params = ['Толщина', 'Длина', 'Ширина']  # Настройте под себя
        return [self._normalize_param_name(name) for name in default_params]

    def build_product_navigation(
            self,
            current_product: Product,
            group_products,
            navigation_params: List[str]
    ) -> Dict:
        """
        Строит навигацию по характеристикам для текущего товара
        """
        # Получаем характеристики текущего товара
        current_attrs = self._extract_product_attributes(current_product)

        # Собираем все возможные значения характеристик в группе
        all_param_values = defaultdict(set)
        products_by_combination = {}
        # Дополнительная мапа для fallback: по параметру и значению — любой товар,
        # у которого этот параметр есть с таким значением (игнорируя остальные параметры)
        fallback_products = defaultdict(dict)

        for product in group_products:
            attrs = self._extract_product_attributes(product)

            # Сохраняем товар по комбинации характеристик
            combo_key = self._get_combination_key(attrs, navigation_params)
            if combo_key not in products_by_combination:
                products_by_combination[combo_key] = product

            # Собираем все значения для каждого параметра
            for param_name in navigation_params:
                if param_name in attrs:
                    attr_data = attrs[param_name]
                    value = attr_data['value']
                    unit = attr_data['unit']
                    param_id = attr_data['param_id']

                    all_param_values[param_name].add((value, unit, param_id))

                    # Сохраняем любой товар как fallback для данного значения параметра
                    # (если конкретной комбинации не существует)
                    if value not in fallback_products[param_name]:
                        fallback_products[param_name][value] = product

        # Строим навигацию для каждого параметра
        navigation = {}

        for param_name in navigation_params:
            if param_name not in all_param_values:
                continue

            current_value = current_attrs.get(param_name, {}).get('value')
            variants = []

            # Для каждого возможного значения параметра
            for value, unit, param_id in sorted(
                    all_param_values[param_name],
                    key=lambda x: self._sort_value(x[0])
            ):
                # Проверяем, существует ли товар с такой комбинацией
                # Создаем тестовую комбинацию: текущие значения + новое значение для текущего параметра
                test_combo = {}
                for p_name in navigation_params:
                    if p_name == param_name:
                        test_combo[p_name] = value
                    elif p_name in current_attrs:
                        test_combo[p_name] = current_attrs[p_name]['value']

                combo_key = self._get_combination_key_from_dict(test_combo)
                target_product = products_by_combination.get(combo_key)

                is_current = (current_value == value)
                has_exact_product = target_product is not None

                variant = {
                    'value': value,
                    'unit': unit,
                    'param_id': param_id,
                    'is_current': is_current,
                    # available отражает наличие ТОВАРА с данной ПОЛНОЙ комбинацией
                    'available': has_exact_product,
                    'title': f"{value} {unit}" if unit else str(value)
                }

                # Если товар с такой комбинацией существует, добавляем информацию для перехода
                if target_product:
                    variant.update({
                        'product_id': target_product.id,
                        'product_slug': target_product.slug,
                        'product_name': target_product.name,
                        'product_article': target_product.article,
                        'url': f"/product/{target_product.slug}/"  # или request.build_absolute_uri
                    })
                else:
                    # Если точной комбинации нет, но есть хоть какой-то товар с таким значением
                    # данного параметра, добавляем fallback-url.
                    # Фронт сможет:
                    #  - отрисовать вариант серым (available == False)
                    #  - показать подсказку "нет в таком сочетании"
                    #  - при клике всё равно перейти на карточку товара с этим значением параметра
                    fallback_product = fallback_products.get(param_name, {}).get(value)
                    if fallback_product:
                        variant.update({
                            'product_id': fallback_product.id,
                            'product_slug': fallback_product.slug,
                            'product_name': fallback_product.name,
                            'product_article': fallback_product.article,
                            'url': f"/product/{fallback_product.slug}/",
                            'is_fallback': True,
                        })

                variants.append(variant)

            if variants:
                navigation[param_name] = variants

        return navigation

    def _extract_product_attributes(self, product: Product) -> Dict:
        """
        Извлекает характеристики товара из ProductDynamicParameterValue
        """
        attributes = {}

        # Используем prefetch_related для оптимизации
        param_values = product.dynamic_parameter_values.all()

        for param_value in param_values:
            dyn_param = param_value.dynamic_parameter
            # Нормализуем имя параметра, чтобы оно совпадало с тем,
            # что используется в навигации группы
            param_name = self._normalize_param_name(dyn_param.name)

            unit_name = None
            if param_value.type:
                unit_name = param_value.type.name

            attributes[param_name] = {
                'value': param_value.value,
                'unit': unit_name,
                'param_id': dyn_param.id,
                'type': dyn_param.param_type
            }

        return attributes

    def _get_combination_key(self, attributes: Dict, params: List[str]) -> str:
        """
        Создает ключ для комбинации характеристик
        """
        combo = {}
        for param in params:
            if param in attributes:
                combo[param] = attributes[param]['value']
        return self._get_combination_key_from_dict(combo)

    def _get_combination_key_from_dict(self, combo_dict: Dict) -> str:
        """
        Создает строковый ключ из словаря комбинации
        """
        # Сортируем для консистентности
        sorted_items = sorted(combo_dict.items())
        return '|'.join([f"{k}:{v}" for k, v in sorted_items])

    def _sort_value(self, value: str):
        """
        Вспомогательный метод для сортировки значений
        """
        if value is None:
            return ''

        # Пробуем преобразовать в число
        try:
            # Заменяем запятую на точку для десятичных чисел
            clean_value = str(value).replace(',', '.').strip()
            return float(clean_value)
        except (ValueError, AttributeError):
            return str(value)

    @action(detail=True, methods=['get'])
    def navigation(self, request, slug=None):
        """
        Дополнительный endpoint для получения только навигации
        """
        product = self.get_object()
        navigation_data = self.get_group_navigation(product)
        return Response(navigation_data)

from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import viewsets, status
from rest_framework.permissions import AllowAny
from django.core.exceptions import ValidationError
from .models import Brand
from .serializers import BrandSerializer

class BrandViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = Brand.objects.all()
    serializer_class = BrandSerializer
    lookup_field = 'slug'

    def get_queryset(self):
        """
        Оптимизированный queryset с select_related/prefetch_related при необходимости
        """
        return super().get_queryset()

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

        exists = Brand.objects.filter(slug=slug).exists()

        # При обновлении бренда исключаем текущий бренд из проверки
        if 'exclude' in request.query_params:
            exists = Brand.objects.filter(slug=slug).exclude(id=request.query_params['exclude']).exists()

        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Бренд с таким slug уже существует' if exists else 'Slug доступен'
        })

    @action(detail=False, methods=['GET'])
    def check_slug(self, request):
        """
        Проверка уникальности slug
        Пример запроса: /api/brands/check_slug/?slug=test-slug
        """
        slug = request.query_params.get('slug', '').strip()
        if not slug:
            return Response(
                {'detail': 'Параметр slug обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = Brand.objects.filter(slug=slug).exists()

        # При обновлении бренда исключаем текущий бренд из проверки
        if 'exclude' in request.query_params:
            exists = Brand.objects.filter(slug=slug).exclude(id=request.query_params['exclude']).exists()

        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Бренд с таким slug уже существует' if exists else 'Slug доступен'
        })
    def create(self, request, *args, **kwargs):
        """
        Создание бренда с дополнительной валидацией
        """
        # Проверка slug перед созданием
        slug = request.data.get('slug')
        if slug and Brand.objects.filter(slug=slug).exists():
            return Response(
                {'slug': ['Бренд с таким slug уже существует']},
                status=status.HTTP_400_BAD_REQUEST
            )

        return super().create(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        """
        Обновление бренда с проверкой slug
        """
        instance = self.get_object()
        new_slug = request.data.get('slug')

        if new_slug and new_slug != instance.slug:
            if Brand.objects.filter(slug=new_slug).exclude(id=instance.id).exists():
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
        if slugs and Brand.objects.filter(slug__in=slugs).exists():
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
            existing_ids = set(Brand.objects.filter(id__in=ids).values_list('id', flat=True))
            missing_ids = set(ids) - existing_ids

            if missing_ids:
                return Response(
                    {
                        'detail': 'Некоторые объекты не найдены',
                        'missing_ids': list(missing_ids)
                    },
                    status=status.HTTP_404_NOT_FOUND
                )

            deleted_count, _ = Brand.objects.filter(id__in=ids).delete()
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
        brand = self.get_object()

        if request.method == 'GET':
            serializer = self.get_serializer(brand)
            return Response(serializer.data)

        elif request.method == 'PUT':
            serializer = self.get_serializer(
                brand,
                data=request.data,
                partial=True,
                context={'request': request}
            )
            serializer.is_valid(raise_exception=True)

            # Дополнительная проверка slug
            new_slug = serializer.validated_data.get('slug')
            if new_slug and new_slug != brand.slug:
                if Brand.objects.filter(slug=new_slug).exists():
                    return Response(
                        {'slug': ['Бренд с таким slug уже существует']},
                        status=status.HTTP_400_BAD_REQUEST
                    )

            serializer.save()
            return Response(serializer.data)

class ManufacturerViewSet(viewsets.ModelViewSet):
    queryset = Manufacturer.objects.all()
    serializer_class = ManufacturerSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    permission_classes = [AllowAny]

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        """
        Массовое удаление производителей
        """
        ids = request.data.get('ids', [])
        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Оптимизированная проверка существования производителей
            existing_ids = set(Manufacturer.objects.filter(id__in=ids).values_list('id', flat=True))
            missing_ids = set(ids) - existing_ids

            if missing_ids:
                return Response(
                    {
                        'detail': 'Некоторые объекты не найдены',
                        'missing_ids': list(missing_ids)
                    },
                    status=status.HTTP_404_NOT_FOUND
                )

            deleted_count, _ = Manufacturer.objects.filter(id__in=ids).delete()
            return Response(
                {
                    'detail': f'Успешно удалено {deleted_count} производителей',
                    'deleted_ids': ids
                },
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    @action(detail=False, methods=['GET'])
    def check_slug(self, request):
        """
        Проверка уникальности slug
        Пример запроса: /api/manufacturers/check_slug/?slug=test-slug
        """
        slug = request.query_params.get('slug', '').strip()
        if not slug:
            return Response(
                {'detail': 'Параметр slug обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = Manufacturer.objects.filter(slug=slug).exists()

        # При обновлении производителя исключаем текущего производителя из проверки
        if 'exclude' in request.query_params:
            exists = Manufacturer.objects.filter(slug=slug).exclude(id=request.query_params['exclude']).exists()

        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Производитель с таким slug уже существует' if exists else 'Slug доступен'
        })

from django.db.models import Q
from rest_framework.response import Response
from rest_framework import status
from .models import Product
from .serializers import ProductSerializer
from rest_framework.views import APIView
from rest_framework import generics
from .models import Product
from .serializers import ProductSerializer
from rest_framework.permissions import AllowAny


def cache_page_post(seconds=600):
    """
    Декоратор для кэширования POST-запросов на основе тела (body).
    Генерирует уникальный ключ для каждого набора параметров.
    """
    def decorator(view_func):
        def _wrapped_view(request, *args, **kwargs):
            # создаём хэш из тела запроса
            key_suffix = hashlib.md5(request.body or b"").hexdigest()
            request._cache_key_suffix = key_suffix
            return cache_page(seconds, key_prefix=f"post_{key_suffix}")(view_func)(request, *args, **kwargs)
        return _wrapped_view
    return decorator


class RelevantProductsView(generics.ListAPIView):
    queryset = (
        Product.objects
        .select_related("brand", "manufacturer", "sub_subcategory")
        .prefetch_related(
            "category",
            "subcategory",
            "prices",
            # "dynamic_parameter_values",
            "recommended_products",
        )
    )
    serializer_class = ProductFiltersSerializer
    permission_classes = [AllowAny]
    pagination_class = ProductPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = ProductFilter

    @method_decorator(csrf_exempt)
    @method_decorator(cache_page_post(60 * 10))  # 🔥 кэш на 10 минут для POST
    def post(self, request, *args, **kwargs):
        print(f"📥 Raw request.body: {request.body}")
        print(f"📥 request.data: {request.data}")

        # Fallback если data пустой
        if not request.data or len(request.data) == 0:
            try:
                data_dict = json.loads(request.body)
                print(f"🔧 Fallback parsed: {data_dict}")
            except (TypeError, ValueError) as e:
                print(f"❌ Fallback failed: {e}")
                data_dict = {}
        else:
            data_dict = request.data

        # QueryDict
        qd = QueryDict(mutable=True)
        for key, value in data_dict.items():
            if isinstance(value, list):
                qd.setlist(key, value)
            elif value is not None:
                qd[key] = value
            else:
                print(f"⚠️ Skip None for {key}")

        print(f"🔄 Prepared QueryDict: {dict(qd)}")

        # Подменяем GET, чтобы фильтры DRF могли отработать
        self.request._request.GET = qd
        return self.list(request, *args, **kwargs)

    @method_decorator(csrf_exempt)
    @method_decorator(vary_on_headers("Authorization"))  # чтобы кэш зависел от токена
    @method_decorator(cache_page(60 * 10))  # 🔥 кэш на 10 минут для GET
    def get(self, request, *args, **kwargs):
        return self.list(request, *args, **kwargs)

    def get_queryset(self):
        base_qs = super().get_queryset()
        print(f"🚀 Исходный queryset: {base_qs.count()}")

        filtered_qs = self.filter_queryset(base_qs)
        print(f"✅ Итоговое количество товаров после фильтрации: {filtered_qs.count()}")

        return filtered_qs
# class RelevantProductsView(generics.GenericAPIView):
#     permission_classes = [AllowAny]
#     # queryset = Product.objects.all()
#     queryset = Product.objects.all().prefetch_related("recommended_products", "prices").order_by('id')
#     # serializer_class = ProductSerializer
#     serializer_class = ProductSuperShortSerializer
#     pagination_class = ProductPagination
# 
#     def post(self, request):
#         price_min = request.data.get('price_min')
#         price_max = request.data.get('price_max')
#         print(f"price_min {price_min}")
#         print(f"price_max {price_max}")
#         parameters = request.data.get('parameters', [])
#         brands = request.data.get('brands', [])
#         print(f"brands {brands}")
#         manufacturers = request.data.get('manufacturers', [])
#         category = request.data.get('category')
#         subcategories = request.data.get('subcategories', [])
#         order = request.data.get('order')
#         print(f"Принятая категория: {category}")
#         print(f"Принятая подкатегория: {subcategories}")
#         # Создаем начальный Q объект для фильтрации по цене
#         query = Q()
#         if brands and not category and not manufacturers and not subcategories and not price_min and not price_max:
#             query &= Q(brand__name=brands)
# 
#         else:
#             if price_min and price_max:
#                 query &= Q(price__gte=price_min, price__lte=price_max)
#             # Добавляем условия для фильтрации по динамическим параметрам
#             if parameters:
#                 for param in parameters:
#                     if 'name' in param and 'value' in param:
#                         query &= Q(dynamic_parameter_values__dynamic_parameter__name=param['name'],
#                                    dynamic_parameter_values__value=param['value'])
#             # Добавляем условия для фильтрации по брендам
#             if brands:
#                 query &= Q(brand__name__in=brands)
#             # Добавляем условия для фильтрации по производителям
#             if manufacturers:
#                 query &= Q(manufacturer__name__in=manufacturers)
#             # Добавляем условия для фильтрации по категории
#             if category:
#                 query &= Q(category__slug=category)
#             # Добавляем условия для фильтрации по подкатегориям
#             if subcategories:
#                 query &= (
#                     Q(subcategory__slug__in=subcategories) |
#                     Q(sub_subcategory__slug__in=subcategories)
#                 )
#         # Фильтруем продукты по собранному запросу
#         # products = Product.objects.filter(query).distinct()
#         products = (Product.objects
#                     .filter(query)
#                     .prefetch_related("recommended_products")
#                     .distinct()
#                     ).order_by("id")
#         print(f"Количество продуктов после фильтрации: {products.count()}")
#         # Сортировка
#         if order:
#             if order == 'asc':
#                 products = products.order_by('price')
#             else:
#                 products = products.order_by('-price')
#         # Проверка товаров после сортировки
#         # for product in products:
#         #     print(f"Товар: {product.name}, Цена: {product.price}")
#         # # Сериализация отфильтрованных продуктов
#         # serializer = self.get_serializer(products, many=True)
#         # return Response(serializer.data, status=status.HTTP_200_OK)
# 
#         # ПАГИНАЦИЯ ↓↓↓
#         page = self.paginate_queryset(products)
#         if page is not None:
#             serializer = self.get_serializer(page, many=True)
#             return self.get_paginated_response(serializer.data)
# 
#         # Если страниц нет — просто вернуть все
#         serializer = self.get_serializer(products, many=True)
#         return Response(serializer.data, status=status.HTTP_200_OK)


class RelevantBooths(generics.ListAPIView):
    queryset = (
        Booth.objects
        .prefetch_related(
            "category",
            "subcategory",
        )
    )
    serializer_class = BoothsFiltersSerializer
    permission_classes = [AllowAny]
    pagination_class = ProductPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = BoothFilter

    @method_decorator(csrf_exempt)
    @method_decorator(cache_page_post(60 * 10))  # 🔥 кэш на 10 минут для POST
    def post(self, request, *args, **kwargs):
        print(f"📥 Raw request.body: {request.body}")
        print(f"📥 request.data: {request.data}")

        # Fallback если data пустой
        if not request.data or len(request.data) == 0:
            try:
                data_dict = json.loads(request.body)
                print(f"🔧 Fallback parsed: {data_dict}")
            except (TypeError, ValueError) as e:
                print(f"❌ Fallback failed: {e}")
                data_dict = {}
        else:
            data_dict = request.data

        # QueryDict
        qd = QueryDict(mutable=True)
        for key, value in data_dict.items():
            if isinstance(value, list):
                qd.setlist(key, value)
            elif value is not None:
                qd[key] = value
            else:
                print(f"⚠️ Skip None for {key}")

        print(f"🔄 Prepared QueryDict: {dict(qd)}")

        # Подменяем GET, чтобы фильтры DRF могли отработать
        self.request._request.GET = qd
        return self.list(request, *args, **kwargs)

    @method_decorator(csrf_exempt)
    @method_decorator(vary_on_headers("Authorization"))  # чтобы кэш зависел от токена
    @method_decorator(cache_page(60 * 10))  # 🔥 кэш на 10 минут для GET
    def get(self, request, *args, **kwargs):
        return self.list(request, *args, **kwargs)

    def get_queryset(self):
        base_qs = super().get_queryset()
        print(f"🚀 Исходный queryset: {base_qs.count()}")

        filtered_qs = self.filter_queryset(base_qs)
        print(f"✅ Итоговое количество товаров после фильтрации: {filtered_qs.count()}")

        return filtered_qs






import logging
from urllib.parse import unquote
from rest_framework import generics

logger = logging.getLogger(__name__)
logger = logging.getLogger(__name__)
from urllib.parse import unquote
from django.core.cache import cache

# class ProductSearchView(generics.ListAPIView):
#     serializer_class = ProductSuperShortSerializer
#
#     def get_queryset(self):
#         query = self.request.query_params.get('q', '')
#         decoded_query = unquote(query)  # Декодируем URL
#         print(f"Поиск по запросу: {decoded_query}")  # Выводим декодированный запрос в консоль
#         logger.info(f"Поиск по запросу: {decoded_query}")  # Логируем запрос
#
#         # Проверяем кэш
#         cache_key = f'product_search_{decoded_query}'
#         cached_results = cache.get(cache_key)
#         if cached_results is not None:
#             print("Используем кэшированные результаты.")
#             logger.info("Используем кэшированные результаты.")
#             return cached_results
#
#         if decoded_query:
#             results = Product.objects.filter(name__icontains=decoded_query)
#             print(f"Найдено товаров: {results.count()}")  # Выводим количество найденных товаров
#             logger.info(f"Найдено товаров: {results.count()}")  # Логируем количество найденных товаров
#
#             # Сохраняем результаты в кэш
#             cache.set(cache_key, results, timeout=60 * 15)  # Кэшируем на 15 минут
#             return results
#
#         return Product.objects.none()

import logging
import hashlib

logger = logging.getLogger(__name__)

from django.db.models import Q
from urllib.parse import unquote
import re

# class ProductSearchView(generics.ListAPIView):
#     serializer_class = ProductSuperShortSerializer
#
#     def get_queryset(self):
#         query = self.request.query_params.get("q", "")
#         decoded_query = unquote(query).strip()
#
#         if not decoded_query:
#             return Product.objects.none()
#
#         # 1) Строгий поиск (по всей строке как есть)
#         results = Product.objects.filter(name__icontains=decoded_query)
#         if results.exists():
#             return results
#
#         # 2) "Умный" поиск: чистим спецсимволы и ищем по словам
#         clean_query = re.sub(r"[^а-яА-Яa-zA-Z0-9\s\-]", " ", decoded_query)
#         words = [w for w in clean_query.split() if w]
#
#         if not words:
#             return Product.objects.none()
#
#         q = Q()
#         for word in words:
#             q &= Q(name__icontains=word)
#
#         return Product.objects.filter(q)

# class ProductSearchView(APIView):
#     permission_classes = [AllowAny]
#     def get(self, request, *args, **kwargs):
#         query = request.query_params.get("q", "")
#         decoded_query = unquote(query).strip()
# 
#         if not decoded_query:
#             return Response({
#                 "products": [],
#                 "categories": [],
#                 "subcategories": [],
#                 "subsubcategories": [],
#             })
# 
#         # Очистка строки от мусора
#         clean_query = re.sub(r"[^а-яА-Яa-zA-Z0-9\s\-]", " ", decoded_query)
#         words = [w for w in clean_query.split() if w]
# 
#         q_filter = Q()
#         for w in words:
#             q_filter &= Q(name__icontains=w)
# 
#         # 🔍 Поиск товаров
#         products = Product.objects.filter(q_filter)[:20]
# 
#         # 🔍 Поиск категорий
#         categories = Category.objects.filter(q_filter)[:10]
# 
#         # 🔍 Поиск подкатегорий
#         subcategories = Subcategory.objects.filter(q_filter)[:10]
# 
#         # 🔍 Поиск под-подкатегорий
#         subsubcategories = Subsubcategory.objects.filter(q_filter)[:10]
# 
#         return Response({
#             "products": ProductSuperShortSerializer(products, many=True).data,
#             "categories": CategorySerializer(categories, many=True).data,
#             "subcategories": SubcategorySerializer(subcategories, many=True).data,
#             "subsubcategories": SubsubcategorySerializer(subsubcategories, many=True).data,
#         })

# class ProductSearchView(APIView):
#     permission_classes = [AllowAny]
#
#     def get(self, request, *args, **kwargs):
#         query = request.query_params.get("q", "")
#         decoded_query = unquote(query).strip()
#
#         if not decoded_query:
#             return Response({
#                 "products": [],
#                 "categories": [],
#                 "subcategories": [],
#                 "subsubcategories": [],
#             })
#
#         clean_query = re.sub(r"[^а-яА-Яa-zA-Z0-9\s\-]", " ", decoded_query)
#
#         # 🔍 Ищем точное совпадение
#         products = Product.objects.filter(name__icontains=clean_query)[:20]
#         categories = Category.objects.filter(name__icontains=clean_query)[:10]
#         subcategories = Subcategory.objects.filter(name__icontains=clean_query)[:10]
#         subsubcategories = Subsubcategory.objects.filter(name__icontains=clean_query)[:10]
#
#         return Response({
#             "products": ProductSuperShortSerializer(products, many=True).data,
#             "categories": CategorySerializer(categories, many=True).data,
#             "subcategories": SubcategorySerializer(subcategories, many=True).data,
#             "subsubcategories": SubsubcategorySerializer(subsubcategories, many=True).data,
#         })



class ProductSearchView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        query = request.query_params.get("q", "")
        decoded_query = unquote(query).strip()

        if not decoded_query:
            return Response({
                "products": [],
                "categories": [],
                # "subcategories": [],
                # "subsubcategories": [],
            })

        clean_query = re.sub(r"[^а-яА-Яa-zA-Z0-9\s\-]", " ", decoded_query).strip()
        words = [w for w in clean_query.split() if w]

        def build_startswith_q(model_field):
            q = Q()
            for w in words:
                # Совпадение в начале строки
                q |= Q(**{f"{model_field}__istartswith": w})
                # Совпадение после пробела или дефиса
                q |= Q(**{f"{model_field}__iregex": rf"[\s\-]{w}.*"})
            return q

        # Применяем фильтры
        product_filter = build_startswith_q("name")
        category_filter = build_startswith_q("name")
        # subcategory_filter = build_startswith_q("name")
        # subsubcategory_filter = build_startswith_q("name")

        products = Product.objects.filter(product_filter).distinct()[:20]
        categories = Category.objects.filter(category_filter).distinct()[:10]
        # subcategories = Subcategory.objects.filter(subcategory_filter).distinct()[:10]
        # subsubcategories = Subsubcategory.objects.filter(subsubcategory_filter).distinct()[:10]

        return Response({
            "products": ProductSuperShortSerializer(products, many=True).data,
            "categories": CategorySerializer(categories, many=True).data,
            # "subcategories": SubcategorySerializer(subcategories, many=True).data,
            # "subsubcategories": SubsubcategorySerializer(subsubcategories, many=True).data,
        })
class PromoCodeViewSet(viewsets.ModelViewSet):
    queryset = PromoCode.objects.all()
    permission_classes = [AllowAny]
    serializer_class = PromoCodeSerializer

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])

        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Проверяем, что все ID существуют
            existing_count = self.queryset.filter(id__in=ids).count()
            if existing_count != len(ids):
                return Response(
                    {'detail': 'Некоторые объекты не найдены'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Массовое удаление
            deleted_count, _ = self.queryset.filter(id__in=ids).delete()

            return Response(
                {'detail': f'Успешно удалено {deleted_count} объектов'},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class TagsViewSet(viewsets.ModelViewSet):
    queryset = Tag.objects.all()
    permission_classes = [AllowAny]
    serializer_class = TagsSerializer

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        """
        Массовое удаление тегов
        """
        ids = request.data.get('ids', [])
        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Оптимизированная проверка существования брендов
            existing_ids = set(Tag.objects.filter(id__in=ids).values_list('id', flat=True))
            missing_ids = set(ids) - existing_ids

            if missing_ids:
                return Response(
                    {
                        'detail': 'Некоторые объекты не найдены',
                        'missing_ids': list(missing_ids)
                    },
                    status=status.HTTP_404_NOT_FOUND
                )

            deleted_count, _ = Tag.objects.filter(id__in=ids).delete()
            print(deleted_count)
            return Response(
                {
                    'detail': f'Успешно удалено {deleted_count} тегов',
                    'deleted_ids': ids
                },
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class ProductDynamicParameters(viewsets.ModelViewSet):
    queryset = ProductDynamicParameterValue.objects.all()
    permission_classes = [AllowAny]
    serializer_class = ProductDynamicParameterValueSerializer

    @action(detail=False, methods=['post'])
    def update_order(self, request):
        try:
            order = request.data.get('order', [])
            print(f"Received order: {order}")  # Логирование
            for index, cat_id in enumerate(order, start=1):
                print(f"Updating category ID {cat_id} to position {index}")  # Логирование
                ProductDynamicParameterValue.objects.filter(id=cat_id).update(position=index)
            return Response({'status': 'success'}, status=status.HTTP_200_OK)
        except Exception as e:
            print(f"Error: {str(e)}")  # Логирование
            return Response({'status': 'error', 'message': str(e)}, status=status.HTTP_400_BAD_REQUEST)

class DynamicParameterViewSet(viewsets.ModelViewSet):  # Изменено на DynamicParameterViewSet
    queryset = DynamicParameter.objects.all()  # Убедитесь, что это правильный queryset
    permission_classes = [AllowAny]
    serializer_class = DynamicParameterSerializer

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])

        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Проверяем, что все ID существуют
            existing_count = self.queryset.filter(id__in=ids).count()
            if existing_count != len(ids):
                return Response(
                    {'detail': 'Некоторые объекты не найдены'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Массовое удаление
            deleted_count, _ = self.queryset.filter(id__in=ids).delete()

            return Response(
                {'detail': f'Успешно удалено {deleted_count} объектов'},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class DynamicParameterTypeViewSet(viewsets.ModelViewSet):  # Изменено на DynamicParameterViewSet
    queryset = DynemicParametrType.objects.all()  # Убедитесь, что это правильный queryset
    permission_classes = [AllowAny]
    serializer_class = DynemicParametrTypeSerializer
    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])

        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Проверяем, что все ID существуют
            existing_count = self.queryset.filter(id__in=ids).count()
            if existing_count != len(ids):
                return Response(
                    {'detail': 'Некоторые объекты не найдены'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Массовое удаление
            deleted_count, _ = self.queryset.filter(id__in=ids).delete()

            return Response(
                {'detail': f'Успешно удалено {deleted_count} объектов'},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class GroupAttributeViewSet(viewsets.ModelViewSet):
    queryset = GroupAttribute
    serializer_class = GroupAttributeSerializer
    permission_classes = [AllowAny]
@method_decorator(csrf_exempt, name='dispatch')
class ProductCreateAPIView(APIView):
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        try:
            print(request.data)
            product_id = request.data.get('id')  # Для обновления существующего продукта
            is_update = product_id is not None

            # Получаем или создаем продукт
            if is_update:
                try:
                    product = Product.objects.get(id=product_id)
                    print(f'продукт получен {product}')
                    product_attribute = ProductDynamicAttributeValue(product=product)
                except Product.DoesNotExist:
                    print(f'продукт не найден')
                    return Response({'success': False, 'error': 'Product not found'}, status=404)
            else:
                product = Product()
                product_attribute = ProductDynamicAttributeValue()
                print(f'продукт создан')

            # Обновляем основные поля
            product.name = request.data.get('name', product.name)
            print(f'успешно обновлено {product.name}')
            product.article = request.data.get('article', product.article)
            print(f'успешно обновлено {product.article}')
            product.slug = request.data.get('slug', product.slug)
            print(f'успешно обновлено {product.slug}')
            product.price = float(request.data.get('price', product.price or 0))
            product.discount = int(request.data.get('discount', product.discount or 0))
            hit = request.POST.get('hit')
            sale = request.POST.get('sale')
            # Преобразование строк в булевы значения
            if hit is not None:
                if hit.lower() == 'true':
                    hit = True
                elif hit.lower() == 'false':
                    hit = False
                else:
                    hit = None  # Если значение не 'true' и не 'false', устанавливаем None
            if sale is not None:
                if sale.lower() == 'true':
                    sale = True
                elif sale.lower() == 'false':
                    sale = False
                else:
                    sale = None

            if 'price_on_request' in request.data:
                if request.data.get('price_on_request').lower() == 'true':
                    product.price_on_request = True
                elif request.data.get('price_on_request').lower() == 'false':
                    product.price_on_request = False

            product.hit = hit
            product.sale = sale
            print(f'успешно обновлено {product.price}')
            content_data = request.data.get('content', product.content)
            if isinstance(content_data, str):
                try:
                    content_data = json.loads(content_data)
                except json.JSONDecodeError:
                    pass  # или логировать ошибку
            # product.content = content_data
            product.content = content_data
            print(f'успешно обновлено {product.content}')
            product.seo_title = request.data.get('seo_title', product.seo_title)
            print(f'успешно обновлено {product.seo_title}')
            product.seo_description = request.data.get('seo_description', product.seo_description)
            print(f'успешно обновлено {product.seo_description}')
            product.seo_keywords = request.data.get('seo_keywords', product.seo_keywords)
            print(f'успешно обновлено {product.seo_keywords}')
            product.seo_tags = request.data.get('seo_tags', product.seo_tags)
            print(f'успешно обновлено {product.seo_tags}')
            print(f'save_image')
            product.save()
            if 'product_groups_value' in request.data:
                group = ProductGroup.objects.get(article=request.data.get('product_groups_value'))
                print(f'Группа найдена: {group}')
                group.products.add(product)
                print(f'Группа присвоена: {group}')

            # Сохраняем продукт перед созданием атрибута
            product.save()
            print(f'Продукт сохранен с ID: {product.id}')
            print(f"печатаю переменную {request.data.get('save_image')}")

            # Создаем или обновляем атрибут продукта
            if 'save_image' in request.data:
                attribute_data = {
                    'product': product,
                }
                print(f'save_image')
            else:
                attribute_data = {
                    'product': product,
                    'image': request.FILES.get('attribute_image')
                }
                print(f'no save_image')

            # Получаем параметр и значение, если они указаны
            if 'attribute_value' in request.data:
                try:
                    value = DynemicParametrType.objects.get(name=str(request.data.get('attribute_value')))
                    attribute_data['dynamic_parameter'] = value
                except DynemicParametrType.DoesNotExist:
                    return Response({'success': False, 'error': 'DynemicParametrType not found'}, status=400)

            # Создаем или обновляем атрибут
            if is_update:
                product_attribute, created = ProductDynamicAttributeValue.objects.get_or_create(product=product)

                if 'attribute_value' in request.data:
                    value = DynemicParametrType.objects.get(name=str(request.data.get('attribute_value')))
                    product_attribute.dynamic_parameter = value
                if 'attribute_name' in request.data:
                    name = DynamicParameter.objects.get(name=str(request.data.get('attribute_name')))
                    product_attribute.dynamic_attribute = name

                if 'save_image' in request.data:
                    pass
                else:
                    product_attribute.image = request.FILES.get('attribute_image')
                product_attribute.save()

            else:
                product_attribute, created = ProductDynamicAttributeValue.objects.get_or_create(product=product)

                if 'attribute_value' in request.data:
                    value = DynemicParametrType.objects.get(name=str(request.data.get('attribute_value')))
                    product_attribute.dynamic_parameter = value
                if 'attribute_name' in request.data:
                    name = DynamicParameter.objects.get(name=str(request.data.get('attribute_name')))
                    product_attribute.dynamic_attribute = name

                if 'save_image' in request.data:
                    pass
                else:
                    product_attribute.image = request.FILES.get('attribute_image')
                product_attribute.save()


            # Обработка ForeignKey полей
            if 'manufacturer' in request.data:
                manufacturer_id = int(request.data.get('manufacturer', 0))
                try:
                    product.manufacturer = Manufacturer.objects.get(id=manufacturer_id)
                    print(f'product.manufacturer: {product.manufacturer}')
                except Manufacturer.DoesNotExist:
                    return Response({'success': False, 'error': 'Manufacturer not found'}, status=400)

            if 'brand' in request.data:
                brand_id = int(request.data.get('brand', 0))
                try:
                    product.brand = Brand.objects.get(id=brand_id)
                    print(f'product.brand: {product.brand}')
                except Brand.DoesNotExist:
                    return Response({'success': False, 'error': 'Brand not found'}, status=400)

            if 'sub_subcategory' in request.data:
                sub_subcategory_value = request.data.get('sub_subcategory')

                # Проверяем, что значение не пустое: не '', не None, не [], не ['']
                if sub_subcategory_value and sub_subcategory_value != ['']:
                    try:
                        sub_subcategory_id = int(sub_subcategory_value)
                        product.sub_subcategory = Subsubcategory.objects.get(id=sub_subcategory_id)
                        print(f'product.sub_subcategory: {product.sub_subcategory}')
                    except (ValueError, Subsubcategory.DoesNotExist):
                        return Response({'success': False, 'error': 'sub_subcategory not found'}, status=400)


            if 'question_answer' in request.data:
                try:
                    qa_raw = request.data.get('question_answer')

                    # Если пришло строкой (FormData)
                    if isinstance(qa_raw, str):
                        qa_list = json.loads(qa_raw)
                    else:
                        qa_list = qa_raw

                    if not isinstance(qa_list, list):
                        return Response(
                            {'success': False, 'error': 'question_answer must be a list'},
                            status=400
                        )

                    # Удаляем старые FAQ у товара
                    FAQItem.objects.filter(item=product).delete()

                    # Создаём новые
                    faq_objects = []
                    for qa in qa_list:
                        question = qa.get('question')
                        answer = qa.get('answer')

                        if not question or not answer:
                            continue

                        faq_objects.append(
                            FAQItem(
                                item=product,
                                question=question,
                                answer=answer
                            )
                        )

                    FAQItem.objects.bulk_create(faq_objects)

                except json.JSONDecodeError:
                    return Response(
                        {'success': False, 'error': 'Invalid JSON in question_answer'},
                        status=400
                    )


            # Обновляем основное изображение
            if 'image' in request.FILES:
                product.image = request.FILES['image']
                print(f'product.image: {product.image}')

            product.save()
            print(f'product.save(): product.save()')

            # 1. Получаем список переданных ID существующих изображений
            existing_images_ids = []
            for key in request.data:
                if key.startswith('existing_images['):
                    existing_images_ids.append(int(request.data[key]))

            # 2. Удаляем изображения, которые есть у товара, но не пришли в запросе
            ProductImage.objects.filter(product=product).exclude(id__in=existing_images_ids).delete()

            # 3. Добавляем новые изображения (только если они еще не были сохранены)
            if hasattr(request, 'FILES'):
                for key, file in request.FILES.items():
                    if key.startswith('new_images['):
                        # Проверяем, не было ли это изображение уже сохранено
                        if not ProductImage.objects.filter(product=product, image__endswith=file.name).exists():
                            ProductImage.objects.create(product=product, image=file)

            # --- ДОКУМЕНТЫ: добавить/обновить ------------------------------------------
            print("FILES DEBUG:")
            for key, f in request.FILES.items():
                print(f"  key={key}, name={f.name}, size={f.size}, content_type={f.content_type}")
            # 1) Удаление по списку (если редактирование): deleted_docs[]=ID
            deleted_ids = [int(i) for i in request.data.getlist('deleted_docs[]') if str(i).isdigit()]
            if deleted_ids:
                ProductDocument.objects.filter(product=product, id__in=deleted_ids).delete()

            # 2) Сохранение/обновление существующих по id (опционально):
            # existing_docs[0][id], existing_docs[0][name]
            # Если не планируешь редактировать имена существующих — блок можно пропустить.
            existing_map = {}
            for key in request.data.keys():
                if key.startswith('existing_docs[') and key.endswith('][id]'):
                    idx = key.split('[')[1].split(']')[0]
                    existing_map[idx] = {'id': request.data.get(key)}

            for idx, data in existing_map.items():
                doc_id = data['id']
                name_key = f'existing_docs[{idx}][name]'
                new_name = request.data.get(name_key, '').strip()
                try:
                    pd = ProductDocument.objects.get(id=doc_id, product=product)
                    if new_name:
                        pd.name = new_name
                        pd.save()
                except ProductDocument.DoesNotExist:
                    pass

            # 3) Новые документы: documents[0][name], documents[0][file]
            new_docs = {}
            for key in request.data.keys():
                # собираем индексы по name
                if key.startswith('documents[') and key.endswith('][name]'):
                    idx = key.split('[')[1].split(']')[0]
                    new_docs[idx] = {'name': request.data.get(key, '').strip()}

            # важный момент: файлы лежат в request.FILES
            for key, f in request.FILES.items():
                if key.startswith('documents[') and key.endswith('][file]'):
                    idx = key.split('[')[1].split(']')[0]
                    if idx not in new_docs:
                        new_docs[idx] = {}
                    new_docs[idx]['file'] = f

            # валидация имени как ОБЯЗАТЕЛЬНОГО поля и сохранение
            for idx, payload in sorted(new_docs.items(), key=lambda x: int(x[0]) if str(x[0]).isdigit() else 0):
                doc_name = (payload.get('name') or '').strip()
                file_obj = payload.get('file')

                if not file_obj:
                    continue  # файл обязателен для нового документа

                if not doc_name:
                    return Response(
                        {'success': False, 'error': f'Имя документа documents[{idx}][name] обязательно'},
                        status=400
                    )

                ProductDocument.objects.create(
                    product=product,
                    name=doc_name,  # <-- имя документа отдельное
                    file=file_obj
                )
            # --- /ДОКУМЕНТЫ -------------------------------------------------------------
            # Обновляем "с этим товаром покупают"
            if 'recommended_products[]' in request.data:
                try:
                    rec_ids = [int(i) for i in request.data.getlist('recommended_products[]') if str(i).isdigit()]
                    product.recommended_products.set(rec_ids)  # обновляем связи
                    print(f"recommended_products обновлены: {rec_ids}")
                except Exception as e:
                    print(f"Ошибка recommended_products: {e}")
            # Удалённые рекомендованные товары
            if 'removed_products[]' in request.data:
                try:
                    removed_ids = [int(i) for i in request.data.getlist('removed_products[]') if str(i).isdigit()]
                    if removed_ids:
                        product.recommended_products.remove(*removed_ids)
                    print(f"recommended_products удалены: {removed_ids}")
                except Exception as e:
                    print(f"Ошибка removed_products: {e}")
            # Обновление ManyToMany связей
            if 'subcategory' in request.data:
                subcategory_ids = [int(id) for id in request.data.getlist('subcategory') if str(id).isdigit()]
                product.subcategory.set(subcategory_ids)

            if 'category' in request.data:
                category_ids = [int(id) for id in request.data.getlist('category') if str(id).isdigit()]
                product.category.set(category_ids)

            if 'tags' in request.data:
                tags_ids = [int(id) for id in request.data.getlist('tags') if id.isdigit()]
                product.tags.set(tags_ids)


            # Обновление ценовых параметров
            price_fields = {
                'price_m2': 'м2',
                'price_m3': 'м3',
                'price_kg': 'кг',
                'price_li': 'л'
            }
            for field, name in price_fields.items():
                if field in request.data:
                    ProductPrices.objects.update_or_create(
                        name=name,
                        product=product,
                        defaults={'price': float(request.data.get(field, 0))}
                    )

            # Обновление динамических параметров
            if 'dynamic_parameters' in request.data:
                try:
                    # Сначала удаляем старые параметры при обновлении
                    if is_update:
                        ProductDynamicParameterValue.objects.filter(product=product).delete()

                    params_data = json.loads(request.data['dynamic_parameters']) if isinstance(
                        request.data['dynamic_parameters'], str) else request.data['dynamic_parameters']
                    for param in params_data:
                        characteristic, _ = DynamicParameter.objects.get_or_create(
                            name=param.get('characteristic', '').strip()
                        )

                        type_obj = None
                        if param.get('type'):
                            type_obj, _ = DynemicParametrType.objects.get_or_create(
                                name=param.get('type').strip()
                            )

                        ProductDynamicParameterValue.objects.create(
                            product=product,
                            dynamic_parameter=characteristic,
                            value=str(param.get('value', '')),
                            type=type_obj,
                            position=param.get('position', 0) or 0  # если не пришло — ставим 0
                        )
                except Exception as e:
                    print(f"Ошибка обработки dynamic_parameters: {e}")

            return Response({
                'success': True,
                'product_id': product.id,
                'action': 'updated' if is_update else 'created',
                'faq_count': product.faq.count(),
            }, status=200 if is_update else 201)

        except Exception as e:
            print('Ошибка при сохранении продукта:', str(e))
            return Response({'success': False, 'error': str(e)}, status=400)



class ProductEditViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = (
        Product.objects
        .select_related('brand', 'manufacturer', 'sub_subcategory')
        .prefetch_related(
            'faq',
            'images',
            'tags',
            'category',
            'subcategory',
            'recommended_products',
            'documents',
            'prices',
            'groups',
            'dynamic_parameter_values__dynamic_parameter',
            'dynamic_parameter_values__type',
        )
    )
    serializer_class = ProductEditSerializer


class BoothEditViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = Booth.objects.all()
    serializer_class = BoothSerializer

class BoothDetailViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    queryset = Booth.objects.all()
    serializer_class = BoothDetailSerializer
    lookup_field = 'slug'

class BoothEditSlugViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = Booth.objects.all()
    serializer_class = BoothSerializer
    lookup_field = 'slug'

class AttributesViewSet(viewsets.ModelViewSet):  # Изменено на DynamicParameterViewSet
    queryset = DynamicAttribute.objects.all()  # Убедитесь, что это правильный queryset
    permission_classes = [AllowAny]
    serializer_class = DynamicAttributeSerializer

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])

        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Проверяем, что все ID существуют
            existing_count = self.queryset.filter(id__in=ids).count()
            if existing_count != len(ids):
                return Response(
                    {'detail': 'Некоторые объекты не найдены'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Массовое удаление
            deleted_count, _ = self.queryset.filter(id__in=ids).delete()

            return Response(
                {'detail': f'Успешно удалено {deleted_count} объектов'},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class ProductGroupViewSet(viewsets.ModelViewSet):  # Изменено на DynamicParameterViewSet
    queryset = ProductGroup.objects.all()
    permission_classes = [AllowAny]
    serializer_class = ProductGroupSerializer

    def list(self, request, *args, **kwargs):
        if request.query_params.get('compact') in ('1', 'true'):
            rows = ProductGroup.objects.only('id', 'name', 'article').order_by('article')
            return Response(ProductGroupLightSerializer(rows, many=True).data)
        return super().list(request, *args, **kwargs)

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])

        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Проверяем, что все ID существуют
            existing_count = self.queryset.filter(id__in=ids).count()
            if existing_count != len(ids):
                return Response(
                    {'detail': 'Некоторые объекты не найдены'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Массовое удаление
            deleted_count, _ = self.queryset.filter(id__in=ids).delete()

            return Response(
                {'detail': f'Успешно удалено {deleted_count} объектов'},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['GET'])
    def check_article(self, request):
        """
        Проверка уникальности article
        Пример запроса: /api/products/check_article/?article=test-slug
        """
        article = request.query_params.get('article', '').strip()
        if not article:
            return Response(
                {'detail': 'Параметр article обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = ProductGroup.objects.filter(article=article).exists()

        # При обновлении бренда исключаем текущий бренд из проверки
        if 'exclude' in request.query_params:
            exists = ProductGroup.objects.filter(article=article).exclude(id=request.query_params['exclude']).exists()

        return Response({
            'exists': exists,
            'article': article,
            'message': 'Продукт с таким article уже существует' if exists else 'article доступен'
        })



class BoothsGroupsAPIView(viewsets.ModelViewSet):  # Изменено на DynamicParameterViewSet
    queryset = BoothGroup.objects.all()
    permission_classes = [AllowAny]
    serializer_class = BoothGroupSerializer

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])

        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Проверяем, что все ID существуют
            existing_count = self.queryset.filter(id__in=ids).count()
            if existing_count != len(ids):
                return Response(
                    {'detail': 'Некоторые объекты не найдены'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Массовое удаление
            deleted_count, _ = self.queryset.filter(id__in=ids).delete()

            return Response(
                {'detail': f'Успешно удалено {deleted_count} объектов'},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['GET'])
    def check_article(self, request):
        """
        Проверка уникальности article
        Пример запроса: /api/products/check_article/?article=test-slug
        """
        article = request.query_params.get('article', '').strip()
        if not article:
            return Response(
                {'detail': 'Параметр article обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = BoothGroup.objects.filter(article=article).exists()

        # При обновлении бренда исключаем текущий бренд из проверки
        if 'exclude' in request.query_params:
            exists = BoothGroup.objects.filter(article=article).exclude(id=request.query_params['exclude']).exists()

        return Response({
            'exists': exists,
            'article': article,
            'message': 'Продукт с таким article уже существует' if exists else 'article доступен'
        })







@method_decorator(csrf_exempt, name='dispatch')
class ProductGroupCreateAPIView(APIView):
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        try:
            print("POST DATA:", request.data)

            group_id = request.data.get('id')
            is_update = bool(group_id)

            # Получаем или создаём группу
            if is_update:
                try:
                    product_group = ProductGroup.objects.get(id=int(group_id))
                    print(f'Группа обновляется: {product_group}')
                except ProductGroup.DoesNotExist:
                    return Response({'success': False, 'error': 'ProductGroup not found'}, status=404)
            else:
                product_group = ProductGroup()
                print('Создаётся новая группа продуктов')

            # Обновляем основные поля
            product_group.name = request.data.get('name', product_group.name)
            product_group.article = request.data.get('article', product_group.article)
            product_group.save()

            # === Обновляем ManyToMany (products) ===
            if 'product_for_group[]' in request.data:
                try:
                    rec_ids = [int(i) for i in request.data.getlist('product_for_group[]') if str(i).isdigit()]
                    product_group.products.set(rec_ids)
                    print(f"Products обновлены: {rec_ids}")
                except Exception as e:
                    print(f"Ошибка при обновлении products: {e}")

            if 'removed_products[]' in request.data:
                try:
                    removed_ids = [int(i) for i in request.data.getlist('removed_products[]') if str(i).isdigit()]
                    if removed_ids:
                        product_group.products.remove(*removed_ids)
                    print(f"Products удалены: {removed_ids}")
                except Exception as e:
                    print(f"Ошибка при удалении products: {e}")

            # === Обновление динамических параметров ===
            if 'dynamic_parameters' in request.data:
                try:
                    if is_update:
                        GroupAttribute.objects.filter(group=product_group).delete()

                    params_data = request.data['dynamic_parameters']
                    if isinstance(params_data, str):
                        params_data = json.loads(params_data)

                    for param in params_data:
                        characteristic, _ = DynamicParameter.objects.get_or_create(
                            name=param.get('characteristic', '').strip()
                        )

                        type_obj = None
                        if param.get('type'):
                            type_obj, _ = DynemicParametrType.objects.get_or_create(
                                name=param.get('type').strip()
                            )

                        GroupAttribute.objects.create(
                            group=product_group,
                            dynamic_parameter=characteristic,
                            value=str(param.get('value', '')),
                            type=type_obj
                        )
                except Exception as e:
                    print(f"Ошибка обработки dynamic_parameters: {e}")

            return Response({
                'success': True,
                'group_id': product_group.id,
            }, status=200)

        except Exception as e:
            print('Ошибка при сохранении группы товаров:', str(e))
            return Response({'success': False, 'error': str(e)}, status=400)

# @method_decorator(csrf_exempt, name='dispatch')
# class ProductGroupCreateAPIView(APIView):
#     parser_classes = [MultiPartParser, FormParser]
#     permission_classes = [AllowAny]
#
#     def post(self, request, *args, **kwargs):
#         try:
#             print(request.data)
#             group_id = request.data.get('id')
#             is_update = group_id is not None
#
#             # Получаем или создаем продукт
#             if is_update:
#                 try:
#                     group_id = int(group_id)  # Преобразуем только если group_id не None
#                     product_group = ProductGroup.objects.get(id=group_id)
#                     print(f'продукт получен {product_group}')
#                 except ProductGroup.DoesNotExist:
#                     print(f'продукт не найден')
#                     return Response({'success': False, 'error': 'Product not found'}, status=404)
#             else:
#                 product_group = ProductGroup()
#                 print(f'группа продуктов создана')
#
#             print(request.data)
#             # Обновляем основные поля
#             product_group.name = request.data.get('name')
#             product_group.article = request.data.get('article', product_group.article)
#
#
#             # Обработка ForeignKey полей
#             # if 'dynamic_attribute_id' in request.data and request.data.get('dynamic_attribute_id') is not None:
#             #     dynamic_attribute_id = int(request.data.get('dynamic_attribute_id'))
#             #     try:
#             #         product_group.dynamic_attribute = DynamicParameter.objects.get(id=dynamic_attribute_id)
#             #     except DynamicParameter.DoesNotExist:
#             #         return Response({'success': False, 'error': 'DynamicParameter not found'}, status=400)
#
#             product_group.save()
#
#             # Обновляем "с этим товаром покупают"
#             if 'product_for_group[]' in request.data:
#                 try:
#                     rec_ids = [int(i) for i in request.data.getlist('product_for_group[]') if str(i).isdigit()]
#                     product_group.products.set(rec_ids) # тут должны быть ManyToMany
#                     print(f"product_for_group обновлены: {rec_ids}")
#                 except Exception as e:
#                     print(f"Ошибка product_for_group: {e}")
#
#             product_group.save()
#
#             # Удалённые рекомендованные товары
#             if 'removed_products[]' in request.data:
#                 try:
#                     removed_ids = [int(i) for i in request.data.getlist('removed_products[]') if str(i).isdigit()]
#                     if removed_ids:
#                         product_group.products.remove(*removed_ids) # тут должны быть ManyToMany
#                     print(f"product_for_group удалены: {removed_ids}")
#                 except Exception as e:
#                     print(f"Ошибка removed_products: {e}")
#
#             product_group.save()
#
#
#             # Обновление динамических параметров и присвоение их группе
#             if 'dynamic_parameters' in request.data:
#                 try:
#                     # Сначала удаляем старые параметры при обновлении
#                     if is_update:
#                         GroupAttribute.objects.filter(product=product_group).delete()
#
#                     params_data = json.loads(request.data['dynamic_parameters']) if isinstance(
#                         request.data['dynamic_parameters'], str) else request.data['dynamic_parameters']
#                     for param in params_data:
#                         characteristic, _ = DynamicParameter.objects.get_or_create(
#                             name=param.get('characteristic', '').strip()
#                         )
#
#                         type_obj = None
#                         if param.get('type'):
#                             type_obj, _ = DynemicParametrType.objects.get_or_create(
#                                 name=param.get('type').strip()
#                             )
#
#                         GroupAttribute.objects.create(
#                             product=product_group,
#                             dynamic_parameter=characteristic,
#                             value=str(param.get('value', '')),
#                             type=type_obj
#                         )
#                 except Exception as e:
#                     print(f"Ошибка обработки dynamic_parameters: {e}")
#
#             return Response({
#                 'success': True,
#                 'product_id': product_group.id,
#             }, status=200)
#         except Exception as e:
#             print('Ошибка при сохранении группы товаров:', str(e))
#             return Response({'success': False, 'error': str(e)}, status=400)

@method_decorator(csrf_exempt, name='dispatch')
class BoothGroupAPIView(APIView):
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        try:
            print("POST DATA:", request.data)

            group_id = request.data.get('id')
            is_update = bool(group_id)

            # Получаем или создаём группу
            if is_update:
                try:
                    booth_group = BoothGroup.objects.get(id=int(group_id))
                    print(f'Группа обновляется: {booth_group}')
                except BoothGroup.DoesNotExist:
                    return Response({'success': False, 'error': 'ProductGroup not found'}, status=404)
            else:
                booth_group = BoothGroup()
                print('Создаётся новая группа продуктов')

            # Обновляем основные поля
            booth_group.name = request.data.get('name', booth_group.name)
            booth_group.article = request.data.get('article', booth_group.article)
            booth_group.save()

            # === Обновляем ManyToMany (products) ===
            if 'product_for_group[]' in request.data:
                try:
                    rec_ids = [int(i) for i in request.data.getlist('product_for_group[]') if str(i).isdigit()]
                    booth_group.booths.set(rec_ids)
                    print(f"Products обновлены: {rec_ids}")
                except Exception as e:
                    print(f"Ошибка при обновлении products: {e}")

            if 'removed_products[]' in request.data:
                try:
                    removed_ids = [int(i) for i in request.data.getlist('removed_products[]') if str(i).isdigit()]
                    if removed_ids:
                        booth_group.booths.remove(*removed_ids)
                    print(f"Products удалены: {removed_ids}")
                except Exception as e:
                    print(f"Ошибка при удалении products: {e}")

            # === Обновление динамических параметров ===
            if 'dynamic_parameters' in request.data:
                try:
                    if is_update:
                        GroupAttribute.objects.filter(group=booth_group).delete()

                    params_data = request.data['dynamic_parameters']
                    if isinstance(params_data, str):
                        params_data = json.loads(params_data)

                    for param in params_data:
                        characteristic, _ = DynamicParameter.objects.get_or_create(
                            name=param.get('characteristic', '').strip()
                        )

                        type_obj = None
                        if param.get('type'):
                            type_obj, _ = DynemicParametrType.objects.get_or_create(
                                name=param.get('type').strip()
                            )

                        GroupAttribute.objects.create(
                            group=booth_group,
                            dynamic_parameter=characteristic,
                            value=str(param.get('value', '')),
                            type=type_obj
                        )
                except Exception as e:
                    print(f"Ошибка обработки dynamic_parameters: {e}")

            return Response({
                'success': True,
                'group_id': booth_group.id,
            }, status=200)

        except Exception as e:
            print('Ошибка при сохранении группы товаров:', str(e))
            return Response({'success': False, 'error': str(e)}, status=400)

class ProductDynamicAttributeViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    queryset = ProductDynamicAttributeValue.objects.all()
    serializer_class = ProductDynamicAttributeValueSerializer
    parser_classes = [MultiPartParser, JSONParser]

def unique_product_value(field_name, value, exclude_id=None, max_length=200):
    """Уникальный article/slug: пустое значение и коллизии получают суффикс -cN."""
    base = (str(value).strip() if value is not None else '') or 'copy'
    if len(base) > max_length:
        base = base[:max_length]

    def taken(candidate):
        qs = Product.objects.filter(**{field_name: candidate})
        if exclude_id:
            qs = qs.exclude(pk=exclude_id)
        return qs.exists()

    if not taken(base):
        return base

    i = 1
    while True:
        suffix = f'-c{i}'
        candidate = f'{base[:max_length - len(suffix)]}{suffix}'
        if not taken(candidate):
            return candidate
        i += 1


@method_decorator(csrf_exempt, name='dispatch')
class CopyProductCreateAPIView(APIView):
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        try:
            print(request.data.get('id'))
            print(request.data.get('article'))
            product_id = request.data.get('id')  # Для обновления существующего продукта
            is_update = product_id is not None

            is_copy = not is_update and 'copyitem' in request.data and 'old_item_id' in request.data

            # Получаем или создаем продукт
            if is_update:
                try:
                    product = Product.objects.get(id=product_id)
                    print(f'продукт получен {product}')
                except Product.DoesNotExist:
                    print(f'продукт не найден')
                    return Response({'success': False, 'error': 'Product not found'}, status=404)
            else:
                # Нельзя save() с пустым article: unique constraint products_product_article_key
                product = Product()
                product.name = request.data.get('name') or 'Копия товара'
                product.article = unique_product_value('article', request.data.get('article'))
                product.slug = unique_product_value('slug', request.data.get('slug'))
                product.save()

                print(f'продукт создан')

                # Копирование файлов из старого товара
                if is_copy:
                    old_product_id = request.data.get('old_item_id')
                    try:
                        old_product = Product.objects.get(id=old_product_id)

                        # 1. Копируем основное изображение (если нужно)
                        if old_product.image:
                            product.image = old_product.image
                            product.save()
                            print(f'Скопировано основное изображение')

                        # 3. Копируем изображения галереи (1 SQL запрос на изображение)
                        old_images = old_product.images.all()
                        for img in old_images:
                            ProductImage.objects.create(
                                product=product,
                                image=img.image,
                                # Копируем дополнительные поля если есть:
                                # order=img.order,
                                # is_main=img.is_main,
                            )

                        # 3. Копируем атрибуты (если нужно)
                        old_attributes = ProductDynamicAttributeValue.objects.filter(product_id=old_product_id)
                        for old_attr in old_attributes:
                            ProductDynamicAttributeValue.objects.create(
                                product=product,
                                dynamic_parameter=old_attr.dynamic_parameter,
                                dynamic_attribute=old_attr.dynamic_attribute,
                                image=old_attr.image  # Та же самая ссылка на файл
                            )
                        print(f'Скопировано {old_attributes.count()} атрибутов')

                    except Product.DoesNotExist:
                        print('Старый продукт не найден, копирование невозможно')
                else:
                    pass

            # Обновление ценовых параметров
            price_fields = {
                'price_m2': 'м2',
                'price_m3': 'м3',
                'price_kg': 'кг',
                'price_li': 'л'
            }
            for field, name in price_fields.items():
                if field in request.data:
                    ProductPrices.objects.get_or_create(
                        name=name,
                        product=product,
                        defaults={'price': float(request.data.get(field, 0))}
                    )

            # Обновляем основные поля
            product.name = request.data.get('name', product.name)
            print(f'успешно обновлено {product.name}')
            product.article = unique_product_value(
                'article',
                request.data.get('article') or product.article,
                exclude_id=product.id,
            )
            print(f'успешно обновлено {product.article}')
            product.slug = unique_product_value(
                'slug',
                request.data.get('slug') or product.slug,
                exclude_id=product.id,
            )
            print(f'успешно обновлено {product.slug}')
            product.price = float(request.data.get('price', product.price or 0))
            product.discount = int(request.data.get('discount', product.discount or 0))
            if 'price_on_request' in request.data:
                if request.data.get('price_on_request').lower() == 'true':
                    product.price_on_request = True
                elif request.data.get('price_on_request').lower() == 'false':
                    product.price_on_request = False
            hit = request.POST.get('hit')
            sale = request.POST.get('sale')
            # Преобразование строк в булевы значения
            if hit is not None:
                if hit.lower() == 'true':
                    hit = True
                elif hit.lower() == 'false':
                    hit = False
                else:
                    hit = None  # Если значение не 'true' и не 'false', устанавливаем None
            if sale is not None:
                if sale.lower() == 'true':
                    sale = True
                elif sale.lower() == 'false':
                    sale = False
                else:
                    sale = None
            product.hit = hit
            product.sale = sale
            print(f'успешно обновлено {product.price}')
            content_data = request.data.get('content', product.content)
            if isinstance(content_data, str):
                try:
                    content_data = json.loads(content_data)
                except json.JSONDecodeError:
                    pass  # или логировать ошибку
            # product.content = content_data
            product.content = content_data
            print(f'успешно обновлено {product.content}')
            product.seo_title = request.data.get('seo_title', product.seo_title)
            print(f'успешно обновлено {product.seo_title}')
            product.seo_description = request.data.get('seo_description', product.seo_description)
            print(f'успешно обновлено {product.seo_description}')
            product.seo_keywords = request.data.get('seo_keywords', product.seo_keywords)
            print(f'успешно обновлено {product.seo_keywords}')
            product.seo_tags = request.data.get('seo_tags', product.seo_tags)
            print(f'успешно обновлено {product.seo_tags}')
            print(f'save_image')
            if 'product_groups_value' in request.data:
                group = ProductGroup.objects.get(article=request.data.get('product_groups_value'))
                print(f'Группа найдена: {group}')
                group.products.add(product)
                # print(f'Группа присвоена: {product.group}')

            # Сохраняем продукт перед созданием атрибута
            product.save()
            print(f'Продукт сохранен с ID: {product.id}')
            print(f"печатаю переменную {request.data.get('save_image')}")

            # Создаем или обновляем атрибут продукта
            if 'save_image' in request.data:
                attribute_data = {
                    'product': product,
                }
                print(f'save_image')
            else:
                attribute_data = {
                    'product': product,
                    'image': request.FILES.get('attribute_image')
                }
                print(f'no save_image')

            # Получаем параметр и значение, если они указаны
            if 'attribute_value' in request.data:
                try:
                    value = DynemicParametrType.objects.get(name=str(request.data.get('attribute_value')))
                    attribute_data['dynamic_parameter'] = value
                except DynemicParametrType.DoesNotExist:
                    return Response({'success': False, 'error': 'DynemicParametrType not found'}, status=400)

            # Создаем или обновляем атрибут
            if is_update:
                product_attribute, created = ProductDynamicAttributeValue.objects.get_or_create(product=product)

                if 'attribute_value' in request.data:
                    value = DynemicParametrType.objects.get(name=str(request.data.get('attribute_value')))
                    product_attribute.dynamic_parameter = value
                if 'attribute_name' in request.data:
                    name = DynamicParameter.objects.get(name=str(request.data.get('attribute_name')))
                    product_attribute.dynamic_attribute = name

                if 'save_image' in request.data:
                    pass
                else:
                    product_attribute.image = request.FILES.get('attribute_image')
                product_attribute.save()

            else:
                product_attribute, created = ProductDynamicAttributeValue.objects.get_or_create(product=product)

                if 'attribute_value' in request.data:
                    value = DynemicParametrType.objects.get(name=str(request.data.get('attribute_value')))
                    product_attribute.dynamic_parameter = value
                if 'attribute_name' in request.data:
                    name = DynamicParameter.objects.get(name=str(request.data.get('attribute_name')))
                    product_attribute.dynamic_attribute = name

                if 'save_image' in request.data:
                    pass
                else:
                    product_attribute.image = request.FILES.get('attribute_image')
                product_attribute.save()


            # Обработка ForeignKey полей
            if 'manufacturer' in request.data:
                manufacturer_id = int(request.data.get('manufacturer', 0))
                try:
                    product.manufacturer = Manufacturer.objects.get(id=manufacturer_id)
                    print(f'product.manufacturer: {product.manufacturer}')
                except Manufacturer.DoesNotExist:
                    return Response({'success': False, 'error': 'Manufacturer not found'}, status=400)

            if 'brand' in request.data:
                brand_id = int(request.data.get('brand', 0))
                try:
                    product.brand = Brand.objects.get(id=brand_id)
                    print(f'product.brand: {product.brand}')
                except Brand.DoesNotExist:
                    return Response({'success': False, 'error': 'Brand not found'}, status=400)

            if 'sub_subcategory' in request.data:
                sub_subcategory_id = int(request.data.get('sub_subcategory', 0))
                try:
                    product.sub_subcategory = Subsubcategory.objects.get(id=sub_subcategory_id)
                    print(f'sub_subcategory.sub_subcategory: {product.sub_subcategory}')
                except Subsubcategory.DoesNotExist:
                    return Response({'success': False, 'error': 'sub_subcategory not found'}, status=400)

            if 'question_answer' in request.data:
                try:
                    qa_raw = request.data.get('question_answer')

                    # Если пришло строкой (FormData)
                    if isinstance(qa_raw, str):
                        qa_list = json.loads(qa_raw)
                    else:
                        qa_list = qa_raw

                    if not isinstance(qa_list, list):
                        return Response(
                            {'success': False, 'error': 'question_answer must be a list'},
                            status=400
                        )

                    # Удаляем старые FAQ у товара
                    FAQItem.objects.filter(item=product).delete()

                    # Создаём новые
                    faq_objects = []
                    for qa in qa_list:
                        question = qa.get('question')
                        answer = qa.get('answer')

                        if not question or not answer:
                            continue

                        faq_objects.append(
                            FAQItem(
                                item=product,
                                question=question,
                                answer=answer
                            )
                        )

                    FAQItem.objects.bulk_create(faq_objects)

                except json.JSONDecodeError:
                    return Response(
                        {'success': False, 'error': 'Invalid JSON in question_answer'},
                        status=400
                    )


            # Обновляем основное изображение
            if 'image' in request.FILES:
                product.image = request.FILES['image']
                print(f'product.image: {product.image}')

            product.save()
            print(f'product.save(): product.save()')

            # 1. Получаем список переданных ID существующих изображений
            existing_images_ids = []
            for key in request.data:
                if key.startswith('existing_images['):
                    existing_images_ids.append(int(request.data[key]))



            if is_copy:
                pass
            else:
                # 2. Удаляем изображения, которые есть у товара, но не пришли в запросе
                ProductImage.objects.filter(product=product).exclude(id__in=existing_images_ids).delete()

                # 3. Добавляем новые изображения (только если они еще не были сохранены)
                if hasattr(request, 'FILES'):
                    for key, file in request.FILES.items():
                        if key.startswith('new_images['):
                            # Проверяем, не было ли это изображение уже сохранено
                            if not ProductImage.objects.filter(product=product, image__endswith=file.name).exists():
                                ProductImage.objects.create(product=product, image=file)



                # Обновление ManyToMany связей
            if 'subcategory' in request.data:
                subcategory_ids = [int(id) for id in request.data.getlist('subcategory') if str(id).isdigit()]
                product.subcategory.set(subcategory_ids)

            if 'category' in request.data:
                category_ids = [int(id) for id in request.data.getlist('category') if str(id).isdigit()]
                product.category.set(category_ids)

            if 'tags' in request.data:
                tags_ids = [int(id) for id in request.data.getlist('tags') if id.isdigit()]
                product.tags.set(tags_ids)


            # --- ДОКУМЕНТЫ: добавить/обновить ------------------------------------------
            print("FILES DEBUG:")
            for key, f in request.FILES.items():
                print(f"  key={key}, name={f.name}, size={f.size}, content_type={f.content_type}")
            # 1) Удаление по списку (если редактирование): deleted_docs[]=ID
            deleted_ids = [int(i) for i in request.data.getlist('deleted_docs[]') if str(i).isdigit()]
            if deleted_ids:
                ProductDocument.objects.filter(product=product, id__in=deleted_ids).delete()

            # 2) Сохранение/обновление существующих по id (опционально):
            # existing_docs[0][id], existing_docs[0][name]
            # Если не планируешь редактировать имена существующих — блок можно пропустить.
            existing_map = {}
            for key in request.data.keys():
                if key.startswith('existing_docs[') and key.endswith('][id]'):
                    idx = key.split('[')[1].split(']')[0]
                    existing_map[idx] = {'id': request.data.get(key)}

            for idx, data in existing_map.items():
                doc_id = data['id']
                name_key = f'existing_docs[{idx}][name]'
                new_name = request.data.get(name_key, '').strip()
                try:
                    pd = ProductDocument.objects.get(id=doc_id, product=product)
                    if new_name:
                        pd.name = new_name
                        pd.save()
                except ProductDocument.DoesNotExist:
                    pass

            # 3) Новые документы: documents[0][name], documents[0][file]
            new_docs = {}
            for key in request.data.keys():
                # собираем индексы по name
                if key.startswith('documents[') and key.endswith('][name]'):
                    idx = key.split('[')[1].split(']')[0]
                    new_docs[idx] = {'name': request.data.get(key, '').strip()}

            # важный момент: файлы лежат в request.FILES
            for key, f in request.FILES.items():
                if key.startswith('documents[') and key.endswith('][file]'):
                    idx = key.split('[')[1].split(']')[0]
                    if idx not in new_docs:
                        new_docs[idx] = {}
                    new_docs[idx]['file'] = f

            # валидация имени как ОБЯЗАТЕЛЬНОГО поля и сохранение
            for idx, payload in sorted(new_docs.items(), key=lambda x: int(x[0]) if str(x[0]).isdigit() else 0):
                doc_name = (payload.get('name') or '').strip()
                file_obj = payload.get('file')

                if not file_obj:
                    continue  # файл обязателен для нового документа

                if not doc_name:
                    return Response(
                        {'success': False, 'error': f'Имя документа documents[{idx}][name] обязательно'},
                        status=400
                    )

                ProductDocument.objects.create(
                    product=product,
                    name=doc_name,  # <-- имя документа отдельное
                    file=file_obj
                )
            # --- /ДОКУМЕНТЫ -------------------------------------------------------------
            # Обновляем "с этим товаром покупают"
            if 'recommended_products[]' in request.data:
                try:
                    rec_ids = [int(i) for i in request.data.getlist('recommended_products[]') if str(i).isdigit()]
                    product.recommended_products.set(rec_ids)  # обновляем связи
                    print(f"recommended_products обновлены: {rec_ids}")
                except Exception as e:
                    print(f"Ошибка recommended_products: {e}")
            # Удалённые рекомендованные товары
            if 'removed_products[]' in request.data:
                try:
                    removed_ids = [int(i) for i in request.data.getlist('removed_products[]') if str(i).isdigit()]
                    if removed_ids:
                        product.recommended_products.remove(*removed_ids)
                    print(f"recommended_products удалены: {removed_ids}")
                except Exception as e:
                    print(f"Ошибка removed_products: {e}")


            # Обновление ценовых параметров
            price_fields = {
                'price_m2': 'м2',
                'price_m3': 'м3',
                'price_kg': 'кг',
                'price_li': 'л'
            }
            for field, name in price_fields.items():
                if field in request.data:
                    ProductPrices.objects.update_or_create(
                        name=name,
                        product=product,
                        defaults={'price': float(request.data.get(field, 0))}
                    )

            # Обновление динамических параметров
            if 'dynamic_parameters' in request.data:
                try:
                    # Сначала удаляем старые параметры при обновлении
                    if is_update:
                        ProductDynamicParameterValue.objects.filter(product=product).delete()

                    params_data = json.loads(request.data['dynamic_parameters']) if isinstance(
                        request.data['dynamic_parameters'], str) else request.data['dynamic_parameters']
                    for param in params_data:
                        characteristic, _ = DynamicParameter.objects.get_or_create(
                            name=param.get('characteristic', '').strip()
                        )

                        type_obj = None
                        if param.get('type'):
                            type_obj, _ = DynemicParametrType.objects.get_or_create(
                                name=param.get('type').strip()
                            )

                        ProductDynamicParameterValue.objects.create(
                            product=product,
                            dynamic_parameter=characteristic,
                            value=str(param.get('value', '')),
                            type=type_obj,
                            position=param.get('position', 0) or 0  # если не пришло — ставим 0
                        )
                except Exception as e:
                    print(f"Ошибка обработки dynamic_parameters: {e}")

            return Response({
                'success': True,
                'product_id': product.id,
                'action': 'updated' if is_update else 'created'
            }, status=200 if is_update else 201)

        except Exception as e:
            print('Ошибка при сохранении продукта:', str(e))
            return Response({'success': False, 'error': str(e)}, status=400)



# class DocumentsViewSet(viewsets.ModelViewSet):
#     queryset = Document.objects.all()
#     permission_classes = [AllowAny]
#     serializer_class = DocumentSerializer
#
#     @action(detail=False, methods=['DELETE'])
#     def bulk_delete(self, request):
#         ids = request.data.get('ids', [])
#
#         if not ids:
#             return Response(
#                 {'detail': 'Не предоставлены ID для удаления'},
#                 status=status.HTTP_400_BAD_REQUEST
#             )
#
#         try:
#             # Проверяем, что все ID существуют
#             existing_count = self.queryset.filter(id__in=ids).count()
#             if existing_count != len(ids):
#                 return Response(
#                     {'detail': 'Некоторые объекты не найдены'},
#                     status=status.HTTP_404_NOT_FOUND
#                 )
#
#             # Массовое удаление
#             deleted_count, _ = self.queryset.filter(id__in=ids).delete()
#
#             return Response(
#                 {'detail': f'Успешно удалено {deleted_count} объектов'},
#                 status=status.HTTP_200_OK
#             )
#
#         except Exception as e:
#             return Response(
#                 {'detail': f'Ошибка при удалении: {str(e)}'},
#                 status=status.HTTP_500_INTERNAL_SERVER_ERROR
#             )


class DocumentsViewSet(viewsets.ModelViewSet):
    queryset = Document.objects.all()
    permission_classes = [AllowAny]
    serializer_class = DocumentSerializer

    def get_queryset(self):
        queryset = super().get_queryset()

        # Применяем фильтры только при list
        if self.action == 'list':
            brand = self.request.query_params.get('brand')
            category = self.request.query_params.get('category')
            use_or = self.request.query_params.get('or') == 'true'

            if brand and category:
                if use_or:
                    queryset = queryset.filter(Q(brand_id=brand) | Q(category_id=category))
                else:
                    queryset = queryset.filter(brand_id=brand, category_id=category)
            elif brand:
                queryset = queryset.filter(brand_id=brand)
            elif category:
                queryset = queryset.filter(category_id=category)

        return queryset

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser
from django.core.exceptions import ObjectDoesNotExist
from .models import Document, Brand, Category
from .serializers import DocumentSerializer

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser
from django.core.exceptions import ObjectDoesNotExist
from .models import Document, Brand, Category
import os


class DocumentAPIView(APIView):
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [AllowAny]

    # Создание документа (POST)
    def post(self, request, *args, **kwargs):
        try:
            # Проверка обязательных полей
            if not request.data.get('name'):
                return Response(
                    {'error': 'Поле "name" обязательно для заполнения'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if not request.FILES.get('document'):
                return Response(
                    {'error': 'Файл документа обязателен'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Получаем данные из запроса
            name = request.data['name']
            document_file = request.FILES['document']
            brand_id = request.data.get('brand')
            category_id = request.data.get('category')

            # Валидация файла
            valid_extensions = ['.jpg', '.jpeg', '.png', '.pdf', '.doc', '.docx']
            file_ext = os.path.splitext(document_file.name)[1].lower()

            if file_ext not in valid_extensions:
                return Response(
                    {'error': 'Неподдерживаемый формат файла. Разрешены: JPG, PNG, PDF, DOC'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Получаем связанные объекты
            brand = None
            if brand_id:
                try:
                    brand = Brand.objects.get(id=brand_id)
                except Brand.DoesNotExist:
                    return Response(
                        {'error': 'Указанный бренд не существует'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

            category = None
            if category_id:
                try:
                    category = Category.objects.get(id=category_id)
                except Category.DoesNotExist:
                    return Response(
                        {'error': 'Указанная категория не существует'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

            # Создаем документ
            document = Document.objects.create(
                name=name,
                brand=brand,
                category=category,
                document=document_file
            )

            # Формируем ответ
            response_data = {
                'id': document.id,
                'name': document.name,
                'brand': document.brand.id if document.brand else None,
                'category': document.category.id if document.category else None,
                'document_url': request.build_absolute_uri(document.document.url),
                # 'created_at': document.created_at
            }

            return Response(response_data, status=status.HTTP_201_CREATED)

        except Exception as e:
            # Логируем ошибку для отладки
            print(f"Ошибка при создании документа: {str(e)}")
            return Response(
                {'error': 'Произошла ошибка при создании документа'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def put(self, request, pk, *args, **kwargs):
        try:
            # Получаем документ
            try:
                document = Document.objects.get(pk=pk)
            except Document.DoesNotExist:
                return Response(
                    {'error': 'Документ не найден'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Проверяем, есть ли вообще данные для обновления
            if not request.data and not request.FILES:
                return Response(
                    {'error': 'Нет данных для обновления'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Обновление полей
            if 'name' in request.data:
                if not request.data['name']:
                    return Response(
                        {'name': 'Название не может быть пустым'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                document.name = request.data['name']

            # Обработка бренда
            if 'brand' in request.data:
                if request.data['brand'] is None:
                    document.brand = None
                elif request.data['brand']:
                    try:
                        document.brand = Brand.objects.get(id=request.data['brand'])
                    except Brand.DoesNotExist:
                        return Response(
                            {'brand': 'Бренд не найден'},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                else:
                    return Response(
                        {'brand': 'Неверный формат ID бренда'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

            # Обработка категории
            if 'category' in request.data:
                if request.data['category'] is None:
                    document.category = None
                elif request.data['category']:
                    try:
                        document.category = Category.objects.get(id=request.data['category'])
                    except Category.DoesNotExist:
                        return Response(
                            {'category': 'Категория не найдена'},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                else:
                    return Response(
                        {'category': 'Неверный формат ID категории'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

            # Обновление файла
            if 'document' in request.FILES:
                document_file = request.FILES['document']

                # Валидация файла
                valid_extensions = ['.pdf', '.doc', '.docx', '.xls', '.xlsx', '.jpg', '.jpeg', '.png']
                ext = os.path.splitext(document_file.name)[1].lower()

                if ext not in valid_extensions:
                    return Response(
                        {'document': 'Неподдерживаемый формат файла. Разрешены: PDF, DOC, XLS, JPG, PNG'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                # Удаляем старый файл
                if document.document:
                    try:
                        document.document.delete(save=False)
                    except Exception as file_error:
                        print(f"Ошибка при удалении старого файла: {str(file_error)}")
                        # Продолжаем выполнение, даже если не удалось удалить старый файл

                document.document = document_file

            # Сохраняем изменения
            document.save()

            # Формируем ответ
            response_data = {
                'id': document.id,
                'name': document.name,
                'brand': document.brand.id if document.brand else None,
                'category': document.category.id if document.category else None,
                'document_url': request.build_absolute_uri(document.document.url) if document.document else None,
                # 'updated_at': document.updated_at
            }

            return Response(response_data)

        except Exception as e:
            # Логируем полную ошибку для отладки
            print(f"Ошибка при обновлении документа {pk}: {str(e)}")
            return Response(
                {'error': 'Произошла ошибка при обновлении документа'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


@api_view(['POST'])
@permission_classes([AllowAny])
def get_products_by_slug(request):
    slug = request.data.get('slug')

    if not slug:
        return Response({"error": "slug is required"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        product = Product.objects.get(slug=slug)
    except Product.DoesNotExist:
        return Response([], status=status.HTTP_200_OK)

    products = Product.objects.filter(
        Q(category__in=product.category.all()) |
        Q(subcategory__in=product.subcategory.all()) |
        Q(sub_subcategory=product.sub_subcategory)
    ).exclude(id=product.id).distinct()

    serializer = ProductFiltersSerializer(products, many=True, context={'request': request})
    return Response(serializer.data, status=status.HTTP_200_OK)
# @api_view(['POST'])
# @permission_classes([AllowAny])
# def get_products_by_slug(request):
#     slug = request.data.get('slug')
#
#     if not slug:
#         return Response({"error": "slug is required"}, status=status.HTTP_400_BAD_REQUEST)
#
#     try:
#         product = Product.objects.get(slug=slug)
#     except Product.DoesNotExist:
#         return Response([], status=status.HTTP_200_OK)
#
#     products = Product.objects.filter(
#         Q(category__in=product.category.all()) |
#         Q(subcategory__in=product.subcategory.all()) |
#         Q(sub_subcategory=product.sub_subcategory)
#     ).exclude(id=product.id).distinct()
#
#     return Response(list(products.values()), status=status.HTTP_200_OK)


class ViewedProductViewSet(viewsets.ViewSet):
    permission_classes = [AllowAny]

    @action(detail=False, methods=['post'])
    def add_viewed(self, request):
        slug = request.data.get('slug')
        if not slug:
            return Response({'error': 'Slug is required'}, status=400)

        try:
            product = Product.objects.get(slug=slug)
        except Product.DoesNotExist:
            return Response({'error': 'Product not found'}, status=404)

        user = request.user if request.user.is_authenticated else None

        if user:
            ViewedProduct.objects.create(user=user, product=product)

        return Response({'status': 'ok'})

    @action(detail=False, methods=['get'])
    def list_viewed(self, request):
        user = request.user if request.user.is_authenticated else None

        if not user:
            return Response([])  # Можно сделать сохранение в сессии для гостей

        viewed = ViewedProduct.objects.filter(user=user)[:10]
        serializer = ViewedProductSerializer(viewed, many=True)
        return Response(serializer.data)


class FavoriteListViewSet(viewsets.ModelViewSet):
    """Списки покупок внутри избранного."""

    permission_classes = [IsAuthenticated]
    serializer_class = FavoriteListSerializer
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        return FavoriteList.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        user = self.request.user
        next_order = (
            FavoriteList.objects.filter(user=user).order_by('-sort_order').values_list('sort_order', flat=True).first()
        )
        sort_order = (next_order or 0) + 1
        serializer.save(user=user, sort_order=sort_order)


class FavoriteProductViewSet(viewsets.ModelViewSet):
    """Избранное: только для авторизованных пользователей."""

    permission_classes = [IsAuthenticated]
    serializer_class = FavoriteProductSerializer
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        return FavoriteProduct.objects.filter(user=self.request.user).select_related('product', 'list')

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    @staticmethod
    def _resolve_user_list(user, list_id):
        if list_id in (None, '', 'null'):
            return None
        try:
            return FavoriteList.objects.get(pk=int(list_id), user=user)
        except (FavoriteList.DoesNotExist, ValueError, TypeError):
            return False

    def create(self, request, *args, **kwargs):
        product_id = request.data.get('product_id')
        slug = request.data.get('slug')
        product = None
        if product_id is not None:
            try:
                product = Product.objects.get(pk=product_id)
            except (Product.DoesNotExist, ValueError, TypeError):
                product = None
        elif slug:
            product = Product.objects.filter(slug=slug).first()
        else:
            return Response(
                {'error': 'Укажите product_id или slug'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not product:
            return Response({'error': 'Товар не найден'}, status=status.HTTP_404_NOT_FOUND)

        fav, created = FavoriteProduct.objects.get_or_create(user=request.user, product=product)

        if 'list_id' in request.data:
            favorite_list = self._resolve_user_list(request.user, request.data.get('list_id'))
            if favorite_list is False:
                return Response({'error': 'Список не найден'}, status=status.HTTP_404_NOT_FOUND)
            fav.list = favorite_list
            fav.save(update_fields=['list'])

        serializer = self.get_serializer(fav)
        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    def partial_update(self, request, *args, **kwargs):
        if 'list_id' not in request.data:
            return Response({'error': 'Укажите list_id'}, status=status.HTTP_400_BAD_REQUEST)
        favorite_list = self._resolve_user_list(request.user, request.data.get('list_id'))
        if favorite_list is False:
            return Response({'error': 'Список не найден'}, status=status.HTTP_404_NOT_FOUND)
        instance = self.get_object()
        instance.list = favorite_list
        instance.save(update_fields=['list'])
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @action(detail=False, methods=['get'], url_path='check')
    def check(self, request):
        """Проверка, есть ли товар в избранном: ?product_id= или ?slug="""
        product_id = request.query_params.get('product_id')
        slug = request.query_params.get('slug')
        if product_id is not None:
            exists = self.get_queryset().filter(product_id=product_id).exists()
        elif slug:
            exists = self.get_queryset().filter(product__slug=slug).exists()
        else:
            return Response(
                {'error': 'Укажите query-параметр product_id или slug'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({'in_favorites': exists})

    @action(detail=False, methods=['delete'], url_path='remove')
    def remove_by_product(self, request):
        """Удалить из избранного по телу: {\"product_id\": N} или {\"slug\": \"...\"}"""
        product_id = request.data.get('product_id')
        slug = request.data.get('slug')
        qs = self.get_queryset()
        if product_id is not None:
            deleted, _ = qs.filter(product_id=product_id).delete()
        elif slug:
            deleted, _ = qs.filter(product__slug=slug).delete()
        else:
            return Response(
                {'error': 'Укажите product_id или slug'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not deleted:
            return Response({'error': 'Не найдено в избранном'}, status=status.HTTP_404_NOT_FOUND)
        return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET'])
@permission_classes([AllowAny])
def product_recommendations(request, pk):
    product = get_object_or_404(Product, pk=pk)

    recommended_qs = product.recommended_products.all()

    if not recommended_qs.exists():
        return Response({}, status=status.HTTP_200_OK)

    grouped = {}
    for item in recommended_qs:
        categories = item.category.all()  # берём все категории
        if not categories.exists():
            grouped.setdefault("Без категории", []).append(ProductSuperShortSerializer(item).data)
        else:
            for cat in categories:
                grouped.setdefault(cat.name, []).append(ProductSuperShortSerializer(item).data)

    return Response(grouped)

class ProductsByIdsAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        # ids из query string: /api/products/by-ids/?ids=1&ids=2
        ids = request.query_params.getlist('ids')
        return self._get_products(ids)

    def post(self, request, *args, **kwargs):
        # ids из тела запроса
        ids = request.data.get('ids', [])
        return self._get_products(ids)

    def _get_products(self, ids):
        if not ids:
            return Response([], status=200)

        products = Product.objects.filter(id__in=ids)
        serializer = ProductSerializer(products, many=True)
        return Response(serializer.data)

@api_view(['GET'])
@permission_classes([AllowAny])
def download_product_document(request, pk):
    """Отдаёт документ товара через бэкенд (обход AccessDenied на прямых S3-ссылках)."""
    import mimetypes
    import os

    doc = get_object_or_404(ProductDocument, pk=pk)
    if not doc.file:
        raise Http404

    content_type, _ = mimetypes.guess_type(doc.file.name)
    filename = doc.name or os.path.basename(doc.file.name)

    response = FileResponse(
        doc.file.open('rb'),
        content_type=content_type or 'application/octet-stream',
    )
    response['Content-Disposition'] = f'inline; filename="{filename}"'
    return response


@api_view(["POST"])
@permission_classes([AllowAny])
def download_documents_zip(request):
    """
    Скачивание выбранных документов одним ZIP-файлом
    """
    document_ids = request.data.get("ids", [])
    if not document_ids:
        return HttpResponse("Не переданы id документов", status=400)

    documents = Document.objects.filter(id__in=document_ids)

    buffer = io.BytesIO()

    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for doc in documents:
            if doc.document:
                file_path = doc.document.path

                # расширение из реального файла
                ext = os.path.splitext(doc.document.name)[1]

                # красивое имя + расширение
                base_name = doc.name or os.path.basename(doc.document.name)
                if not base_name.endswith(ext):
                    base_name = f"{base_name}{ext}"

                with default_storage.open(file_path, "rb") as f:
                    zip_file.writestr(base_name, f.read())

    buffer.seek(0)

    response = HttpResponse(buffer, content_type="application/zip")
    response['Content-Disposition'] = 'attachment; filename=documents.zip'
    return response

class BoothViewSet(viewsets.ModelViewSet):
    pagination_class = ProductPagination
    serializer_class = BoothSerializer
    queryset = (
        Booth.objects.all()
        .prefetch_related('images', 'properties__property', 'options__option')
        .order_by('-id')
    )
    permission_classes = [AllowAny]
    search_fields = ['name', 'article']
    filter_backends = [DjangoFilterBackend]
    # filterset_fields = {
    #     'category': ['exact'],
    #     'subcategory': ['exact'],
    #     'tags': ['exact'],
    #     'price': ['gte', 'lte']
    # }

    @action(detail=False, methods=['post'], url_path='get-by-slug')
    def retrieve_by_slug(self, request):
        slug = request.data.get('slug')
        if not slug:
            return Response({"error": "Slug is required."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            booth = Booth.objects.get(slug=slug)
            serializer = self.get_serializer(booth)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except booth.DoesNotExist:
            return Response({"error": "Product not found."}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])

        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Проверяем, что все ID существуют
            existing_count = self.queryset.filter(id__in=ids).count()
            if existing_count != len(ids):
                return Response(
                    {'detail': 'Некоторые объекты не найдены'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Массовое удаление
            deleted_count, _ = self.queryset.filter(id__in=ids).delete()

            return Response(
                {'detail': f'Успешно удалено {deleted_count} объектов'},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['GET'])
    def check_slug(self, request):
        """
        Проверка уникальности slug
        Пример запроса: /api/products/check_slug/?slug=test-slug
        """
        slug = request.query_params.get('slug', '').strip()
        if not slug:
            return Response(
                {'detail': 'Параметр slug обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = Booth.objects.filter(slug=slug).exists()

        # При обновлении бренда исключаем текущий бренд из проверки
        if 'exclude' in request.query_params:
            exists = Booth.objects.filter(slug=slug).exclude(id=request.query_params['exclude']).exists()

        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Продукт с таким slug уже существует' if exists else 'Slug доступен'
        })

    @action(detail=False, methods=['GET'])
    def check_article(self, request):
        """
        Проверка уникальности article
        Пример запроса: /api/products/check_article/?article=test-slug
        """
        article = request.query_params.get('article', '').strip()
        if not article:
            return Response(
                {'detail': 'Параметр article обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = Booth.objects.filter(article=article).exists()

        # При обновлении бренда исключаем текущий бренд из проверки
        if 'exclude' in request.query_params:
            exists = Booth.objects.filter(article=article).exclude(id=request.query_params['exclude']).exists()

        return Response({
            'exists': exists,
            'article': article,
            'message': 'Продукт с таким article уже существует' if exists else 'article доступен'
        })
    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return BoothWriteSerializer
        return BoothSerializer

    def perform_create(self, serializer):
        """
        Обрабатывает вложенные данные, например:
        - images
        - properties
        - options
        """
        booth = serializer.save()
        self._handle_nested(self.request.data, booth)

    def perform_update(self, serializer):
        booth = serializer.save()
        self._handle_nested(self.request.data, booth)

    def _handle_nested(self, data, booth):
        """
        Универсальная обработка вложенных данных.
        """
        # --- Images ---
        images = data.get("images")
        if images:
            booth.images.all().delete()
            BoothImage.objects.bulk_create([
                BoothImage(booth=booth, image=img["image"], alt=img.get("alt"))
                for img in images
            ])

        # --- Properties ---
        properties = data.get("properties")
        if properties:
            booth.properties.all().delete()
            BoothPropertyAssignment.objects.bulk_create([
                BoothPropertyAssignment(
                    booth=booth,
                    property_id=item["property_id"],
                    value=item.get("value", "")
                )
                for item in properties
            ])

        # --- Options ---
        options = data.get("options")
        if options:
            booth.options.all().delete()
            BoothOptionAssignment.objects.bulk_create([
                BoothOptionAssignment(
                    booth=booth,
                    option_id=item["option_id"],
                    position=item.get("position", 0)
                )
                for item in options
            ])

class BoothCategoryViewSet(viewsets.ModelViewSet):
    queryset = BoothCategory.objects.all()
    serializer_class = BoothCategorySerializer
    permission_classes = [AllowAny]
    lookup_field = 'slug'

    @action(detail=False, methods=['post'])
    def update_order(self, request):
        try:
            order = request.data.get('order', [])
            print(f"Received order: {order}")  # Логирование
            for index, cat_id in enumerate(order, start=1):
                print(f"Updating category ID {cat_id} to position {index}")  # Логирование
                BoothCategory.objects.filter(id=cat_id).update(position=index)
            return Response({'status': 'success'}, status=status.HTTP_200_OK)
        except Exception as e:
            print(f"Error: {str(e)}")  # Логирование
            return Response({'status': 'error', 'message': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def get_queryset(self):
        """
        Оптимизированный queryset с select_related/prefetch_related при необходимости
        """
        return super().get_queryset()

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

        exists = BoothCategory.objects.filter(slug=slug).exists()

        # При обновлении бренда исключаем текущий бренд из проверки
        if 'exclude' in request.query_params:
            exists = BoothCategory.objects.filter(slug=slug).exclude(id=request.query_params['exclude']).exists()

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
            if BoothCategory.objects.filter(slug=new_slug).exclude(id=instance.id).exists():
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
        if slugs and BoothCategory.objects.filter(slug__in=slugs).exists():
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
            existing_ids = set(BoothCategory.objects.filter(id__in=ids).values_list('id', flat=True))
            missing_ids = set(ids) - existing_ids

            if missing_ids:
                return Response(
                    {
                        'detail': 'Некоторые объекты не найдены',
                        'missing_ids': list(missing_ids)
                    },
                    status=status.HTTP_404_NOT_FOUND
                )

            deleted_count, _ = BoothCategory.objects.filter(id__in=ids).delete()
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
                if BoothCategory.objects.filter(slug=new_slug).exists():
                    return Response(
                        {'slug': ['Бренд с таким slug уже существует']},
                        status=status.HTTP_400_BAD_REQUEST
                    )

            serializer.save()
            return Response(serializer.data)

class BoothSubcategoryViewSet(viewsets.ModelViewSet):
    queryset = BoothSubcategory.objects.all()
    serializer_class = BoothSubcategorySerializer
    permission_classes = [AllowAny]
    lookup_field = 'slug'

    @action(detail=False, methods=['post'])
    def update_order(self, request):
        try:
            order = request.data.get('order', [])
            print(f"Received order: {order}")  # Логирование
            for index, cat_id in enumerate(order, start=1):
                print(f"Updating category ID {cat_id} to position {index}")  # Логирование
                BoothSubcategory.objects.filter(id=cat_id).update(position=index)
            return Response({'status': 'success'}, status=status.HTTP_200_OK)
        except Exception as e:
            print(f"Error: {str(e)}")  # Логирование
            return Response({'status': 'error', 'message': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def get_queryset(self):
        """
        Оптимизированный queryset с select_related/prefetch_related при необходимости
        """
        return super().get_queryset()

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

        exists = BoothSubcategory.objects.filter(slug=slug).exists()

        # При обновлении бренда исключаем текущий бренд из проверки
        if 'exclude' in request.query_params:
            exists = BoothSubcategory.objects.filter(slug=slug).exclude(id=request.query_params['exclude']).exists()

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
            if BoothSubcategory.objects.filter(slug=new_slug).exclude(id=instance.id).exists():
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
        if slugs and BoothSubcategory.objects.filter(slug__in=slugs).exists():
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
            existing_ids = set(BoothSubcategory.objects.filter(id__in=ids).values_list('id', flat=True))
            missing_ids = set(ids) - existing_ids

            if missing_ids:
                return Response(
                    {
                        'detail': 'Некоторые объекты не найдены',
                        'missing_ids': list(missing_ids)
                    },
                    status=status.HTTP_404_NOT_FOUND
                )

            deleted_count, _ = BoothSubcategory.objects.filter(id__in=ids).delete()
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

# class BoothPropertyViewSet(viewsets.ModelViewSet):
#     queryset = BoothProperty.objects.all()
#     serializer_class = BoothPropertySerializer
#     permission_classes = [AllowAny]
#
#     @action(detail=False, methods=['DELETE'])
#     def bulk_delete(self, request):
#         ids = request.data.get('ids', [])
#
#         if not ids:
#             return Response(
#                 {'detail': 'Не предоставлены ID для удаления'},
#                 status=status.HTTP_400_BAD_REQUEST
#             )
#
#         try:
#             # Проверяем, что все ID существуют
#             existing_count = self.queryset.filter(id__in=ids).count()
#             if existing_count != len(ids):
#                 return Response(
#                     {'detail': 'Некоторые объекты не найдены'},
#                     status=status.HTTP_404_NOT_FOUND
#                 )
#
#             # Массовое удаление
#             deleted_count, _ = self.queryset.filter(id__in=ids).delete()
#
#             return Response(
#                 {'detail': f'Успешно удалено {deleted_count} объектов'},
#                 status=status.HTTP_200_OK
#             )
#
#         except Exception as e:
#             return Response(
#                 {'detail': f'Ошибка при удалении: {str(e)}'},
#                 status=status.HTTP_500_INTERNAL_SERVER_ERROR
#             )


# class BoothPropertyViewSet(viewsets.ModelViewSet):
#     queryset = BoothProperty.objects.all()
#     serializer_class = BoothPropertySerializer
#     permission_classes = [AllowAny]
#
#     # Можно добавить дополнительный эндпоинт для управления choices отдельно
#     @action(detail=True, methods=['post', 'get'], url_path='choices')
#     def manage_choices(self, request, pk=None):
#         """
#         Дополнительный эндпоинт для управления choices конкретного property
#         """
#         booth_property = self.get_object()
#
#         if request.method == 'POST':
#             # Создание нового choice
#             name = request.data.get('name')
#             value = request.data.get('value', '')
#
#             if name:
#                 choice = BoothPropertyChoice.objects.create(
#                     booth_property=booth_property,
#                     name=name,
#                     value=value
#                 )
#                 return Response({
#                     'id': choice.id,
#                     'name': choice.name,
#                     'value': choice.value
#                 }, status=status.HTTP_201_CREATED)
#             return Response(
#                 {'error': 'Name is required'},
#                 status=status.HTTP_400_BAD_REQUEST
#             )
#
#         elif request.method == 'GET':
#             # Получение всех choices
#             choices = booth_property.choices.all()
#             serializer = BoothPropertyChoiceSerializer(choices, many=True)
#             return Response(serializer.data)
#     @action(detail=False, methods=['DELETE'])
#     def bulk_delete(self, request):
#         ids = request.data.get('ids', [])
#
#         if not ids:
#             return Response(
#                 {'detail': 'Не предоставлены ID для удаления'},
#                 status=status.HTTP_400_BAD_REQUEST
#             )
#
#         try:
#             # Проверяем, что все ID существуют
#             existing_count = self.queryset.filter(id__in=ids).count()
#             if existing_count != len(ids):
#                 return Response(
#                     {'detail': 'Некоторые объекты не найдены'},
#                     status=status.HTTP_404_NOT_FOUND
#                 )
#
#             # Массовое удаление
#             deleted_count, _ = self.queryset.filter(id__in=ids).delete()
#
#             return Response(
#                 {'detail': f'Успешно удалено {deleted_count} объектов'},
#                 status=status.HTTP_200_OK
#             )
#
#         except Exception as e:
#             return Response(
#                 {'detail': f'Ошибка при удалении: {str(e)}'},
#                 status=status.HTTP_500_INTERNAL_SERVER_ERROR
#             )


class BoothPropertyViewSet(viewsets.ModelViewSet):
    queryset = BoothProperty.objects.all()
    serializer_class = None  # Убираем сериализатор
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        """
        Создание BoothProperty с возможностью создания Choices
        """
        try:
            data = request.data

            # Проверяем обязательные поля
            name = data.get('name')
            if not name:
                return Response(
                    {'error': 'Name is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            with transaction.atomic():
                # Создаем основной объект BoothProperty
                booth_property = BoothProperty.objects.create(
                    name=name,
                    type=data.get('type', 'text'),
                    filter_type=data.get('filter_type', 'checkbox')
                )

                # Создаем Choices, если они есть
                choices_data = data.get('choices', [])
                if choices_data:
                    for choice_data in choices_data:
                        BoothPropertyChoice.objects.create(
                            booth_property=booth_property,
                            name=choice_data.get('name', ''),
                            value=choice_data.get('value', '')
                        )

                # Формируем ответ
                response_data = {
                    'id': booth_property.id,
                    'name': booth_property.name,
                    'type': booth_property.type,
                    'filter_type': booth_property.filter_type,
                    'choices': []
                }

                # Добавляем choices в ответ
                for choice in booth_property.choices.all():
                    response_data['choices'].append({
                        'id': choice.id,
                        'name': choice.name,
                        'value': choice.value
                    })

                return Response(response_data, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

    def update(self, request, *args, **kwargs):
        """
        Обновление BoothProperty с полной заменой Choices
        """
        try:
            instance = self.get_object()
            data = request.data

            with transaction.atomic():
                # Обновляем основные поля
                if 'name' in data:
                    instance.name = data['name']
                if 'type' in data:
                    instance.type = data['type']
                if 'filter_type' in data:
                    instance.filter_type = data['filter_type']
                instance.save()

                # Полностью удаляем все старые Choices
                instance.choices.all().delete()

                # Создаем новые Choices, если они есть
                choices_data = data.get('choices', [])
                if choices_data:
                    for choice_data in choices_data:
                        BoothPropertyChoice.objects.create(
                            booth_property=instance,
                            name=choice_data.get('name', ''),
                            value=choice_data.get('value', '')
                        )

                # Формируем ответ
                response_data = {
                    'id': instance.id,
                    'name': instance.name,
                    'type': instance.type,
                    'filter_type': instance.filter_type,
                    'choices': []
                }

                # Добавляем choices в ответ
                for choice in instance.choices.all():
                    response_data['choices'].append({
                        'id': choice.id,
                        'name': choice.name,
                        'value': choice.value
                    })

                return Response(response_data, status=status.HTTP_200_OK)

        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

    def retrieve(self, request, *args, **kwargs):
        """
        Получение одного объекта с его choices
        """
        instance = self.get_object()

        response_data = {
            'id': instance.id,
            'name': instance.name,
            'type': instance.type,
            'filter_type': instance.filter_type,
            'choices': []
        }

        # Добавляем choices в ответ
        for choice in instance.choices.all():
            response_data['choices'].append({
                'id': choice.id,
                'name': choice.name,
                'value': choice.value
            })

        return Response(response_data)

    def list(self, request, *args, **kwargs):
        """
        Получение списка всех объектов с их choices
        """
        queryset = self.get_queryset()

        response_data = []
        for booth_property in queryset:
            item = {
                'id': booth_property.id,
                'name': booth_property.name,
                'type': booth_property.type,
                'filter_type': booth_property.filter_type,
                'choices': []
            }

            # Добавляем choices для каждого объекта
            for choice in booth_property.choices.all():
                item['choices'].append({
                    'id': choice.id,
                    'name': choice.name,
                    'value': choice.value
                })

            response_data.append(item)

        return Response(response_data)

    def destroy(self, request, *args, **kwargs):
        """
        Удаление объекта (choices удалятся автоматически из-за CASCADE)
        """
        instance = self.get_object()
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    # Опционально: отдельный эндпоинт для работы с choices
    @action(detail=True, methods=['post'], url_path='update-choices')
    def update_choices(self, request, pk=None):
        """
        Отдельный эндпоинт только для обновления choices
        """
        try:
            booth_property = self.get_object()
            choices_data = request.data.get('choices', [])

            with transaction.atomic():
                # Полностью удаляем все старые Choices
                booth_property.choices.all().delete()

                # Создаем новые Choices
                if choices_data:
                    for choice_data in choices_data:
                        BoothPropertyChoice.objects.create(
                            booth_property=booth_property,
                            name=choice_data.get('name', ''),
                            value=choice_data.get('value', '')
                        )

                # Возвращаем обновленные choices
                updated_choices = []
                for choice in booth_property.choices.all():
                    updated_choices.append({
                        'id': choice.id,
                        'name': choice.name,
                        'value': choice.value
                    })

                return Response({
                    'property_id': booth_property.id,
                    'choices': updated_choices
                }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
class ExtraOptionViewSet(viewsets.ModelViewSet):
    queryset = ExtraOption.objects.all()
    serializer_class = ExtraOptionSerializer
    permission_classes = [AllowAny]

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])

        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Проверяем, что все ID существуют
            existing_count = self.queryset.filter(id__in=ids).count()
            if existing_count != len(ids):
                return Response(
                    {'detail': 'Некоторые объекты не найдены'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Массовое удаление
            deleted_count, _ = self.queryset.filter(id__in=ids).delete()

            return Response(
                {'detail': f'Успешно удалено {deleted_count} объектов'},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

@method_decorator(csrf_exempt, name='dispatch')
class BoothCreateAPIView(APIView):
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        try:
            print(request.data)
            booth_id = request.data.get('id')  # Для обновления существующего продукта
            is_update = booth_id is not None

            # Получаем или создаем продукт
            if is_update:
                try:
                    booth = Booth.objects.get(id=booth_id)
                    print(f'продукт получен {booth}')
                    # booth_attribute = boothDynamicAttributeValue(booth=booth)
                except Booth.DoesNotExist:
                    print(f'продукт не найден')
                    return Response({'success': False, 'error': 'booth not found'}, status=404)
            else:
                booth = Booth()
                # booth_attribute = boothDynamicAttributeValue()
                print(f'продукт создан')

            # Обновляем основные поля
            booth.name = request.data.get('name', booth.name)
            print(f'успешно обновлено {booth.name}')
            booth.article = request.data.get('article', booth.article)
            print(f'успешно обновлено {booth.article}')
            booth.slug = request.data.get('slug', booth.slug)
            print(f'успешно обновлено {booth.slug}')
            booth.price = float(request.data.get('price', booth.price or 0))
            booth.old_price = float(request.data.get('price', booth.price or 0))
            booth.discount = int(request.data.get('discount', booth.discount or 0))
            hit = request.POST.get('hit')
            sale = request.POST.get('sale')
            # Преобразование строк в булевы значения
            if hit is not None:
                if hit.lower() == 'true':
                    hit = True
                elif hit.lower() == 'false':
                    hit = False
                else:
                    hit = None  # Если значение не 'true' и не 'false', устанавливаем None
            if sale is not None:
                if sale.lower() == 'true':
                    sale = True
                elif sale.lower() == 'false':
                    sale = False
                else:
                    sale = None
            booth.hit = hit
            booth.sale = sale
            print(f'успешно обновлено {booth.price}')
            content_data = request.data.get('content', booth.content)
            if isinstance(content_data, str):
                try:
                    content_data = json.loads(content_data)
                except json.JSONDecodeError:
                    pass  # или логировать ошибку
            # booth.content = content_data
            booth.content = content_data
            print(f'успешно обновлено {booth.content}')
            booth.seo_title = request.data.get('seo_title', booth.seo_title)
            print(f'успешно обновлено {booth.seo_title}')
            booth.seo_description = request.data.get('seo_description', booth.seo_description)
            print(f'успешно обновлено {booth.seo_description}')
            booth.seo_keywords = request.data.get('seo_keywords', booth.seo_keywords)
            print(f'успешно обновлено {booth.seo_keywords}')
            booth.seo_tags = request.data.get('seo_tags', booth.seo_tags)
            print(f'успешно обновлено {booth.seo_tags}')
            print(f'save_image')
            booth.save()
            if 'booth_groups_value' in request.data:
                group = BoothGroup.objects.get(article=request.data.get('booth_groups_value'))
                print(f'Группа найдена: {group}')
                group.booths.add(booth)
                print(f'Группа присвоена: {group}')

            # Сохраняем продукт перед созданием атрибута
            booth.save()
            print(f'Продукт сохранен с ID: {booth.id}')
            print(f"печатаю переменную {request.data.get('save_image')}")

            # Создаем или обновляем атрибут продукта
            if 'save_image' in request.data:
                attribute_data = {
                    'booth': booth,
                }
                print(f'save_image')
            else:
                attribute_data = {
                    'booth': booth,
                    'image': request.FILES.get('attribute_image')
                }
                print(f'no save_image')

            # Получаем параметр и значение, если они указаны
            # if 'attribute_value' in request.data:
            #     try:
            #         value = DynemicParametrType.objects.get(name=str(request.data.get('attribute_value')))
            #         attribute_data['dynamic_parameter'] = value
            #     except DynemicParametrType.DoesNotExist:
            #         return Response({'success': False, 'error': 'DynemicParametrType not found'}, status=400)

            # Создаем или обновляем атрибут
            if is_update:
                pass
                # booth_attribute, created = boothDynamicAttributeValue.objects.get_or_create(booth=booth)
                #
                # if 'attribute_value' in request.data:
                #     value = DynemicParametrType.objects.get(name=str(request.data.get('attribute_value')))
                #     booth_attribute.dynamic_parameter = value
                # if 'attribute_name' in request.data:
                #     name = DynamicParameter.objects.get(name=str(request.data.get('attribute_name')))
                #     booth_attribute.dynamic_attribute = name
                #
                # if 'save_image' in request.data:
                #     pass
                # else:
                #     booth_attribute.image = request.FILES.get('attribute_image')
                # booth_attribute.save()

            else:
                # booth_attribute, created = boothDynamicAttributeValue.objects.get_or_create(booth=booth)
                #
                # if 'attribute_value' in request.data:
                #     value = DynemicParametrType.objects.get(name=str(request.data.get('attribute_value')))
                #     booth_attribute.dynamic_parameter = value
                # if 'attribute_name' in request.data:
                #     name = DynamicParameter.objects.get(name=str(request.data.get('attribute_name')))
                #     booth_attribute.dynamic_attribute = name
                #
                # if 'save_image' in request.data:
                #     pass
                # else:
                #     booth_attribute.image = request.FILES.get('attribute_image')
                # booth_attribute.save()
                pass


            # Обработка ForeignKey полей
            # if 'manufacturer' in request.data:
            #     manufacturer_id = int(request.data.get('manufacturer', 0))
            #     try:
            #         booth.manufacturer = Manufacturer.objects.get(id=manufacturer_id)
            #         print(f'booth.manufacturer: {booth.manufacturer}')
            #     except Manufacturer.DoesNotExist:
            #         return Response({'success': False, 'error': 'Manufacturer not found'}, status=400)
            #
            # if 'brand' in request.data:
            #     brand_id = int(request.data.get('brand', 0))
            #     try:
            #         booth.brand = Brand.objects.get(id=brand_id)
            #         print(f'booth.brand: {booth.brand}')
            #     except Brand.DoesNotExist:
            #         return Response({'success': False, 'error': 'Brand not found'}, status=400)
            #
            # if 'sub_subcategory' in request.data:
            #     sub_subcategory_value = request.data.get('sub_subcategory')
            #
            #     # Проверяем, что значение не пустое: не '', не None, не [], не ['']
            #     if sub_subcategory_value and sub_subcategory_value != ['']:
            #         try:
            #             sub_subcategory_id = int(sub_subcategory_value)
            #             product.sub_subcategory = BoothSubcategory.objects.get(id=sub_subcategory_id)
            #             print(f'product.sub_subcategory: {product.sub_subcategory}')
            #         except (ValueError, BoothSubcategory.DoesNotExist):
            #             return Response({'success': False, 'error': 'sub_subcategory not found'}, status=400)
            if 'category' in request.data:
                category = request.data.get('category')

                # Проверяем, что значение не пустое: не '', не None, не [], не ['']
                if category and category != ['']:
                    try:
                        category_id = int(category)
                        booth.category = BoothCategory.objects.get(id=category_id)
                        print(f'booth.BoothCategory: {booth.category}')
                    except (ValueError, BoothCategory.DoesNotExist):
                        return Response({'success': False, 'error': 'sub_subcategory not found'}, status=400)

            # Обновляем основное изображение
            if 'image' in request.FILES:
                booth.image = request.FILES['image']
                print(f'booth.image: {booth.image}')

            booth.save()
            print(f'booth.save(): booth.save()')

            # 1. Получаем список переданных ID существующих изображений
            existing_images_ids = []
            for key in request.data:
                if key.startswith('existing_images['):
                    existing_images_ids.append(int(request.data[key]))

            # 2. Удаляем изображения, которые есть у товара, но не пришли в запросе
            BoothImage.objects.filter(booth=booth).exclude(id__in=existing_images_ids).delete()

            # 3. Добавляем новые изображения (только если они еще не были сохранены)
            if hasattr(request, 'FILES'):
                for key, file in request.FILES.items():
                    if key.startswith('new_images['):
                        # Проверяем, не было ли это изображение уже сохранено
                        if not BoothImage.objects.filter(booth=booth, image__endswith=file.name).exists():
                            BoothImage.objects.create(booth=booth, image=file)

            # --- ДОКУМЕНТЫ: добавить/обновить ------------------------------------------
            print("FILES DEBUG:")
            for key, f in request.FILES.items():
                print(f"  key={key}, name={f.name}, size={f.size}, content_type={f.content_type}")
            # 1) Удаление по списку (если редактирование): deleted_docs[]=ID
            deleted_ids = [int(i) for i in request.data.getlist('deleted_docs[]') if str(i).isdigit()]
            if deleted_ids:
                BoothDocument.objects.filter(booth=booth, id__in=deleted_ids).delete()

            # 2) Сохранение/обновление существующих по id (опционально):
            # existing_docs[0][id], existing_docs[0][name]
            # Если не планируешь редактировать имена существующих — блок можно пропустить.
            existing_map = {}
            for key in request.data.keys():
                if key.startswith('existing_docs[') and key.endswith('][id]'):
                    idx = key.split('[')[1].split(']')[0]
                    existing_map[idx] = {'id': request.data.get(key)}

            for idx, data in existing_map.items():
                doc_id = data['id']
                name_key = f'existing_docs[{idx}][name]'
                new_name = request.data.get(name_key, '').strip()
                try:
                    pd = BoothDocument.objects.get(id=doc_id, booth=booth)
                    if new_name:
                        pd.name = new_name
                        pd.save()
                except BoothDocument.DoesNotExist:
                    pass

            # 3) Новые документы: documents[0][name], documents[0][file]
            new_docs = {}
            for key in request.data.keys():
                # собираем индексы по name
                if key.startswith('documents[') and key.endswith('][name]'):
                    idx = key.split('[')[1].split(']')[0]
                    new_docs[idx] = {'name': request.data.get(key, '').strip()}

            # важный момент: файлы лежат в request.FILES
            for key, f in request.FILES.items():
                if key.startswith('documents[') and key.endswith('][file]'):
                    idx = key.split('[')[1].split(']')[0]
                    if idx not in new_docs:
                        new_docs[idx] = {}
                    new_docs[idx]['file'] = f

            # валидация имени как ОБЯЗАТЕЛЬНОГО поля и сохранение
            for idx, payload in sorted(new_docs.items(), key=lambda x: int(x[0]) if str(x[0]).isdigit() else 0):
                doc_name = (payload.get('name') or '').strip()
                file_obj = payload.get('file')

                if not file_obj:
                    continue  # файл обязателен для нового документа

                if not doc_name:
                    return Response(
                        {'success': False, 'error': f'Имя документа documents[{idx}][name] обязательно'},
                        status=400
                    )

                BoothDocument.objects.create(
                    booth=booth,
                    name=doc_name,  # <-- имя документа отдельное
                    file=file_obj
                )
            # --- /ДОКУМЕНТЫ -------------------------------------------------------------
            # Обновляем "с этим товаром покупают"
            # if 'recommended_booths[]' in request.data:
            #     try:
            #         rec_ids = [int(i) for i in request.data.getlist('recommended_booths[]') if str(i).isdigit()]
            #         booth.recommended_booths.set(rec_ids)  # обновляем связи
            #         print(f"recommended_booths обновлены: {rec_ids}")
            #     except Exception as e:
            #         print(f"Ошибка recommended_booths: {e}")
            # # Удалённые рекомендованные товары
            # if 'removed_booths[]' in request.data:
            #     try:
            #         removed_ids = [int(i) for i in request.data.getlist('removed_booths[]') if str(i).isdigit()]
            #         if removed_ids:
            #             booth.recommended_booths.remove(*removed_ids)
            #         print(f"recommended_booths удалены: {removed_ids}")
            #     except Exception as e:
            #         print(f"Ошибка removed_booths: {e}")
            # # Обновление ManyToMany связей
            # if 'subcategory' in request.data:
            #     subcategory_ids = [int(id) for id in request.data.getlist('subcategory') if str(id).isdigit()]
            #     booth.subcategory.set(subcategory_ids)
            #
            # if 'category' in request.data:
            #     category_ids = [int(id) for id in request.data.getlist('category') if str(id).isdigit()]
            #     booth.category.set(category_ids)

            if 'tags' in request.data:
                tags_ids = [int(id) for id in request.data.getlist('tags') if id.isdigit()]
                booth.tags.set(tags_ids)


            # Обновление ценовых параметров
            # price_fields = {
            #     'price_m2': 'м2',
            #     'price_m3': 'м3',
            #     'price_kg': 'кг',
            #     'price_li': 'л'
            # }
            # for field, name in price_fields.items():
            #     if field in request.data:
            #         BoothPrices.objects.update_or_create(
            #             name=name,
            #             product=product,
            #             defaults={'price': float(request.data.get(field, 0))}
            #         )

            # Обновление динамических параметров
            if 'dynamic_parameters' in request.data:
                try:
                    if is_update:
                        BoothPropertyValue.objects.filter(booth=booth).delete()

                    params_data = json.loads(request.data['dynamic_parameters'])

                    for param in params_data:
                        property_id = param.get('characteristic_id')
                        if not property_id:
                            continue

                        try:
                            booth_property = BoothProperty.objects.get(id=property_id)
                        except BoothProperty.DoesNotExist:
                            continue

                        BoothPropertyValue.objects.create(
                            booth=booth,
                            property=booth_property,
                            value=param.get('value', ''),
                            choice=param.get('choice', ''),
                            choice_type=bool(param.get('choice_type')),
                            position=param.get('position', 0) or 0
                        )

                except Exception as e:
                    print(f"Ошибка обработки BoothProperty: {e}")
            if 'optionsList' in request.data:
                print("===> optionsList найден в request.data")
                print("RAW request.data['optionsList']:", request.data['optionsList'])

                try:
                    if is_update:
                        deleted = BoothOptionAssignment.objects.filter(booth=booth).delete()
                        print(f"Удалено старых опций: {deleted}")

                    raw_list = request.data['optionsList']
                    options_data = json.loads(raw_list) if isinstance(raw_list, str) else raw_list

                    print("===> JSON распарсен:", options_data)

                    for index, item in enumerate(options_data):
                        print(f"\n--- Обработка item #{index}: {item}")

                        # Берём ID либо из option_id, либо из selected.id
                        option_id = item.get("option_id") or item.get("selected", {}).get("id")
                        position = item.get("position", 0)

                        print(f"option_id = {option_id}, position = {position}")

                        if not option_id:
                            print("!!! Пропуск: нет option_id и нет selected.id")
                            continue

                        try:
                            extra_option = ExtraOption.objects.get(id=option_id)
                            print("✓ ExtraOption найден:", extra_option)
                        except ExtraOption.DoesNotExist:
                            print(f"!!! ExtraOption id={option_id} НЕ найден.")
                            continue

                        try:
                            new_obj = BoothOptionAssignment.objects.create(
                                booth=booth,
                                option=extra_option,
                                position=position
                            )
                            print("✓ Создан BoothOptionAssignment:", new_obj)
                        except Exception as e:
                            print("!!! Ошибка создания BoothOptionAssignment:", e)

                except Exception as e:
                    print(f"!!! Глобальная ошибка обработки optionsList: {e}")
            return Response({
                'success': True,
                'product_id': booth.id,
                'action': 'updated' if is_update else 'created'
            }, status=200 if is_update else 201)

        except Exception as e:
            print('Ошибка при сохранении продукта:', str(e))
            return Response({'success': False, 'error': str(e)}, status=400)
        
class BoothPropertyChoiceNestedCreateView(generics.CreateAPIView):
    permission_classes = [AllowAny]
    serializer_class = BoothPropertyChoiceSerializer
    queryset = BoothPropertyChoice.objects.all()

    def perform_create(self, serializer):
        serializer.save(booth_property_id=self.kwargs['pk'])

class BoothPropertyChoiceListView(generics.ListCreateAPIView):
    """Список всех Choices ИЛИ создание нового"""
    permission_classes = [AllowAny]
    serializer_class = BoothPropertyChoiceSerializer
    queryset = BoothPropertyChoice.objects.all()