from django.shortcuts import render
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from tickets.models import TicketCalculationQuantityOfMaterials, TicketTender, SelectionAnalog, TicketWholesalePrices, \
    TicketOptPriceItem, TicketFileOptPriceItem, TicketFileTicketWholesalePrices, TicketFileSelectionAnalog, \
    TicketFileTicketTender, TicketFileTicketCalculationQuantityOfMaterials, TicketsCost, TicketsCostFile, \
    TicketOptPriceList, TicketAll, TicketFileTicketAll
from tickets.phone_fields import clean_text, normalize_phone
from tickets.serializers import TicketCalculationQuantityOfMaterialsSerializer, TicketTenderSerializer, \
    SelectionAnalogSerializer, TicketWholesalePricesSerializer, TicketsCostSerializer, TicketOptPriceListSerializer, \
    TicketAllSerializer


def checked_phone(raw, required=True):
    cleaned = clean_text(raw)
    if not cleaned:
        if not required:
            return "", None
        return None, Response(
            {"error": "Укажите телефон для связи"},
            status=status.HTTP_400_BAD_REQUEST,
        )
    phone = normalize_phone(cleaned)
    if not phone:
        return None, Response(
            {"error": "Укажите телефон цифрами, без букв"},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return phone, None


# Create your views here.

class TicketCalculationQuantityOfMaterialsSerializerViewSet(viewsets.ModelViewSet):
    queryset = TicketCalculationQuantityOfMaterials.objects.all().order_by('-creation_date')
    serializer_class = TicketCalculationQuantityOfMaterialsSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def create(self, request, *args, **kwargs):
        phone, phone_error = checked_phone(request.data.get('phone'))
        if phone_error:
            return phone_error
        email = clean_text(request.data.get('email', ''))
        text = clean_text(request.data.get('text', ''))
        page = clean_text(request.data.get('page'))

        ticket = TicketCalculationQuantityOfMaterials.objects.create(
            phone=phone,
            email=email,
            text=text,
            page=page
        )

        for file in request.FILES.getlist('files'):
            TicketFileTicketCalculationQuantityOfMaterials.objects.create(ticket=ticket, file=file)

        serializer = self.get_serializer(ticket)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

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
            new_status = request.data.get('status')

            if not new_status:
                return Response(
                    {"error": "Статус не предоставлен"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Проверяем, что статус допустимый (добавьте свои проверки)
            allowed_statuses = ['новый', 'не обработан', 'в обработке', 'обработан']
            if new_status not in allowed_statuses:
                return Response(
                    {"error": f"Недопустимый статус. Допустимые значения: {', '.join(allowed_statuses)}"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            ticket.status = new_status
            ticket.save()

            return Response(
                {"message": f"Статус успешно обновлен на '{new_status}'"},
                status=status.HTTP_200_OK
            )

        except TicketCalculationQuantityOfMaterials.DoesNotExist:
            return Response(
                {"error": "Тикет не найден"},
                status=status.HTTP_404_NOT_FOUND
            )

class TicketCalculationQuantityOfMaterialsSerializerViewSet(viewsets.ModelViewSet):
    queryset = TicketCalculationQuantityOfMaterials.objects.all().order_by('-creation_date')
    serializer_class = TicketCalculationQuantityOfMaterialsSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def create(self, request, *args, **kwargs):
        phone, phone_error = checked_phone(request.data.get('phone'))
        if phone_error:
            return phone_error
        email = clean_text(request.data.get('email', ''))
        text = clean_text(request.data.get('text', ''))
        page = clean_text(request.data.get('page'))

        ticket = TicketCalculationQuantityOfMaterials.objects.create(
            phone=phone,
            email=email,
            text=text,
            page=page
        )

        for file in request.FILES.getlist('files'):
            TicketFileTicketCalculationQuantityOfMaterials.objects.create(ticket=ticket, file=file)

        serializer = self.get_serializer(ticket)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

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
            new_status = request.data.get('status')

            if not new_status:
                return Response(
                    {"error": "Статус не предоставлен"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Проверяем, что статус допустимый (добавьте свои проверки)
            allowed_statuses = ['новый', 'не обработан', 'в обработке', 'обработан']
            if new_status not in allowed_statuses:
                return Response(
                    {"error": f"Недопустимый статус. Допустимые значения: {', '.join(allowed_statuses)}"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            ticket.status = new_status
            ticket.save()

            return Response(
                {"message": f"Статус успешно обновлен на '{new_status}'"},
                status=status.HTTP_200_OK
            )

        except TicketCalculationQuantityOfMaterials.DoesNotExist:
            return Response(
                {"error": "Тикет не найден"},
                status=status.HTTP_404_NOT_FOUND
            )

class TicketTenderViewSet(viewsets.ModelViewSet):
    queryset = TicketTender.objects.all()
    serializer_class = TicketTenderSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def create(self, request, *args, **kwargs):
        phone, phone_error = checked_phone(request.data.get('phone'))
        if phone_error:
            return phone_error
        email = clean_text(request.data.get('email'))
        text = clean_text(request.data.get('text'))
        page = clean_text(request.data.get('page'))

        ticket = TicketTender.objects.create(
            phone=phone,
            email=email,
            text=text,
            page=page
        )

        for file in request.FILES.getlist('files'):
            TicketFileTicketTender.objects.create(ticket=ticket, file=file)

        serializer = self.get_serializer(ticket)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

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
            new_status = request.data.get('status')

            if not new_status:
                return Response(
                    {"error": "Статус не предоставлен"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Проверяем, что статус допустимый (добавьте свои проверки)
            allowed_statuses = ['новый', 'не обработан', 'в обработке', 'обработан']
            if new_status not in allowed_statuses:
                return Response(
                    {"error": f"Недопустимый статус. Допустимые значения: {', '.join(allowed_statuses)}"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            ticket.status = new_status
            ticket.save()

            return Response(
                {"message": f"Статус успешно обновлен на '{new_status}'"},
                status=status.HTTP_200_OK
            )

        except TicketTender.DoesNotExist:
            return Response(
                {"error": "Тикет не найден"},
                status=status.HTTP_404_NOT_FOUND
            )


class SelectionAnalogViewSet(viewsets.ModelViewSet):
    queryset = SelectionAnalog.objects.all()
    serializer_class = SelectionAnalogSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def create(self, request, *args, **kwargs):
        phone, phone_error = checked_phone(request.data.get('phone'))
        if phone_error:
            return phone_error
        email = clean_text(request.data.get('email'))
        text = clean_text(request.data.get('text'))
        page = clean_text(request.data.get('page'))

        ticket = SelectionAnalog.objects.create(
            phone=phone,
            email=email,
            text=text,
            page=page
        )

        for file in request.FILES.getlist('files'):
            TicketFileSelectionAnalog.objects.create(ticket=ticket, file=file)

        serializer = self.get_serializer(ticket)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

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
            analog = self.get_object()
            new_status = request.data.get('status')

            if not new_status:
                return Response(
                    {"error": "Статус не предоставлен"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Проверяем, что статус допустимый (добавьте свои проверки)
            allowed_statuses = ['новый', 'не обработан', 'в обработке', 'обработан']
            if new_status not in allowed_statuses:
                return Response(
                    {"error": f"Недопустимый статус. Допустимые значения: {', '.join(allowed_statuses)}"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            analog.status = new_status
            analog.save()

            return Response(
                {"message": f"Статус успешно обновлен на '{new_status}'"},
                status=status.HTTP_200_OK
            )

        except SelectionAnalog.DoesNotExist:
            return Response(
                {"error": "Аналог не найден"},
                status=status.HTTP_404_NOT_FOUND
            )


class TicketWholesalePricesViewSet(viewsets.ModelViewSet):
    queryset = TicketWholesalePrices.objects.all()
    serializer_class = TicketWholesalePricesSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    def create(self, request, *args, **kwargs):
        phone, phone_error = checked_phone(request.data.get('phone', ''))
        if phone_error:
            return phone_error
        email = clean_text(request.data.get('email', ''))
        text = clean_text(request.data.get('text', ''))
        page = clean_text(request.data.get('page', ''))

        ticket = TicketWholesalePrices.objects.create(
            phone=phone,
            email=email,
            text=text,
            page=page
        )

        for file in request.FILES.getlist('files'):
            TicketFileTicketWholesalePrices.objects.create(ticket=ticket, file=file)

        serializer = self.get_serializer(ticket)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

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
            analog = self.get_object()
            new_status = request.data.get('status')

            if not new_status:
                return Response(
                    {"error": "Статус не предоставлен"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Проверяем, что статус допустимый (добавьте свои проверки)
            allowed_statuses = ['новый', 'не обработан', 'в обработке', 'обработан']
            if new_status not in allowed_statuses:
                return Response(
                    {"error": f"Недопустимый статус. Допустимые значения: {', '.join(allowed_statuses)}"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            analog.status = new_status
            analog.save()

            return Response(
                {"message": f"Статус успешно обновлен на '{new_status}'"},
                status=status.HTTP_200_OK
            )

        except SelectionAnalog.DoesNotExist:
            return Response(
                {"error": "Аналог не найден"},
                status=status.HTTP_404_NOT_FOUND
            )


class TicketOptPriceItemViewSet(viewsets.ModelViewSet):
    queryset = TicketOptPriceItem.objects.all()
    serializer_class = TicketWholesalePricesSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def create(self, request, *args, **kwargs):
        phone, phone_error = checked_phone(request.data.get('phone'))
        if phone_error:
            return phone_error
        email = clean_text(request.data.get('email', ''))
        text = clean_text(request.data.get('text', ''))
        page = clean_text(request.data.get('page'))
        inn = clean_text(request.data.get('inn', ''))

        ticket = TicketOptPriceItem.objects.create(
            phone=phone,
            email=email,
            text=text,
            page=page,
            inn=inn
        )

        for file in request.FILES.getlist('files'):
            TicketFileOptPriceItem.objects.create(ticket=ticket, file=file)

        serializer = self.get_serializer(ticket)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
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
            analog = self.get_object()
            new_status = request.data.get('status')

            if not new_status:
                return Response(
                    {"error": "Статус не предоставлен"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Проверяем, что статус допустимый (добавьте свои проверки)
            allowed_statuses = ['новый', 'не обработан', 'в обработке', 'обработан']
            if new_status not in allowed_statuses:
                return Response(
                    {"error": f"Недопустимый статус. Допустимые значения: {', '.join(allowed_statuses)}"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            analog.status = new_status
            analog.save()

            return Response(
                {"message": f"Статус успешно обновлен на '{new_status}'"},
                status=status.HTTP_200_OK
            )

        except SelectionAnalog.DoesNotExist:
            return Response(
                {"error": "Аналог не найден"},
                status=status.HTTP_404_NOT_FOUND
            )




class TicketsCostViewSet(viewsets.ModelViewSet):
    queryset = TicketsCost.objects.all()
    serializer_class = TicketsCostSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def create(self, request, *args, **kwargs):
        raw_phone = request.data.get('phone', '')
        phone, phone_error = checked_phone(raw_phone, required=bool(clean_text(raw_phone)))
        if phone_error:
            return phone_error
        email = clean_text(request.data.get('email', ''))
        text = clean_text(request.data.get('text', ''))
        page = clean_text(request.data.get('page', ''))
        inn = clean_text(request.data.get('inn', ''))

        ticket = TicketsCost.objects.create(
            phone=phone,
            email=email,
            text=text,
            page=page,
            inn=inn,
        )

        for file in request.FILES.getlist('files'):
            TicketsCostFile.objects.create(ticket=ticket, file=file)

        serializer = self.get_serializer(ticket)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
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
            analog = self.get_object()
            new_status = request.data.get('status')

            if not new_status:
                return Response(
                    {"error": "Статус не предоставлен"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Проверяем, что статус допустимый (добавьте свои проверки)
            allowed_statuses = ['новый', 'не обработан', 'в обработке', 'обработан']
            if new_status not in allowed_statuses:
                return Response(
                    {"error": f"Недопустимый статус. Допустимые значения: {', '.join(allowed_statuses)}"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            analog.status = new_status
            analog.save()

            return Response(
                {"message": f"Статус успешно обновлен на '{new_status}'"},
                status=status.HTTP_200_OK
            )

        except SelectionAnalog.DoesNotExist:
            return Response(
                {"error": "Аналог не найден"},
                status=status.HTTP_404_NOT_FOUND
            )










class TicketOptPriceListViewSet(viewsets.ModelViewSet):
    queryset = TicketOptPriceList.objects.all()
    serializer_class = TicketOptPriceListSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def create(self, request, *args, **kwargs):
        phone, phone_error = checked_phone(request.data.get('phone', ''))
        if phone_error:
            return phone_error
        email = clean_text(request.data.get('email', ''))
        text = clean_text(request.data.get('text', ''))
        page = clean_text(request.data.get('page'))
        communication_method = clean_text(request.data.get('communication_method', ''))

        ticket = TicketOptPriceList.objects.create(
            phone=phone,
            email=email,
            text=text,
            page=page,
            communication_method=communication_method
        )

        # for file in request.FILES.getlist('files'):
        #     TicketFileTicketCalculationQuantityOfMaterials.objects.create(ticket=ticket, file=file)

        serializer = self.get_serializer(ticket)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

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
            new_status = request.data.get('status')

            if not new_status:
                return Response(
                    {"error": "Статус не предоставлен"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Проверяем, что статус допустимый (добавьте свои проверки)
            allowed_statuses = ['новый', 'не обработан', 'в обработке', 'обработан']
            if new_status not in allowed_statuses:
                return Response(
                    {"error": f"Недопустимый статус. Допустимые значения: {', '.join(allowed_statuses)}"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            ticket.status = new_status
            ticket.save()

            return Response(
                {"message": f"Статус успешно обновлен на '{new_status}'"},
                status=status.HTTP_200_OK
            )

        except TicketOptPriceList.DoesNotExist:
            return Response(
                {"error": "Тикет не найден"},
                status=status.HTTP_404_NOT_FOUND
            )


class TicketALlViewSet(viewsets.ModelViewSet):
    queryset = TicketAll.objects.all().order_by('-creation_date')
    serializer_class = TicketAllSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def create(self, request, *args, **kwargs):
        raw_phone = request.data.get('phone', '')
        has_files = bool(request.FILES.getlist('files'))
        phone, phone_error = checked_phone(raw_phone, required=not has_files)
        if phone_error:
            return phone_error
        email = clean_text(request.data.get('email', ''))
        text = clean_text(request.data.get('text', ''))
        page = clean_text(request.data.get('page', ''))
        ticket_name = clean_text(request.data.get('ticket_name', ''))
        communication_method = clean_text(request.data.get('communication_method', ''))
        user_name = clean_text(request.data.get('user_name') or request.data.get('name') or '')
        user_address = clean_text(request.data.get('user_address', ''))
        inn = clean_text(request.data.get('inn', ''))

        ticket = TicketAll.objects.create(
            phone=phone,
            email=email,
            text=text,
            page=page,
            ticket_name=ticket_name,
            communication_method=communication_method,
            user_name=user_name,
            user_address=user_address,
            inn=inn
        )

        for file in request.FILES.getlist('files'):
            TicketFileTicketAll.objects.create(ticket=ticket, file=file)

        serializer = self.get_serializer(ticket)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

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
            new_status = request.data.get('status')

            if not new_status:
                return Response(
                    {"error": "Статус не предоставлен"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Проверяем, что статус допустимый (добавьте свои проверки)
            allowed_statuses = ['новый', 'не обработан', 'в обработке', 'обработан']
            if new_status not in allowed_statuses:
                return Response(
                    {"error": f"Недопустимый статус. Допустимые значения: {', '.join(allowed_statuses)}"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            ticket.status = new_status
            ticket.save()

            return Response(
                {"message": f"Статус успешно обновлен на '{new_status}'"},
                status=status.HTTP_200_OK
            )

        except TicketAll.DoesNotExist:
            return Response(
                {"error": "Тикет не найден"},
                status=status.HTTP_404_NOT_FOUND
            )
