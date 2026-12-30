from django.db import models

# Create your models here.
from django.db import models
from users.models import CustomUser
from products.models import Product


class Cart(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, verbose_name = 'Пользователь')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Корзина пользователя {self.user.phone}"

    class Meta:
        verbose_name = '1. Корзина пользователя'
        verbose_name_plural = '1. Корзины пользователей'


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, related_name='items', on_delete=models.CASCADE, verbose_name='Корзина')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name='Продукт', related_name='info')
    quantity = models.PositiveIntegerField(default=1, verbose_name='Количество')

    def __str__(self):
        return f"{self.quantity}"

    class Meta:
        verbose_name = '2. Товар в корзине'
        verbose_name_plural = '2. Товары в корзинах'