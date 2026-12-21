from django.contrib import admin

from orders.models import Order, City, Payment, OrderItem
from unfold.admin import ModelAdmin, TabularInline






class OrderItemInline(TabularInline):  # или admin.StackedInline для другого вида
    model = OrderItem
    extra = 0  # Не показывать дополнительные пустые формы
    # readonly_fields = ['product', 'quantity']  # Сделать поля только для чтения
    # can_delete = False  # Запретить удаление через админку



# Register your models here.
@admin.register(Order)
class AdminOrder(ModelAdmin):
    # pass
    list_display = ('user', 'order_date', 'status', 'pay_price', 'delivery_method', 'payment_method')
    list_editable = ('order_date', 'status', 'pay_price', 'delivery_method', 'payment_method')
    list_filter = ('user', 'order_date', 'status', 'pay_price', 'delivery_method', 'payment_method')
    search_fields = ('user', 'order_date', 'status', 'pay_price', 'delivery_method', 'payment_method')
    inlines = [OrderItemInline]  # Добавляем inline для товаров

    # Опционально: добавить метод для отображения товаров в списке заказов
    def order_products(self, obj):
        return ", ".join([item.product.name for item in obj.order_items.all()])

    order_products.short_description = 'Товары'


@admin.register(City)
class AdminCity(ModelAdmin):
    pass


@admin.register(Payment)
class AdminPayment(ModelAdmin):
    # pass
    list_display = ('id', 'user', 'amount', 'currency', 'status', 'created_at', 'updated_at') # 'order_id',
    list_editable = ('amount', 'currency', 'status') #'order_id',
    search_fields = ('id', 'user','amount', 'currency', 'status', 'created_at', 'updated_at') # 'order_id',
    list_filter = ('id', 'user', 'amount', 'currency', 'status', 'created_at', 'updated_at') #, 'order_id'