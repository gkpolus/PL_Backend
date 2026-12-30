from django.db import IntegrityError, transaction
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from crm.delivery import (
    delivery_for,
    delivery_public_dict,
    enqueue_delivery,
    existing_delivery_for_request,
    request_key_from,
)
from crm.files import validate_uploaded_files
from crm.intake import validate_ticket_contact
from crm.models import STATE_DONE
from crm.sources import get_source
from tickets.calculator import CalculatorError, build_request, read_payload
from tickets.models import (
    TicketCalculationQuantityOfMaterials,
    TicketTender,
    SelectionAnalog,
    TicketWholesalePrices,
    TicketOptPriceItem,
    TicketFileOptPriceItem,
    TicketFileTicketWholesalePrices,
    TicketFileSelectionAnalog,
    TicketFileTicketTender,
    TicketFileTicketCalculationQuantityOfMaterials,
    TicketsCost,
    TicketsCostFile,
    TicketOptPriceList,
    TicketFileTicketOptPriceList,
    TicketAll,
    TicketFileTicketAll,
)
from tickets.phone_fields import clean_text
from tickets.serializers import (
    TicketCalculationQuantityOfMaterialsSerializer,
    TicketTenderSerializer,
    SelectionAnalogSerializer,
    TicketWholesalePricesSerializer,
    TicketOptPriceItemSerializer,
    TicketsCostSerializer,
    TicketOptPriceListSerializer,
    TicketAllSerializer,
)


ALLOWED_STATUSES = ['новый', 'не обработан', 'в обработке', 'обработан']


def ticket_response(serializer_class, ticket, route):
    data = serializer_class(ticket).data
    data['delivery'] = delivery_public_dict(delivery_for(route, ticket.id))
    return data


def replay_existing(request, serializer_class, route):
    request_key = request_key_from(request)
    delivery = existing_delivery_for_request(request_key)
    if not delivery:
        return None, request_key
    source = get_source(delivery.source_kind, delivery.source_id)
    if source is None:
        return None, request_key
    return Response(ticket_response(serializer_class, source, route), status=status.HTTP_201_CREATED), request_key


def create_ticket_record(request, *, route, model, file_model, serializer_class, extra_fields=None,
                         data=None, files=None, request_key=None):
    if request_key is None:
        replay, request_key = replay_existing(request, serializer_class, route)
        if replay:
            return replay

    if data is None:
        data = request.data
    if files is None:
        files = request.FILES.getlist('files')
    file_error = validate_uploaded_files(files)
    if file_error:
        return Response({'error': file_error}, status=status.HTTP_400_BAD_REQUEST)

    contact, contact_error = validate_ticket_contact(
        data.get('phone', ''),
        data.get('email', ''),
        data.get('communication_method', ''),
    )
    if contact_error:
        return Response({'error': contact_error}, status=status.HTTP_400_BAD_REQUEST)

    payload = {
        'phone': contact['phone'],
        'email': contact['email'],
        'text': clean_text(data.get('text', '')),
        'page': clean_text(data.get('page', '')),
    }
    model_fields = {field.name for field in model._meta.fields}
    if 'communication_method' in model_fields:
        payload['communication_method'] = contact['communication_method']
    if extra_fields:
        payload.update(extra_fields)

    with transaction.atomic():
        ticket = model.objects.create(**payload)
        if file_model:
            for uploaded in files:
                file_model.objects.create(ticket=ticket, file=uploaded)
        enqueue_delivery(
            route=route,
            source_kind=route,
            source_id=ticket.id,
            request_key=request_key,
            files_expected=len(files),
        )
    return Response(ticket_response(serializer_class, ticket, route), status=status.HTTP_201_CREATED)


class TicketStatusMixin:
    status_not_found = 'Тикет не найден'

    @action(detail=False, methods=['post'])
    def filter_tickets(self, request):
        status_filter = request.data.get('status')
        queryset = self.get_queryset()
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['patch'])
    def update_status(self, request, pk=None):
        try:
            ticket = self.get_object()
        except self.queryset.model.DoesNotExist:
            return Response({'error': self.status_not_found}, status=status.HTTP_404_NOT_FOUND)

        new_status = request.data.get('status')
        if not new_status:
            return Response({'error': 'Статус не предоставлен'}, status=status.HTTP_400_BAD_REQUEST)
        if new_status not in ALLOWED_STATUSES:
            return Response(
                {'error': f"Недопустимый статус. Допустимые значения: {', '.join(ALLOWED_STATUSES)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        ticket.status = new_status
        ticket.save()
        return Response({'message': f'Статус успешно обновлен на "{new_status}"'}, status=status.HTTP_200_OK)

    def retrieve(self, request, *args, **kwargs):
        ticket = self.get_object()
        data = self.get_serializer(ticket).data
        route = getattr(self, 'crm_route', None)
        if route:
            data['delivery'] = delivery_public_dict(delivery_for(route, ticket.id))
        return Response(data)


class TicketCalculationQuantityOfMaterialsSerializerViewSet(TicketStatusMixin, viewsets.ModelViewSet):
    queryset = TicketCalculationQuantityOfMaterials.objects.all().order_by('-creation_date')
    serializer_class = TicketCalculationQuantityOfMaterialsSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    crm_route = 'search_items'

    def create(self, request, *args, **kwargs):
        return create_ticket_record(
            request,
            route='search_items',
            model=TicketCalculationQuantityOfMaterials,
            file_model=TicketFileTicketCalculationQuantityOfMaterials,
            serializer_class=self.serializer_class,
        )


class TicketTenderViewSet(TicketStatusMixin, viewsets.ModelViewSet):
    queryset = TicketTender.objects.all()
    serializer_class = TicketTenderSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    crm_route = 'tender'

    def create(self, request, *args, **kwargs):
        return create_ticket_record(
            request,
            route='tender',
            model=TicketTender,
            file_model=TicketFileTicketTender,
            serializer_class=self.serializer_class,
        )


class SelectionAnalogViewSet(TicketStatusMixin, viewsets.ModelViewSet):
    queryset = SelectionAnalog.objects.all()
    serializer_class = SelectionAnalogSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    crm_route = 'analog'
    status_not_found = 'Аналог не найден'

    def create(self, request, *args, **kwargs):
        return create_ticket_record(
            request,
            route='analog',
            model=SelectionAnalog,
            file_model=TicketFileSelectionAnalog,
            serializer_class=self.serializer_class,
        )


class TicketWholesalePricesViewSet(TicketStatusMixin, viewsets.ModelViewSet):
    queryset = TicketWholesalePrices.objects.all()
    serializer_class = TicketWholesalePricesSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    crm_route = 'wholesale_prices'
    status_not_found = 'Аналог не найден'

    def create(self, request, *args, **kwargs):
        return create_ticket_record(
            request,
            route='wholesale_prices',
            model=TicketWholesalePrices,
            file_model=TicketFileTicketWholesalePrices,
            serializer_class=self.serializer_class,
        )


class TicketOptPriceItemViewSet(TicketStatusMixin, viewsets.ModelViewSet):
    queryset = TicketOptPriceItem.objects.all()
    serializer_class = TicketOptPriceItemSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    crm_route = 'get_opt'
    status_not_found = 'Аналог не найден'

    def create(self, request, *args, **kwargs):
        return create_ticket_record(
            request,
            route='get_opt',
            model=TicketOptPriceItem,
            file_model=TicketFileOptPriceItem,
            serializer_class=self.serializer_class,
            extra_fields={'inn': clean_text(request.data.get('inn', ''))},
        )


class TicketsCostViewSet(TicketStatusMixin, viewsets.ModelViewSet):
    queryset = TicketsCost.objects.all()
    serializer_class = TicketsCostSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    crm_route = 'tickets_cost'
    status_not_found = 'Аналог не найден'

    def create(self, request, *args, **kwargs):
        return create_ticket_record(
            request,
            route='tickets_cost',
            model=TicketsCost,
            file_model=TicketsCostFile,
            serializer_class=self.serializer_class,
            extra_fields={'inn': clean_text(request.data.get('inn', ''))},
        )


class TicketOptPriceListViewSet(TicketStatusMixin, viewsets.ModelViewSet):
    queryset = TicketOptPriceList.objects.all()
    serializer_class = TicketOptPriceListSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    crm_route = 'opt_price_list'

    def create(self, request, *args, **kwargs):
        return create_ticket_record(
            request,
            route='opt_price_list',
            model=TicketOptPriceList,
            file_model=TicketFileTicketOptPriceList,
            serializer_class=self.serializer_class,
        )


class TicketALlViewSet(TicketStatusMixin, viewsets.ModelViewSet):
    queryset = TicketAll.objects.all().order_by('-creation_date')
    serializer_class = TicketAllSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    crm_route = 'tickets_all'

    def create(self, request, *args, **kwargs):
        return create_ticket_record(
            request,
            route='tickets_all',
            model=TicketAll,
            file_model=TicketFileTicketAll,
            serializer_class=self.serializer_class,
            extra_fields={
                'ticket_name': clean_text(request.data.get('ticket_name', '')),
                'user_name': clean_text(request.data.get('user_name') or request.data.get('name') or ''),
                'user_address': clean_text(request.data.get('user_address', '')),
                'inn': clean_text(request.data.get('inn', '')),
            },
        )

    @action(detail=False, methods=['post'], authentication_classes=[])
    def calculator(self, request):
        try:
            payload, key = read_payload(request.data)
            existing = existing_delivery_for_request(key)
            if existing:
                return self._calculator_response(key, existing)
            projects = request.FILES.getlist('project')
            if len(projects) > 1:
                raise CalculatorError('project')
            prepared = build_request(payload, projects[0] if projects else None)
        except CalculatorError as exc:
            return Response({'error': exc.code}, status=status.HTTP_400_BAD_REQUEST)

        try:
            response = create_ticket_record(
                request,
                route='tickets_all',
                model=TicketAll,
                file_model=TicketFileTicketAll,
                serializer_class=self.serializer_class,
                request_key=key,
                **prepared,
            )
        except IntegrityError:
            existing = existing_delivery_for_request(key)
            if not existing:
                raise
            return self._calculator_response(key, existing)
        if response.status_code != status.HTTP_201_CREATED:
            return response
        return self._calculator_response(key, delivery_for('tickets_all', response.data['id']))

    @staticmethod
    def _calculator_response(key, delivery):
        if delivery is not None and delivery.route != 'tickets_all':
            return Response({'error': 'conflict'}, status=status.HTTP_409_CONFLICT)
        return Response({
            'accepted': True,
            'id': key,
            'delivered': bool(delivery and delivery.state == STATE_DONE),
        }, status=status.HTTP_201_CREATED)
