import re

from django.conf import settings
from django.db import transaction
from django.db.models import Prefetch
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    Category,
    CompareItem,
    DynamicParameter,
    Product,
    ProductDynamicParameterValue,
)

NUMBER_RE = re.compile(r'-?\d+(?:[.,]\d+)?')
FALLBACK_GROUP_NAME = 'Характеристики'
MAX_IDS = 100


def max_per_category():
    return int(getattr(settings, 'COMPARE_MAX_PER_CATEGORY', 10))


def parse_ids(raw):
    seen = set()
    result = []
    for part in str(raw or '').split(','):
        part = part.strip()
        if not part.isdigit():
            continue
        value = int(part)
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
        if len(result) >= MAX_IDS:
            break
    return result


def parse_number(value):
    if value is None:
        return None
    text = str(value).replace('\xa0', '').replace(' ', '')
    match = NUMBER_RE.search(text)
    if not match:
        return None
    try:
        return float(match.group(0).replace(',', '.'))
    except ValueError:
        return None


def is_empty_value(value):
    if value is None:
        return True
    text = str(value).strip()
    return text in ('', '-', '—')


def category_payload(category):
    if category is None:
        return None
    return {
        'id': category.id,
        'name': category.name,
        'slug': category.slug,
    }


def resolve_category(product, category_id=None, category_slug=None):
    if category_id not in (None, '', 'null'):
        try:
            category = Category.objects.filter(pk=int(category_id)).first()
        except (TypeError, ValueError):
            category = None
        if category:
            return category
    if category_slug:
        category = Category.objects.filter(slug=str(category_slug)).first()
        if category:
            return category
    categories = list(product.category.all())
    categories.sort(key=lambda item: (item.position or 0, item.id))
    return categories[0] if categories else None


def item_payload(item):
    category = item.category
    return {
        'product_id': item.product_id,
        'category_id': category.id if category else None,
        'category_name': category.name if category else '',
        'category_slug': category.slug if category else '',
        'position': item.position,
    }


def list_payload(user):
    items = (
        CompareItem.objects.filter(user=user)
        .select_related('category')
        .order_by('position', 'id')
    )
    return {
        'max_per_category': max_per_category(),
        'items': [item_payload(item) for item in items],
    }


def image_url(product):
    try:
        return product.image.url if product.image else None
    except Exception:
        return None


def product_column(product, category):
    return {
        'id': product.id,
        'slug': product.slug,
        'name': product.name,
        'article': product.article,
        'price': product.price,
        'discount': product.discount or 0,
        'price_on_request': bool(product.price_on_request),
        'image': image_url(product),
        'product_count': product.product_count,
        'category': category_payload(category),
    }


def cell_from_value(value_obj):
    if value_obj is None or is_empty_value(value_obj.value):
        return {'display': '—', 'empty': True, 'is_best': False, 'raw': None}
    unit = ''
    if value_obj.type_id and value_obj.type and value_obj.type.name:
        unit = str(value_obj.type.name).strip()
    text = str(value_obj.value).strip()
    display = f'{text} {unit}'.strip() if unit else text
    return {
        'display': display,
        'empty': False,
        'is_best': False,
        'raw': text,
    }


def normalize_display(cell):
    if cell.get('empty'):
        return ''
    return ' '.join(str(cell.get('display') or '').lower().split())


def build_matrix(products, category):
    allowed_ids = None
    if category is not None and category.filter_id:
        allowed_ids = set(category.filter.specifications.values_list('id', flat=True))
        if not allowed_ids:
            allowed_ids = None

    params = {}
    for product in products:
        for value in product.dynamic_parameter_values.all():
            parameter = value.dynamic_parameter
            if parameter is None or not parameter.show_in_compare:
                continue
            if allowed_ids is not None and parameter.id not in allowed_ids:
                continue
            bucket = params.setdefault(parameter.id, {'parameter': parameter, 'by_product': {}})
            bucket['by_product'][product.id] = value

    ordered = sorted(
        params.values(),
        key=lambda item: (
            item['parameter'].group.position if item['parameter'].group_id else 10 ** 6,
            item['parameter'].group_id or 10 ** 6,
            item['parameter'].position or 0,
            item['parameter'].id,
        ),
    )

    groups = []
    group_index = {}
    for entry in ordered:
        parameter = entry['parameter']
        group = parameter.group
        group_key = group.id if group else None
        if group_key not in group_index:
            group_index[group_key] = len(groups)
            groups.append({
                'id': group.id if group else None,
                'name': group.name if group else FALLBACK_GROUP_NAME,
                'position': group.position if group else 10 ** 6,
                'rows': [],
            })

        values = {}
        numbers = []
        for product in products:
            cell = cell_from_value(entry['by_product'].get(product.id))
            values[str(product.id)] = cell
            number = None if cell['empty'] else parse_number(cell['raw'])
            if number is not None:
                numbers.append((product.id, number))

        direction = parameter.compare_direction or DynamicParameter.COMPARE_NONE
        if direction in (DynamicParameter.COMPARE_HIGHER, DynamicParameter.COMPARE_LOWER) and len(numbers) >= 2:
            target = max(number for _, number in numbers) if direction == DynamicParameter.COMPARE_HIGHER else min(
                number for _, number in numbers
            )
            winners = [product_id for product_id, number in numbers if number == target]
            if len(winners) == 1:
                values[str(winners[0])]['is_best'] = True

        normalized = {normalize_display(values[str(product.id)]) for product in products}
        groups[group_index[group_key]]['rows'].append({
            'id': parameter.id,
            'name': parameter.name,
            'direction': direction,
            'different': len(normalized) > 1,
            'values': values,
        })

    return groups


def load_products(ids):
    queryset = (
        Product.objects.filter(id__in=ids)
        .prefetch_related(
            Prefetch('category', queryset=Category.objects.order_by('position', 'id')),
            Prefetch(
                'dynamic_parameter_values',
                queryset=(
                    ProductDynamicParameterValue.objects
                    .filter(dynamic_parameter__show_in_compare=True)
                    .select_related('dynamic_parameter', 'dynamic_parameter__group', 'type')
                ),
            ),
        )
    )
    by_id = {product.id: product for product in queryset}
    return [by_id[product_id] for product_id in ids if product_id in by_id]


def load_tab_category(request):
    category_id = request.query_params.get('category_id')
    category_slug = request.query_params.get('category_slug')
    if category_id not in (None, '', 'null'):
        try:
            category = (
                Category.objects.filter(pk=int(category_id))
                .select_related('filter')
                .first()
            )
        except (TypeError, ValueError):
            category = None
        if category:
            return category
    if category_slug:
        return Category.objects.filter(slug=category_slug).select_related('filter').first()
    return None


class CompareProductsView(APIView):
    """Матрица сравнения. Список гостя на сервер не пишется."""

    permission_classes = [AllowAny]

    def get(self, request):
        ids = parse_ids(request.query_params.get('ids'))
        products = load_products(ids)
        tab_category = load_tab_category(request)
        columns = []
        for product in products:
            category = tab_category or resolve_category(product)
            columns.append(product_column(product, category))
        return Response({
            'max_per_category': max_per_category(),
            'products': columns,
            'groups': build_matrix(products, tab_category),
        })


def read_product_id(data):
    raw = data.get('product_id', data.get('productId', data.get('id')))
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


@transaction.atomic
def add_compare_item(user, product_id, category_id=None, category_slug=None):
    product = Product.objects.filter(pk=product_id).prefetch_related('category').first()
    if product is None:
        return None, 'Товар не найден', 404
    existing = (
        CompareItem.objects.filter(user=user, product=product)
        .select_related('category')
        .first()
    )
    if existing:
        return existing, None, 200
    category = resolve_category(product, category_id, category_slug)
    if category is None:
        return None, 'У товара нет категории', 400
    current = CompareItem.objects.filter(user=user, category=category).count()
    limit = max_per_category()
    if current >= limit:
        return None, f'В этой категории уже {limit} товаров', 400
    last = (
        CompareItem.objects.filter(user=user)
        .order_by('-position')
        .values_list('position', flat=True)
        .first()
    ) or 0
    item = CompareItem.objects.create(
        user=user,
        product=product,
        category=category,
        position=last + 1,
    )
    item = CompareItem.objects.select_related('category').get(pk=item.pk)
    return item, None, 201


class CompareListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(list_payload(request.user))


class CompareAddView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        product_id = read_product_id(request.data)
        if not product_id:
            return Response({'error': 'Укажите product_id'}, status=400)
        item, error, code = add_compare_item(
            request.user,
            product_id,
            request.data.get('category_id', request.data.get('categoryId')),
            request.data.get('category_slug', request.data.get('categorySlug')),
        )
        if error:
            status = 404 if code == 404 else 400
            body = {'error': error}
            if 'уже' in error:
                body['code'] = 'limit'
            return Response(body, status=status)
        return Response({
            'max_per_category': max_per_category(),
            'item': item_payload(item),
        }, status=code)


class CompareRemoveView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        product_id = read_product_id(request.data)
        if not product_id:
            return Response({'error': 'Укажите product_id'}, status=400)
        CompareItem.objects.filter(user=request.user, product_id=product_id).delete()
        return Response(list_payload(request.user))


class CompareClearView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        category_id = request.data.get('category_id', request.data.get('categoryId'))
        queryset = CompareItem.objects.filter(user=request.user)
        if category_id not in (None, '', 'null'):
            try:
                queryset = queryset.filter(category_id=int(category_id))
            except (TypeError, ValueError):
                return Response({'error': 'Некорректная категория'}, status=400)
        queryset.delete()
        return Response(list_payload(request.user))


class CompareSyncView(APIView):
    """Сливает гостевой список в аккаунт. Чужие товары не удаляет."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        raw_items = request.data.get('items') or []
        if not isinstance(raw_items, list):
            return Response({'error': 'Ожидается список items'}, status=400)
        skipped = 0
        for raw in raw_items:
            if not isinstance(raw, dict):
                continue
            product_id = read_product_id(raw)
            if not product_id:
                continue
            _, error, _code = add_compare_item(
                request.user,
                product_id,
                raw.get('category_id', raw.get('categoryId')),
                raw.get('category_slug', raw.get('categorySlug')),
            )
            if error and 'уже' in error:
                skipped += 1
        payload = list_payload(request.user)
        payload['skipped'] = skipped
        return Response(payload)
