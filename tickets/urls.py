from django.urls import path, include
from rest_framework.routers import DefaultRouter

from tickets.views import TicketCalculationQuantityOfMaterialsSerializerViewSet, TicketTenderViewSet, \
    SelectionAnalogViewSet, TicketWholesalePricesViewSet, TicketOptPriceItemViewSet, TicketsCostViewSet, \
    TicketOptPriceListViewSet, TicketALlViewSet

# PaymentWebhookViewSet,
router = DefaultRouter()
router.register(r'search_items', TicketCalculationQuantityOfMaterialsSerializerViewSet)
router.register(r'tender', TicketTenderViewSet)
router.register(r'tickets_all', TicketALlViewSet)
router.register(r'analog', SelectionAnalogViewSet)
router.register(r'wholesale_prices', TicketWholesalePricesViewSet)
router.register(r'get_opt', TicketOptPriceItemViewSet)
router.register(r'tickets_cost', TicketsCostViewSet)
router.register(r'opt_price_list', TicketOptPriceListViewSet)
urlpatterns = [
    path('', include(router.urls)),
]