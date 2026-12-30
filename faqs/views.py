from django.shortcuts import render

# Create your views here.

from rest_framework import viewsets, generics, permissions, status
from rest_framework import filters
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from .models import FAQ, FAQItem
from .serializers import FAQSerializer, FAQItemSerializer


class FAQViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = FAQ.objects.all()
    serializer_class = FAQSerializer
    lookup_field = 'id'


    @action(detail=False, methods=['POST'])
    def bulk_create(self, request):
        serializer = self.get_serializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)

    @action(detail=True, methods=['GET', 'PUT'])
    def detail_edit(self, request, pk=None):
        faq = self.get_object()

        if request.method == 'GET':
            serializer = self.get_serializer(faq)
            return Response(serializer.data)

        elif request.method == 'PUT':
            serializer = self.get_serializer(faq, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)


    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])

        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Проверяем, что все ID существуют
            existing_count = self.queryset.filter(id__in=ids).count()
            if existing_count != len(ids):
                return Response(
                    {'detail': 'Некоторые объекты не найдены'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Массовое удаление
            deleted_count, _ = self.queryset.filter(id__in=ids).delete()

            return Response(
                {'detail': f'Успешно удалено {deleted_count} объектов'},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class FAQListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.AllowAny]
    queryset = FAQ.objects.all()
    serializer_class = FAQSerializer

class FAQRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [permissions.AllowAny]
    queryset = FAQ.objects.all()
    serializer_class = FAQSerializer

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)


class FAQBulkDeleteView(APIView):
    permission_classes = [permissions.AllowAny]

    def delete(self, request):
        ids = request.data.get('ids', [])
        if not ids:
            return Response(
                {'detail': 'No IDs provided for deletion.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Проверяем существование объектов
        existing_ids = FAQ.objects.filter(id__in=ids).values_list('id', flat=True)
        non_existing_ids = set(ids) - set(existing_ids)

        if non_existing_ids:
            return Response(
                {'detail': f'Some objects not found: {non_existing_ids}'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Массовое удаление
        deleted_count, _ = FAQ.objects.filter(id__in=ids).delete()

        return Response(
            {'detail': f'Successfully deleted {deleted_count} objects.'},
            status=status.HTTP_204_NO_CONTENT
        )


class FAQItemViewSet(ModelViewSet):
    queryset = FAQItem.objects.select_related('item').all()
    serializer_class = FAQItemSerializer
    permission_classes = [AllowAny]