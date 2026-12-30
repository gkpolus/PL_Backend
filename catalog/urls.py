from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import CategoryViewSet, SubcategoryViewSet, UpdateCategoryViewSet, SubsubcategoryViewSet, \
    CatalogFilterViewSet

router = DefaultRouter()
router.register(r'subcategories', SubcategoryViewSet)
router.register(r'subsubcategories', SubsubcategoryViewSet)
router.register(r'categories', CategoryViewSet)
router.register(r'categories/update_order', UpdateCategoryViewSet, basename='update_order')
router.register(r'catalog-filters', CatalogFilterViewSet)

urlpatterns = [
    path('', include(router.urls)),
]