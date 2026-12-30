from rest_framework import serializers

from carts.models import Cart, CartItem
from products.serializers import ProductSerializer
from users.serializers import CustomUserSerializer


class CartItemSerializer(serializers.ModelSerializer):
    info = ProductSerializer(read_only=True, source='product',)

    class Meta:
        model = CartItem
        fields = '__all__'

class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    user = CustomUserSerializer(read_only=True)
    class Meta:
        model = Cart
        fields = '__all__'