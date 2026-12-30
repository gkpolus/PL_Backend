from rest_framework import serializers

from users.models import CustomUser
from users.serializers import CustomUserSerializer
from .models import Order, OrderItem, City, Payment
from products.models import Product
from products.serializers import ProductSerializer, ProductShortSerializer, ProductFiltersSerializer

class CitySerializer(serializers.ModelSerializer):
    class Meta:
        model = City
        fields = '__all__'


class OrderItemSerializer(serializers.ModelSerializer):
    order_product = ProductFiltersSerializer(source='product', required=False)
    class Meta:
        model = OrderItem
        fields = '__all__'  # Или укажите конкретные поля
class OrderSerializer(serializers.ModelSerializer):
    order_items = OrderItemSerializer(many=True, required=False)  # Вложенные сериализаторы
    user = CustomUserSerializer(read_only=True)
    delivery_city = serializers.CharField(source='delivery_city.name', read_only=True)

    order_date = serializers.DateTimeField(format='%Y-%m-%d %H:%M')
    delivery = serializers.SerializerMethodField()
    class Meta:
        model = Order
        fields = '__all__'  # Или укажите конкретные поля

    def get_delivery(self, obj):
        from crm.delivery import delivery_for, delivery_public_dict
        return delivery_public_dict(delivery_for('order', obj.id))

    # def to_representation(self, instance):
    #     representation = super().to_representation(instance)
    #     representation['order_date'] = instance.order_date.strftime('%d.%m.%Y %H:%M')  # Пример формата
    #     return representation

    def create(self, validated_data):
        order_items_data = validated_data.pop('order_items', [])
        order = Order.objects.create(**validated_data)
        for item_data in order_items_data:
            OrderItem.objects.create(order=order, **item_data)
        return order





class PaymentSerializer(serializers.ModelSerializer):
    user = CustomUserSerializer(read_only=True)
    created_at = serializers.DateTimeField(format='%Y-%m-%d %H:%M')
    updated_at = serializers.DateTimeField(format='%Y-%m-%d %H:%M')
    class Meta:
        model = Payment
        fields = '__all__'