# import django_filters
# from django.db.models import Q
# import json
# from django_filters import rest_framework as filters
#
# from products.models import Product
#

# class ProductFilter(django_filters.FilterSet):
#     price_min = django_filters.NumberFilter(field_name="price", lookup_expr="gte")
#     price_max = django_filters.NumberFilter(field_name="price", lookup_expr="lte")
#
#     order = django_filters.OrderingFilter(
#         fields=(("price", "price"),),
#         field_labels={"price": "Цена"},
#         label="Сортировка",
#     )
#
#     manufacturers = CharFilterInFilter(field_name="manufacturer__name", lookup_expr="in")
#     brands = CharFilterInFilter(field_name="brand__name", lookup_expr="in")
#     category = django_filters.CharFilter(field_name="category__slug", lookup_expr="exact")
#     subcategories = CharFilterInFilter(method="filter_subcategories")
#     parameters = django_filters.CharFilter(method="filter_dynamic_parameters")
#
#     class Meta:
#         model = Product
#         fields = [
#             "price_min",
#             "price_max",
#             "manufacturers",
#             "brands",
#             "category",
#             "subcategories",
#         ]
#
#     def __init__(self, data=None, queryset=None, *args, **kwargs):
#         if data:
#             data = data.copy()
#
#             # Исправляем order
#             order = data.get("order")
#             if order in ["prices__price", "-prices__price"]:
#                 data["order"] = order.replace("prices__price", "price")
#
#             # Преобразуем строки в списки
#             for key in ["brands", "manufacturers", "subcategories"]:
#                 val = data.get(key)
#                 if val and isinstance(val, str) and not val.startswith("["):
#                     data.setlist(key, [val])
#
#         super().__init__(data, queryset, *args, **kwargs)
#
#     def filter_subcategories(self, queryset, name, value):
#         return queryset.filter(
#             Q(subcategory__slug__in=value) |
#             Q(sub_subcategory__slug__in=value)
#         )
#
#     def filter_dynamic_parameters(self, queryset, name, value):
#         """
#         Фильтруем товары по динамическим параметрам.
#         value: JSON строка вида {"ширина": ["234"], "вес": ["546"]}
#         """
#         if not value:
#             return queryset
#
#         try:
#             params = json.loads(value)
#         except (TypeError, ValueError):
#             return queryset
#
#         if not params:
#             return queryset
#
#         # AND-фильтрация по каждому параметру
#         for pname, vals in params.items():
#             if not vals:
#                 continue
#             # OR между значениями одного параметра
#             q = Q()
#             for val in vals:
#                 q |= Q(
#                     dynamic_parameter_values__dynamic_parameter__name=pname,
#                     dynamic_parameter_values__value__icontains=str(val).strip()
#                 )
#             queryset = queryset.filter(q)
#
#         # DISTINCT, чтобы не дублировать товары
#         return queryset.distinct()
import django_filters
from django.db.models import Q
import json

from products.models import Product, Booth


class CharFilterInFilter(django_filters.BaseInFilter, django_filters.CharFilter):
    pass

class ProductFilter(django_filters.FilterSet):
    price_min = django_filters.NumberFilter(method="filter_price_min")
    price_max = django_filters.NumberFilter(method="filter_price_max")

    order = django_filters.OrderingFilter(
        fields=(("price", "price"),),
        field_labels={"price": "Цена"},
        label="Сортировка",
    )

    manufacturers = CharFilterInFilter(field_name="manufacturer__name", lookup_expr="in")
    brands = CharFilterInFilter(field_name="brand__name", lookup_expr="in")

    # Удаляем старое поле subcategories и category
    # Добавляем три отдельных поля
    category = django_filters.CharFilter(method="filter_by_category_hierarchy")
    subcategory = django_filters.CharFilter(method="filter_by_category_hierarchy")
    sub_subcategory = django_filters.CharFilter(method="filter_by_category_hierarchy")

    parameters = django_filters.CharFilter(method="filter_dynamic_parameters")
    on_sale = django_filters.BooleanFilter(method="filter_on_sale")

    class Meta:
        model = Product
        fields = [
            "price_min",
            "price_max",
            "manufacturers",
            "brands",
            "category",
            "subcategory",
            "sub_subcategory",
            "on_sale",
        ]

    def __init__(self, data=None, queryset=None, *args, **kwargs):
        if data:
            data = data.copy()

            order = data.get("order")
            if order in ["prices__price", "-prices__price"]:
                data["order"] = order.replace("prices__price", "price")

            for key in ["brands", "manufacturers"]:
                val = data.get(key)
                if val and isinstance(val, str) and not val.startswith("["):
                    data.setlist(key, [val])

        super().__init__(data, queryset, *args, **kwargs)

    def filter_price_min(self, queryset, name, value):
        if value is None:
            return queryset
        return queryset.filter(Q(price_on_request=True) | Q(price__gte=value))

    def filter_price_max(self, queryset, name, value):
        if value is None:
            return queryset
        return queryset.filter(Q(price_on_request=True) | Q(price__lte=value))

    def filter_by_category_hierarchy(self, queryset, name, value):
        """
        Фильтрация только по одному уровню:
        - Если есть sub_subcategory → по нему
        - Иначе если есть subcategory → по нему
        - Иначе если есть category → по нему
        """
        data = self.data

        # Самый глубокий уровень — sub_subcategory
        sub_sub = data.get("sub_subcategory")
        if sub_sub:
            return queryset.filter(sub_subcategory__slug=sub_sub)

        # Затем подкатегория
        sub = data.get("subcategory")
        if sub:
            return queryset.filter(subcategory__slug=sub)

        # Затем категория
        cat = data.get("category")
        if cat:
            return queryset.filter(category__slug=cat)

        return queryset

    def filter_on_sale(self, queryset, name, value):
        """Товары со скидкой (discount > 0) или с флагом sale."""
        if not value:
            return queryset
        return queryset.filter(Q(discount__gt=0) | Q(sale=True))

    def filter_dynamic_parameters(self, queryset, name, value):
        if not value:
            return queryset

        try:
            params = json.loads(value)
        except (TypeError, ValueError):
            return queryset

        if not params:
            return queryset

        for pname, vals in params.items():
            if not vals:
                continue
            q = Q()
            for val in vals:
                q |= Q(
                    dynamic_parameter_values__dynamic_parameter__name=pname,
                    dynamic_parameter_values__value__icontains=str(val).strip()
                )
            queryset = queryset.filter(q)

        return queryset.distinct()



class BoothFilter(django_filters.FilterSet):
    price_min = django_filters.NumberFilter(field_name="price", lookup_expr="gte")
    price_max = django_filters.NumberFilter(field_name="price", lookup_expr="lte")

    order = django_filters.OrderingFilter(
        fields=(("price", "price"),),
        field_labels={"price": "Цена"},
        label="Сортировка",
    )

    # Удаляем старое поле subcategories и category
    # Добавляем три отдельных поля
    category = django_filters.CharFilter(method="filter_by_category_hierarchy")
    subcategory = django_filters.CharFilter(method="filter_by_category_hierarchy")
    sub_subcategory = django_filters.CharFilter(method="filter_by_category_hierarchy")

    parameters = django_filters.CharFilter(method="filter_dynamic_parameters")

    class Meta:
        model = Booth
        fields = [
            "price_min",
            "price_max",
            "category",
            "subcategory",
        ]

    def __init__(self, data=None, queryset=None, *args, **kwargs):
        if data:
            data = data.copy()

            order = data.get("order")
            if order in ["prices__price", "-prices__price"]:
                data["order"] = order.replace("prices__price", "price")

            for key in ["brands", "manufacturers"]:
                val = data.get(key)
                if val and isinstance(val, str) and not val.startswith("["):
                    data.setlist(key, [val])

        super().__init__(data, queryset, *args, **kwargs)

    def filter_by_category_hierarchy(self, queryset, name, value):
        """
        Фильтрация только по одному уровню:
        - Если есть sub_subcategory → по нему
        - Иначе если есть subcategory → по нему
        - Иначе если есть category → по нему
        """
        data = self.data

        # Самый глубокий уровень — sub_subcategory
        sub_sub = data.get("sub_subcategory")
        if sub_sub:
            return queryset.filter(sub_subcategory__slug=sub_sub)

        # Затем подкатегория
        sub = data.get("subcategory")
        if sub:
            return queryset.filter(subcategory__slug=sub)

        # Затем категория
        cat = data.get("category")
        if cat:
            return queryset.filter(category__slug=cat)

        return queryset

    def filter_dynamic_parameters(self, queryset, name, value):
        if not value:
            return queryset

        try:
            params = json.loads(value)
        except (TypeError, ValueError):
            return queryset

        if not params:
            return queryset

        for pname, vals in params.items():
            if not vals:
                continue
            q = Q()
            for val in vals:
                q |= Q(
                    dynamic_parameter_values__dynamic_parameter__name=pname,
                    dynamic_parameter_values__value__icontains=str(val).strip()
                )
            queryset = queryset.filter(q)

        return queryset.distinct()