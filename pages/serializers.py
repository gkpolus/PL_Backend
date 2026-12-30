from rest_framework import serializers

from pages.home_slides import MAX_IMAGE_BYTES, clean_buttons
from pages.models import (
    index_seo, contacts, why_go, delivery, why_pay, payment_method_block,
    payment_page, garantiya, wholesale, builders, partner, Achievement, HomeSlide,
    SiteScript,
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


class HomeSlideSerializer(serializers.ModelSerializer):
    class Meta:
        model = HomeSlide
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']

    def validate_buttons(self, value):
        try:
            return clean_buttons(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))

    def validate_image(self, value):
        if value and value.size > MAX_IMAGE_BYTES:
            raise serializers.ValidationError('Картинка больше 10 МБ')
        return value


class SiteScriptPublicSerializer(serializers.ModelSerializer):
    class Meta:
        model = SiteScript
        fields = ['id', 'title', 'code', 'placement', 'sort_order']


class SiteScriptAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = SiteScript
        fields = [
            'id', 'title', 'code', 'placement', 'is_enabled', 'sort_order',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']

    def validate_title(self, value):
        title = (value or '').strip()
        if not title:
            raise serializers.ValidationError('Укажите название скрипта')
        return title

    def validate_code(self, value):
        code = (value or '').strip()
        if not code:
            raise serializers.ValidationError('Вставьте код скрипта')
        return code
