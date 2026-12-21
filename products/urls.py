from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .compare_views import (
    CompareAddView,
    CompareClearView,
    CompareListView,
    CompareProductsView,
    CompareRemoveView,
    CompareSyncView,
)
from .faq_api import ProductFaqBulkView, ProductFaqExportView
from .views import ProductViewSet, BrandViewSet, ManufacturerViewSet, RelevantProductsView, ProductViewSetItem, \
    ProductSearchView, PromoCodeViewSet, TagsViewSet, ProductDynamicParameters, DynamicParameterViewSet, \
    DynamicParameterTypeViewSet, ProductEditViewSet, AttributesViewSet, ProductGroupViewSet, \
    ProductDynamicAttributeViewSet, DocumentsViewSet, get_products_by_slug, ViewedProductViewSet, FavoriteProductViewSet, FavoriteListViewSet, \
    product_recommendations, GroupAttributeViewSet, BoothViewSet, BoothCategoryViewSet, BoothSubcategoryViewSet, \
    BoothPropertyViewSet, ExtraOptionViewSet, BoothEditViewSet, BoothEditSlugViewSet, \
    BoothPropertyChoiceNestedCreateView, BoothPropertyChoiceListView, BoothDetailViewSet, BoothsGroupsAPIView, \
    ProductDetailView, download_product_document

router = DefaultRouter()
router.register(r'products', ProductViewSet)
router.register(r'products/get_product', ProductEditViewSet, basename="get_product")
router.register(r'brands', BrandViewSet)
router.register(r'documents', DocumentsViewSet)
router.register(r'manufacturers', ManufacturerViewSet)
router.register(r'productitem', ProductViewSetItem, basename='productitem')
router.register(r'product-ditails', ProductDetailView, basename='product-ditails')
router.register(r'promocodes', PromoCodeViewSet, basename='promocodes')
router.register(r'tags', TagsViewSet, basename='tags'),
router.register(r'product_dynamic_parameters', ProductDynamicParameters, basename='product_dynamic_parameters')
router.register(r'dynamic-parameters', DynamicParameterViewSet, basename='dynamic-parameter')
router.register(r'dynamic-parameters-type', DynamicParameterTypeViewSet, basename='dynamic-parameter-type'),
router.register(r'attributes', AttributesViewSet, basename='attributes'),
router.register(r'product-groups', ProductGroupViewSet, basename='product-groups'),
router.register(r'group-attributes', GroupAttributeViewSet, basename='group-attributes'),
router.register(r'ProductDynamicAttributeViewSet', ProductDynamicAttributeViewSet, basename='ProductDynamicAttributeViewSet'),
router.register('viewed_products', ViewedProductViewSet, basename='viewed_products')
router.register('favorites', FavoriteProductViewSet, basename='favorites')
router.register('favorite-lists', FavoriteListViewSet, basename='favorite-lists')

router.register(r'booths', BoothViewSet)
router.register(r'booths/get_booth', BoothEditViewSet, basename="get_booth")
router.register(r'booths/get_booth_detail_api', BoothDetailViewSet, basename="get_booth_detail_api")
router.register(r'booths/get_booth_slug', BoothEditSlugViewSet, basename="get_booth_slug")
router.register(r'booths_groups', BoothsGroupsAPIView, basename="booths_groups")
router.register(r'booths_categories', BoothCategoryViewSet)
router.register(r'booths_subcategories', BoothSubcategoryViewSet)
router.register(r'booths_properties', BoothPropertyViewSet)
router.register(r'booths_options', ExtraOptionViewSet)


urlpatterns = [
    path('products/faq-export/', ProductFaqExportView.as_view(), name='product-faq-export'),
    path('products/faq-bulk/', ProductFaqBulkView.as_view(), name='product-faq-bulk'),
    path('compare/products/', CompareProductsView.as_view(), name='compare-products'),
    path('compare/add/', CompareAddView.as_view(), name='compare-add'),
    path('compare/remove/', CompareRemoveView.as_view(), name='compare-remove'),
    path('compare/clear/', CompareClearView.as_view(), name='compare-clear'),
    path('compare/sync/', CompareSyncView.as_view(), name='compare-sync'),
    path('compare/', CompareListView.as_view(), name='compare-list'),
    path('', include(router.urls)),
    path('get-products/', RelevantProductsView.as_view(), name='relevant-products'),
    path('search/', ProductSearchView.as_view(), name='product-search'),
    path('relevant_products/', get_products_by_slug, name='relevant_products'),
    path('recommendations/<int:pk>/', product_recommendations, name='product-recommendations'),
    path('booth-property-choices/', BoothPropertyChoiceListView.as_view(), name='booth-property-choices'),
    path('booth-properties/<int:pk>/choices/', BoothPropertyChoiceNestedCreateView.as_view(), name='booth-property-choices'),
    path('product-documents/<int:pk>/download/', download_product_document, name='product-document-download'),
]