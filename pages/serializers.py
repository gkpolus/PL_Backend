from rest_framework import serializers

from pages.models import (
    index_seo, contacts, why_go, delivery, why_pay, payment_method_block,
    payment_page, garantiya, wholesale, builders, partner, Achievement,
)


class index_seoSerializer(serializers.ModelSerializer):
    class Meta:
        model = index_seo
        fields = ['id', 'text', 'created_at', 'updated_at']

class contacts_Serializer(serializers.ModelSerializer):
    class Meta:
        model = contacts
        fields = '__all__'

class why_go_Serializer(serializers.ModelSerializer):
    class Meta:
        model = why_go
        fields = '__all__'

class delivery_Serializer(serializers.ModelSerializer):
    class Meta:
        model = delivery
        fields = '__all__'


class why_pay_Serializer(serializers.ModelSerializer):
    class Meta:
        model = why_pay
        fields = '__all__'


class payment_method_block_Serializer(serializers.ModelSerializer):
    class Meta:
        model = payment_method_block
        fields = '__all__'


class payment_page_Serializer(serializers.ModelSerializer):
    class Meta:
        model = payment_page
        fields = '__all__'


class garantiya_Serializer(serializers.ModelSerializer):
    class Meta:
        model = garantiya
        fields = '__all__'


class wholesale_Serializer(serializers.ModelSerializer):
    class Meta:
        model = wholesale
        fields = '__all__'


class builders_Serializer(serializers.ModelSerializer):
    class Meta:
        model = builders
        fields = '__all__'


class partner_Serializer(serializers.ModelSerializer):
    class Meta:
        model = partner
        fields = '__all__'


class AchievementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Achievement
        fields = '__all__'
