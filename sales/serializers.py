from rest_framework import serializers

from sales.models import Promotion


class PromotionSerializer(serializers.ModelSerializer):
    start_date = serializers.DateTimeField(format='%d %B %Y', required=False)
    end_date = serializers.DateTimeField(format='%d %B %Y', required=False)
    class Meta:
        model = Promotion
        fields = '__all__'