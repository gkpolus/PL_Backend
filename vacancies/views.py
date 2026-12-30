import json

from django.db import transaction
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Vacancy, VacancyApplication
from .serializers import VacancyApplicationSerializer, VacancySerializer


class VacancyPagination(PageNumberPagination):
    page_size = 12
    page_size_query_param = 'page_size'
    max_page_size = 100


class VacancyViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    serializer_class = VacancySerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    pagination_class = VacancyPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['title', 'city', 'short_description']
    filterset_fields = ['is_published', 'employment_type', 'city']
    ordering_fields = ['position', 'created_at', 'title']

    def get_queryset(self):
        qs = Vacancy.objects.all()
        # Admin lists with ?all=1; public storefront gets published only
        if self.request.query_params.get('all') == '1':
            return qs
        if self.action in ('list', 'retrieve'):
            return qs.filter(is_published=True)
        return qs

    def create(self, request, *args, **kwargs):
        data = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
        content = data.get('content')
        if isinstance(content, str):
            try:
                data['content'] = json.loads(content)
            except json.JSONDecodeError:
                pass
        for bool_field in ('is_published', 'meta_robots'):
            if bool_field in data:
                val = data.get(bool_field)
                if isinstance(val, str):
                    data[bool_field] = val.lower() in ('1', 'true', 'yes', 'on')
        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        data = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
        content = data.get('content', instance.content)
        if isinstance(content, str):
            try:
                content = json.loads(content)
            except json.JSONDecodeError:
                pass
            data['content'] = content
        for bool_field in ('is_published', 'meta_robots'):
            if bool_field in data:
                val = data.get(bool_field)
                if isinstance(val, str):
                    data[bool_field] = val.lower() in ('1', 'true', 'yes', 'on')
        serializer = self.get_serializer(instance, data=data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)

    @action(detail=False, methods=['post'])
    def update_order(self, request):
        order = request.data.get('order', [])
        if not order:
            return Response({'error': 'Order list is required'}, status=status.HTTP_400_BAD_REQUEST)
        items = {item.id: item for item in Vacancy.objects.filter(id__in=order)}
        with transaction.atomic():
            for index, item_id in enumerate(order, start=1):
                if item_id in items:
                    items[item_id].position = index
                    items[item_id].save(update_fields=['position'])
        return Response({'status': 'Order updated successfully'})

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])
        if not ids:
            return Response({'error': 'Не указаны ID'}, status=status.HTTP_400_BAD_REQUEST)
        deleted_count, _ = Vacancy.objects.filter(id__in=ids).delete()
        return Response({'message': f'Удалено {deleted_count}', 'deleted_ids': ids})

    @action(detail=False, methods=['GET'])
    def check_slug(self, request):
        slug = request.query_params.get('slug', '').strip()
        if not slug:
            return Response({'error': 'Параметр slug обязателен'}, status=status.HTTP_400_BAD_REQUEST)
        qs = Vacancy.objects.filter(slug=slug)
        exclude_id = request.query_params.get('exclude')
        if exclude_id:
            qs = qs.exclude(id=exclude_id)
        exists = qs.exists()
        return Response({
            'exists': exists,
            'slug': slug,
            'message': 'Вакансия с таким slug уже существует' if exists else 'Slug доступен',
        })


class VacancyViewSetSlug(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    serializer_class = VacancySerializer
    lookup_field = 'slug'
    pagination_class = VacancyPagination

    def get_queryset(self):
        qs = Vacancy.objects.all()
        auth = self.request.headers.get('Authorization') or ''
        if not auth.startswith('Bearer ') and self.request.query_params.get('admin') != '1':
            qs = qs.filter(is_published=True)
        return qs


class VacancyApplicationViewSet(viewsets.ModelViewSet):
    permission_classes = [AllowAny]
    serializer_class = VacancyApplicationSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    queryset = VacancyApplication.objects.select_related('vacancy').all()
    http_method_names = ['get', 'post', 'patch', 'head', 'options']

    def create(self, request, *args, **kwargs):
        vacancy_id = request.data.get('vacancy')
        if not vacancy_id:
            return Response({'error': 'Поле vacancy обязательно'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            vacancy = Vacancy.objects.get(pk=vacancy_id, is_published=True)
        except Vacancy.DoesNotExist:
            return Response({'error': 'Вакансия не найдена'}, status=status.HTTP_404_NOT_FOUND)

        application = VacancyApplication.objects.create(
            vacancy=vacancy,
            user_name=request.data.get('user_name', ''),
            phone=request.data.get('phone', ''),
            email=request.data.get('email', ''),
            text=request.data.get('text', ''),
            page=request.data.get('page', ''),
            resume=request.FILES.get('resume') or request.FILES.get('file'),
            status='новый',
        )
        serializer = self.get_serializer(application)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['post'])
    def filter_tickets(self, request):
        status_filter = request.data.get('status')
        queryset = self.get_queryset()
        if status_filter and status_filter != 'все':
            queryset = queryset.filter(status=status_filter)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['patch'])
    def update_status(self, request, pk=None):
        application = self.get_object()
        new_status = request.data.get('status')
        allowed = ['новый', 'не обработан', 'в обработке', 'обработан']
        if not new_status or new_status not in allowed:
            return Response(
                {'error': f'Недопустимый статус. Допустимые: {", ".join(allowed)}'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        application.status = new_status
        application.save(update_fields=['status'])
        return Response({'message': f"Статус успешно обновлен на '{new_status}'"})


@api_view(['PUT', 'PATCH'])
@permission_classes([AllowAny])
def update_vacancy_raw(request, pk):
    try:
        vacancy = Vacancy.objects.get(pk=pk)
    except Vacancy.DoesNotExist:
        return Response({'error': 'Vacancy not found'}, status=status.HTTP_404_NOT_FOUND)

    for field in (
        'title', 'slug', 'city', 'salary_from', 'salary_to', 'employment_type',
        'short_description', 'position', 'seo_tags', 'seo_description',
        'seo_keywords', 'seo_title', 'alt_image', 'title_image',
    ):
        if field in request.data:
            setattr(vacancy, field, request.data.get(field))

    if 'is_published' in request.data:
        val = request.data.get('is_published')
        if isinstance(val, str):
            vacancy.is_published = val.lower() in ('1', 'true', 'yes', 'on')
        else:
            vacancy.is_published = bool(val)

    if 'meta_robots' in request.data:
        val = request.data.get('meta_robots')
        if isinstance(val, str):
            vacancy.meta_robots = val.lower() in ('1', 'true', 'yes', 'on')
        else:
            vacancy.meta_robots = bool(val)

    content_data = request.data.get('content', vacancy.content)
    if isinstance(content_data, str):
        try:
            content_data = json.loads(content_data)
        except json.JSONDecodeError:
            return Response({'error': 'Invalid JSON in content'}, status=status.HTTP_400_BAD_REQUEST)
    vacancy.content = content_data

    if 'image' in request.data:
        image = request.data.get('image')
        if image == '' or image is None:
            vacancy.image.delete(save=False)
            vacancy.image = None
        elif hasattr(image, 'read'):
            vacancy.image = image

    vacancy.save()
    return Response(VacancySerializer(vacancy, context={'request': request}).data)
