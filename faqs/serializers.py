from rest_framework import serializers

from faqs.models import FAQ, FAQItem


class FAQSerializer(serializers.ModelSerializer):
    class Meta:
        model = FAQ
        fields = '__all__'




class FAQItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = FAQItem
        fields = (
            'id',
            'question',
            'answer',
            'item',
        )