from django.db import models

from users.models import CustomUser

from django.utils import timezone



from products.models import Product


# Create your models here.




class City(models.Model):
    name = models.CharField(max_length=255)

    def __str__(self):
        return self.name
    
    class Meta:
        verbose_name = 'Город'
        verbose_name_plural = 'Города'

class Order(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)


    STATUS_CHOICES = [
        ('не оплачен', 'Не оплачен'),
        (' оформлен', 'Оформлен'),
        (' отменен', 'Отменен'),
        ('оплачен', 'Оплачен'),
        ('в обработке', 'В обработке'),
        ('доставка', 'Доставка'),
        ('доставлен', 'Доставлен'),
        ('выкуплен', 'Выкуплен'),
    ]

    DELIVERY_CHOICES = [
        ('доставка', 'Доставка'),
        ('самовызов', 'Самовызов'),
    ]

    order_date = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=50, choices=STATUS_CHOICES,
    default='оформлен', blank=True, null=True)

    PAYMENT_CHOICES = [
        ('онлайн', 'Онлайн'),
        ('рассрочка', 'Рассрочка'),
        ('при получении', 'При получении'),
    ]

    pay_price = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)

    order_comment = models.TextField(blank=True, null=True)

    delivery_city = models.ForeignKey(City, on_delete=models.CASCADE, blank=True, null=True)

    delivery_address = models.CharField(max_length=255, verbose_name='Адрес доставки', default='', blank=True, null=True)

    delivery_method = models.CharField(max_length=20, choices=DELIVERY_CHOICES, default='доставка', blank=True, null=True)

    payment_method = models.CharField(max_length=20, choices=PAYMENT_CHOICES, default='онлайн', blank=True, null=True)

    payment_method_text = models.CharField(max_length=255, default='', blank=True, null=True)
    user_name = models.CharField(max_length=255, default='', blank=True, null=True)

    def __str__(self):
        return self.user.phone

    class Meta:
        verbose_name = 'Заказ'
        verbose_name_plural = 'Заказы'




class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='order_items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="order_product")
    quantity = models.PositiveIntegerField(default=1)






class Payment(models.Model):
    STATUS_CHOICES = [
        ('pending', 'В ожидании'),
        ('succeeded', 'Успешно'),
        ('canceled', 'Отменен'),
    ]
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='payments')  # Связь с пользователем
    # order_id = models.CharField(max_length=255)  # Идентификатор заказа
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='payments', blank=True, null=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)  # Сумма платежа
    currency = models.CharField(max_length=3, default='RUB')  # Валюта платежа
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')  # Статус платежа
    created_at = models.DateTimeField(auto_now_add=True)  # Дата и время создания
    updated_at = models.DateTimeField(auto_now=True)  # Дата и время последнего обновления
    yookassa_id = models.CharField(max_length=64, blank=True, null=True)
    def __str__(self):
        # return f"Платеж {self.id} для заказа {self.order_id} пользователя"
        return f"Платеж {self.id} для заказа {self.order.id} пользователя"

    class Meta:
        verbose_name = 'Платеж'
        verbose_name_plural = 'Платежи'