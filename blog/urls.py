from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import ArticleViewSet, CategoryViewSet, SubcategoryViewSet, ArticlePartialUpdateView, ArticleTagViewset, \
    ArticleViewSetSlug, update_article_raw

router = DefaultRouter()
router.register(r'blog/articles', ArticleViewSet, basename="articles")
router.register(r'blog/articles_slug', ArticleViewSetSlug, basename="articles_slug")
router.register(r'blog/categories', CategoryViewSet, basename='categories')
router.register(r'blog/subcategories', SubcategoryViewSet, basename="subcategories")
router.register(r'blog/tags', ArticleTagViewset, basename="article_tags")

urlpatterns = [
    path('', include(router.urls)),
    path('blog/articles/<id>/partial-update/', ArticlePartialUpdateView.as_view(), name='article-partial-update'),
    path('blog/<int:pk>/update-raw/', update_article_raw, name='article-update-raw'),
]