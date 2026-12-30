from orders.models import Order
from tickets.models import (
    SelectionAnalog,
    TicketAll,
    TicketCalculationQuantityOfMaterials,
    TicketOptPriceItem,
    TicketOptPriceList,
    TicketTender,
    TicketWholesalePrices,
    TicketsCost,
)

SOURCE_MODELS = {
    'tickets_all': TicketAll,
    'search_items': TicketCalculationQuantityOfMaterials,
    'tender': TicketTender,
    'analog': SelectionAnalog,
    'wholesale_prices': TicketWholesalePrices,
    'get_opt': TicketOptPriceItem,
    'tickets_cost': TicketsCost,
    'opt_price_list': TicketOptPriceList,
    'order': Order,
}


def get_source(kind, source_id):
    model = SOURCE_MODELS.get(kind)
    if not model:
        return None
    try:
        return model.objects.get(pk=source_id)
    except model.DoesNotExist:
        return None


def origin_id_for(route, source_id):
    return f'{route}:{source_id}'
