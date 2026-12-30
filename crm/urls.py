from django.urls import path

from crm.views import DeliveryDetailView, DeliveryJournalView, DeliveryRetryView

urlpatterns = [
    path('delivery-journal/', DeliveryJournalView.as_view(), name='crm-delivery-journal'),
    path('deliveries/<int:pk>/', DeliveryDetailView.as_view(), name='crm-delivery-detail'),
    path('deliveries/<int:pk>/retry/', DeliveryRetryView.as_view(), name='crm-delivery-retry'),
]
