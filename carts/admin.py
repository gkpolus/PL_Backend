from django.contrib import admin

# Register your models here.
from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from .models import Cart, CartItem


class CartItemInline(TabularInline):
    model = CartItem
    extra = 2


class CartAdmin(ModelAdmin):
    inlines = [CartItemInline]


admin.site.register(Cart, CartAdmin)