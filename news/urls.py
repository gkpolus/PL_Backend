from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    NewsCategoryViewSet,
    NewsItemPartialUpdateView,
    NewsItemViewSet,
    NewsItemViewSetSlug,
    NewsSubcategoryViewSet,
    NewsTagViewSet,
    update_news_item_raw,
)

router = DefaultRouter()
router.register(r'news/items', NewsItemViewSet, basename='news_items')
router.register(r'news/items_slug', NewsItemViewSetSlug, basename='news_items_slug')
router.register(r'news/categories', NewsCategoryViewSet, basename='news_categories')
router.register(r'news/subcategories', NewsSubcategoryViewSet, basename='news_subcategories')
router.register(r'news/tags', NewsTagViewSet, basename='news_tags')

urlpatterns = [
    path('', include(router.urls)),
    path('news/items/<id>/partial-update/', NewsItemPartialUpdateView.as_view(), name='news-item-partial-update'),
    path('news/<int:pk>/update-raw/', update_news_item_raw, name='news-item-update-raw'),
]
