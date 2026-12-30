from datetime import date, datetime

from django.db import transaction
from django.db.models import Max
from django.shortcuts import render
from rest_framework.decorators import action
from rest_framework import viewsets, permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from blog.models import Article, ArticleCategory, ArticleTag
from products.models import (
    Booth,
    BoothCategory,
    Brand,
    Category,
    Product,
    Subcategory,
    Subsubcategory,
)
from sales.models import Promotion

from pages.access import (
    HasHomeSlidesAccess, HasSiteScriptsAccess,
    user_can_edit_home_slides, user_has_scripts_permission,
)
from pages.models import (
    index_seo, contacts, why_go, delivery, why_pay, payment_method_block,
    payment_page, garantiya, wholesale, builders, partner, Achievement, HomeSlide,
    SiteScript,
)
from pages.serializers import (
    index_seoSerializer,
    contacts_Serializer,
    why_go_Serializer,
    delivery_Serializer,
    why_pay_Serializer,
    payment_method_block_Serializer,
    payment_page_Serializer,
    garantiya_Serializer,
    wholesale_Serializer,
    builders_Serializer,
    partner_Serializer,
    AchievementSerializer,
    HomeSlideSerializer,
    SiteScriptAdminSerializer,
    SiteScriptPublicSerializer,
)


# Create your views here.

class IndexSeo(viewsets.ModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = index_seo.objects.all()
    serializer_class = index_seoSerializer


class Contacts(viewsets.ModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = contacts.objects.all()
    serializer_class = contacts_Serializer


class WhyGo(viewsets.ModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = why_go.objects.all()
    serializer_class = why_go_Serializer


class Delivery(viewsets.ModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = delivery.objects.all()
    serializer_class = delivery_Serializer


class WhyPay(viewsets.ModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = why_pay.objects.all()
    serializer_class = why_pay_Serializer


class PaymentMethodBlock(viewsets.ModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = payment_method_block.objects.all()
    serializer_class = payment_method_block_Serializer

    def get_queryset(self):
        qs = super().get_queryset()
        audience = self.request.query_params.get("audience")
        if audience:
            qs = qs.filter(audience=audience)
        return qs


class PaymentPage(viewsets.ModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = payment_page.objects.all()
    serializer_class = payment_page_Serializer


class Garantiya(viewsets.ModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = garantiya.objects.all()
    serializer_class = garantiya_Serializer


class Wholesale(viewsets.ModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = wholesale.objects.all()
    serializer_class = wholesale_Serializer


class Builders(viewsets.ModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = builders.objects.all()
    serializer_class = builders_Serializer


class Partner(viewsets.ModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = partner.objects.all()
    serializer_class = partner_Serializer


class Achievements(viewsets.ModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Achievement.objects.all()
    serializer_class = AchievementSerializer

    def get_queryset(self):
        qs = Achievement.objects.all()
        published = self.request.query_params.get('is_published')
        if published is not None:
            qs = qs.filter(is_published=str(published).lower() in ('1', 'true', 'yes'))
        kind = self.request.query_params.get('kind')
        if kind in (Achievement.KIND_ACHIEVEMENT, Achievement.KIND_THANKS):
            qs = qs.filter(kind=kind)
        return qs


class HomeSlides(viewsets.ModelViewSet):
    permission_classes = [HasHomeSlidesAccess]
    queryset = HomeSlide.objects.all()
    serializer_class = HomeSlideSerializer

    def get_queryset(self):
        qs = HomeSlide.objects.all()
        if not user_can_edit_home_slides(self.request.user):
            qs = qs.filter(is_published=True)
        published = self.request.query_params.get('is_published')
        if published is not None:
            qs = qs.filter(is_published=str(published).lower() in ('1', 'true', 'yes'))
        placement = self.request.query_params.get('placement')
        if placement:
            qs = qs.filter(placement=placement)
        return qs

    @staticmethod
    def _next_position(placement):
        last = HomeSlide.objects.filter(placement=placement).aggregate(last=Max('position'))['last']
        return 0 if last is None else last + 1

    def perform_create(self, serializer):
        data = serializer.validated_data
        if 'position' in data:
            serializer.save()
            return
        placement = data.get('placement', HomeSlide.PLACEMENT_MAIN)
        serializer.save(position=self._next_position(placement))

    def perform_update(self, serializer):
        data = serializer.validated_data
        placement = data.get('placement')
        if placement and placement != serializer.instance.placement and 'position' not in data:
            serializer.save(position=self._next_position(placement))
            return
        serializer.save()

    @action(detail=False, methods=['post'])
    def reorder(self, request):
        ids = request.data.get('ids')
        if not isinstance(ids, list) or not ids or not all(type(i) is int for i in ids) or len(set(ids)) != len(ids):
            return Response({'detail': 'Передайте список id баннеров'}, status=400)
        with transaction.atomic():
            slides = {s.id: s for s in HomeSlide.objects.select_for_update().filter(id__in=ids)}
            if len(slides) != len(ids):
                return Response({'detail': 'Список баннеров устарел, обновите страницу'}, status=400)
            if len({s.placement for s in slides.values()}) > 1:
                return Response({'detail': 'Менять порядок можно только внутри одного блока'}, status=400)
            for position, slide_id in enumerate(ids):
                slides[slide_id].position = position
            HomeSlide.objects.bulk_update(slides.values(), ['position'])
        return Response({'ids': ids})


class SiteScripts(viewsets.ModelViewSet):
    permission_classes = [HasSiteScriptsAccess]
    queryset = SiteScript.objects.all()

    def _can_manage(self):
        return user_has_scripts_permission(self.request.user, 'view')

    def get_queryset(self):
        qs = SiteScript.objects.all()
        if self._can_manage():
            return qs
        return qs.filter(is_enabled=True)

    def get_serializer_class(self):
        if self._can_manage():
            return SiteScriptAdminSerializer
        return SiteScriptPublicSerializer


STATIC_SITEMAP_PAGES = (
    ('/', '1.0'),
    ('/catalog', '0.9'),
    ('/bitovki', '0.9'),
    ('/brands', '0.8'),
    ('/sales', '0.8'),
    ('/blog', '0.8'),
    ('/about', '0.6'),
    ('/contacts', '0.6'),
    ('/delivery', '0.6'),
    ('/pay', '0.6'),
    ('/otzivi', '0.6'),
    ('/faq', '0.5'),
    ('/garantiya', '0.5'),
    ('/wholesale', '0.5'),
    ('/whosaledevelopers', '0.5'),
    ('/partner', '0.5'),
    ('/documents', '0.5'),
    ('/achievements', '0.5'),
    ('/features', '0.5'),
    ('/pricelist', '0.5'),
    ('/count', '0.4'),
    ('/csco', '0.4'),
    ('/why', '0.4'),
)


def _sitemap_date(value):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return None


class SitemapView(APIView):
    """Публичные адреса витрины. Список строится из базы, без ручной пересборки файла."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request):
        urls = []
        seen = set()

        def add(path, priority, lastmod=None):
            if not path or path in seen:
                return
            seen.add(path)
            item = {'path': path, 'priority': priority}
            formatted = _sitemap_date(lastmod)
            if formatted:
                item['lastmod'] = formatted
            urls.append(item)

        for path, priority in STATIC_SITEMAP_PAGES:
            add(path, priority)

        for row in Category.objects.exclude(slug='').values('slug', 'updated_at'):
            add(f"/catalog/{row['slug']}/", '0.7', row['updated_at'])

        for row in (
            Subcategory.objects.exclude(slug='')
            .exclude(category__slug__isnull=True)
            .exclude(category__slug='')
            .values('slug', 'category__slug')
        ):
            add(f"/catalog/{row['category__slug']}/{row['slug']}/", '0.6')

        for row in (
            Subsubcategory.objects.exclude(slug='')
            .exclude(subcategory__slug__isnull=True)
            .exclude(subcategory__slug='')
            .exclude(subcategory__category__slug__isnull=True)
            .exclude(subcategory__category__slug='')
            .values('slug', 'subcategory__slug', 'subcategory__category__slug')
        ):
            add(
                f"/catalog/{row['subcategory__category__slug']}/{row['subcategory__slug']}/{row['slug']}/",
                '0.6',
            )

        for slug in Product.objects.exclude(slug='').values_list('slug', flat=True).iterator(chunk_size=500):
            add(f'/product/{slug}/', '0.8')

        for slug in BoothCategory.objects.exclude(slug='').values_list('slug', flat=True):
            add(f'/bitovki/catalog/{slug}/', '0.7')

        for slug in Booth.objects.exclude(slug='').values_list('slug', flat=True).iterator(chunk_size=500):
            add(f'/bitovka/{slug}/', '0.8')

        for slug in Brand.objects.exclude(slug='').values_list('slug', flat=True):
            add(f'/brands/{slug}', '0.5')

        for slug in Promotion.objects.exclude(slug='').values_list('slug', flat=True):
            add(f'/sales/{slug}/', '0.7')

        for row in ArticleCategory.objects.exclude(slug='').values_list('slug', flat=True):
            add(f'/blog/category/{row}', '0.6')

        for row in Article.objects.exclude(slug='').values('slug', 'created_at'):
            add(f"/blog/article/{row['slug']}", '0.6', row['created_at'])

        for name in ArticleTag.objects.exclude(name__isnull=True).exclude(name='').values_list('name', flat=True):
            add(f'/blog/tags/{name}', '0.4')

        return Response({'urls': urls})