from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import ProductViewSet, OrderViewSet, OrderItemViewSet, PaymentViewSet, CityViewSet, GetOrderViewSet, \
    CreateOrderFromExistingViewSet, payment_status, order_status

# PaymentWebhookViewSet,
router = DefaultRouter()
router.register(r'products', ProductViewSet)
router.register(r'orders', OrderViewSet)
router.register(r'order-items', OrderItemViewSet)
router.register(r'payments', PaymentViewSet, basename='payment')
router.register(r'copy-order', CreateOrderFromExistingViewSet, basename='copy-order')
# router.register(r'callback', PaymentWebhookViewSet, basename='payment-webhook')
router.register(r'cities', CityViewSet)
router.register(r'get-orders', GetOrderViewSet, basename='get-orders')
urlpatterns = [
    path('', include(router.urls)),
    path('payments/payment-status/<int:order_id>/', payment_status, name='payment_status'),
    path('orders/status/<int:order_id>/', order_status, name='order_status'),
]