from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from crm.delivery import delivery_public_dict, retry_delivery
from crm.exceptions import BitrixError
from crm.journal import build_journal_page
from crm.models import CrmDelivery
from crm.permissions import HasJournalToken, IsStaffUser


class DeliveryJournalView(APIView):
    authentication_classes = []
    permission_classes = [HasJournalToken]
    http_method_names = ['get', 'head', 'options']

    def get(self, request):
        return Response(build_journal_page(request.query_params))


class DeliveryRetryView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsStaffUser]

    def post(self, request, pk):
        try:
            delivery = CrmDelivery.objects.get(pk=pk)
        except CrmDelivery.DoesNotExist:
            return Response({'error': 'Запись доставки не найдена'}, status=404)
        contact_id = request.data.get('contact_id')
        try:
            delivery = retry_delivery(delivery, selected_contact_id=contact_id)
        except BitrixError:
            return Response({'error': 'Не удалось проверить ключ перед повтором'}, status=502)
        return Response(delivery_public_dict(delivery))


class DeliveryDetailView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsStaffUser]

    def get(self, request, pk):
        try:
            delivery = CrmDelivery.objects.get(pk=pk)
        except CrmDelivery.DoesNotExist:
            return Response({'error': 'Запись доставки не найдена'}, status=404)
        return Response(delivery_public_dict(delivery))
