from django.db.models import Q
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from faqs.services import faq_rows, faq_warnings, parse_faq_pairs, replace_faq
from products.models import Product
from users.models import Permission


class HasProductsAdminPermission(BasePermission):
    message = 'Нет права на товары'

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if getattr(user, 'is_superuser', False):
            return True
        needed = getattr(view, 'products_admin_action', 'view')
        return Permission.objects.filter(
            page__name='products',
            permission_type__name=needed,
        ).filter(
            Q(userrole__userprofile__user=user) | Q(userprofile__user=user)
        ).exists()


class ProductFaqAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [HasProductsAdminPermission]


def _filtered_products(request):
    qs = Product.objects.prefetch_related('faq').order_by('id')
    ids = request.query_params.get('ids') or ''
    articles = request.query_params.get('articles') or ''
    query = (request.query_params.get('q') or request.query_params.get('query') or '').strip()
    if ids:
        qs = qs.filter(id__in=[int(part) for part in ids.split(',') if part.strip().isdigit()])
    if articles:
        qs = qs.filter(article__in=[part.strip() for part in articles.split(',') if part.strip()])
    if query:
        qs = qs.filter(Q(article__icontains=query) | Q(name__icontains=query))
    return qs


def _export_item(product):
    rows = faq_rows(product)
    return {
        'id': product.id,
        'article': product.article,
        'name': product.name,
        'faq': rows,
        'warnings': faq_warnings(product, rows),
    }


class ProductFaqExportView(ProductFaqAPIView):
    products_admin_action = 'view'

    def get(self, request):
        items = [_export_item(product) for product in _filtered_products(request)]
        return Response({'ok': True, 'total': len(items), 'items': items})


class ProductFaqBulkView(ProductFaqAPIView):
    products_admin_action = 'edit'

    def post(self, request):
        items = request.data.get('items') if isinstance(request.data, dict) else None
        if not isinstance(items, list) or not items:
            return Response({'ok': False, 'error': 'Нужен список items'}, status=400)
        results = []
        ok_count = 0
        for index, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                results.append({'index': index, 'ok': False, 'error': 'Элемент должен быть объектом'})
                continue
            product_id = item.get('id') or item.get('product_id')
            article = str(item.get('article') or '').strip()
            try:
                pairs, duplicates = parse_faq_pairs(item.get('faq'))
                product = Product.objects.filter(pk=product_id).first()
                if product is None:
                    raise ValueError('Товар не найден')
                if not article:
                    raise ValueError('Нужен артикул')
                if (product.article or '').strip() != article:
                    raise ValueError(f'Артикул не совпадает: в базе «{product.article}»')
                replace_faq(product, pairs)
            except ValueError as exc:
                results.append({
                    'index': index,
                    'id': product_id,
                    'article': article,
                    'ok': False,
                    'error': str(exc),
                })
                continue
            warnings = faq_warnings(product, pairs, duplicates)
            ok_count += 1
            results.append({
                'id': product.id,
                'article': product.article,
                'name': product.name,
                'ok': True,
                'faq_count': len(pairs),
                'warnings': warnings,
            })
        status_name = 'ok' if ok_count == len(results) else ('partial' if ok_count else 'error')
        return Response({
            'ok': ok_count > 0,
            'status': status_name,
            'items': results,
        }, status=200 if ok_count else 400)
