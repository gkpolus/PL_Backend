from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import FAQViewSet, FAQRetrieveUpdateDestroyView, FAQBulkDeleteView, FAQItemViewSet

router = DefaultRouter()
router.register(r'faqs', FAQViewSet)
router.register(r'faqs_items', FAQItemViewSet, basename='faqs_items')
urlpatterns = [
    path('', include(router.urls)),
    path('faqs/<int:pk>/', FAQRetrieveUpdateDestroyView.as_view(), name='faq-detail'),
    path('faqs/bulk_delete/', FAQBulkDeleteView.as_view(), name='faq-bulk-delete'),
]