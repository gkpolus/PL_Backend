from django.shortcuts import render, get_object_or_404

# Create your views here.

from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView

from carts.models import Cart
from users.models import CustomUser
from .models import Product, Order, OrderItem, Payment as PaymentModel, City
from .serializers import OrderSerializer, OrderItemSerializer, CitySerializer, PaymentSerializer
from products.serializers import ProductSerializer
from rest_framework.permissions import AllowAny
class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer

class OrderViewSet(viewsets.ModelViewSet):
    queryset = Order.objects.all()
    serializer_class = OrderSerializer

    permission_classes = [AllowAny]
    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            self.perform_destroy(instance)
            return Response(status=status.HTTP_204_NO_CONTENT)

        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['POST'])
    def bulk_create(self, request):
        serializer = self.get_serializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)

    @action(detail=True, methods=['GET', 'PUT'])
    def detail_edit(self, request, pk=None):
        order = self.get_object()

        if request.method == 'GET':
            serializer = self.get_serializer(order)
            return Response(serializer.data)

        elif request.method == 'PUT':
            serializer = self.get_serializer(order, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)


    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])

        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Проверяем, что все ID существуют
            existing_count = self.queryset.filter(id__in=ids).count()
            if existing_count != len(ids):
                return Response(
                    {'detail': 'Некоторые объекты не найдены'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Массовое удаление
            deleted_count, _ = self.queryset.filter(id__in=ids).delete()

            return Response(
                {'detail': f'Успешно удалено {deleted_count} объектов'},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class OrderItemViewSet(viewsets.ModelViewSet):
    queryset = OrderItem.objects.all()
    serializer_class = OrderItemSerializer

class CityViewSet(viewsets.ModelViewSet):
    queryset = City.objects.all()
    serializer_class = CitySerializer
    permission_classes = [AllowAny]
    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        """
        Массовое удаление городов
        """
        ids = request.data.get('ids', [])
        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Оптимизированная проверка существования городов
            existing_ids = set(City.objects.filter(id__in=ids).values_list('id', flat=True))
            missing_ids = set(ids) - existing_ids

            if missing_ids:
                return Response(
                    {
                        'detail': 'Некоторые объекты не найдены',
                        'missing_ids': list(missing_ids)
                    },
                    status=status.HTTP_404_NOT_FOUND
                )

            deleted_count, _ = City.objects.filter(id__in=ids).delete()
            return Response(
                {
                    'detail': f'Успешно удалено {deleted_count} городов',
                    'deleted_ids': ids
                },
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class GetOrderViewSet(viewsets.ModelViewSet):
    serializer_class = OrderSerializer
    def get_queryset(self):
        # Фильтруем заказы по текущему пользователю
        return Order.objects.filter(user=self.request.user).order_by('-order_date')




from django.http import JsonResponse
from yookassa import Payment, Configuration

from settings.settings import YOOKASSA_SHOP_ID, YOOKASSA_SECRET_KEY
import uuid

Configuration.account_id = "1097575"
Configuration.secret_key = "test_6wKU5_HnglUH0OmKO1XCDFBVxQUjsbYt-4k6-DisTwU"


# def create_payment(request):
#     if request.method == 'POST':
#         summa = request.POST.get('summa')
#         user = request.user.email
#         idempotence_key = str(uuid.uuid4())
#         payment = Payment.create({
#                 "id": request.user.id,
#                 "status": "pending",
#                 "paid": False,
#                 "capture": True,
#                 "amount": {
#                 "value": 399.00,
#                 "currency": "RUB"
#                 },
#                 "payment_method_data": {
#                 "type": "bank_card"
#                 },
#                 "metadata": {
#                     "user_id": request.user.id
#                 },
#                 "confirmation": {
#                 "type": "redirect",
#                 "return_url": "https://kudaugodno.com"
#                 },
#                 "description": "Оформление подписки на сайте",
#                 "receipt": {
#                     "items": [
#                         {
#                             "description": "ВИП Подписка На Сайте",  # Название товара
#                             "quantity": 1.0,  # Количество
#                             "amount": {
#                                 "value": 399.00,  # Сумма товара
#                                 "currency": "RUB"
#                             },
#                             "vat_code": 1  # Код НДС (если требуется)
#                         }
#                     ],
#                     "email": request.user.email,
#                     "phone": request.user.phone,
#                 },
#                 "refundable": False,
#                 "test": True
#             }, idempotence_key)
#
#         # Перенаправляем пользователя на страницу YooKassa для ввода данных карты
#         return redirect(payment.confirmation.confirmation_url)
#     else:
#         return redirect('index')


from rest_framework.permissions import IsAuthenticated, AllowAny
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
import re
def format_phone_number(phone):
    # Удаляем все символы, кроме цифр
    digits = re.sub(r'\D', '', phone)
    return digits
from datetime import datetime
from .models import Payment as PaymentModel
import logging
import requests

logger = logging.getLogger(__name__)
BITRIX_WEBHOOK_BASE = "https://gk-polus.bitrix24.ru/rest/125/mccdfdj9p0rpsprq/"
BITRIX_LEAD_ADD_URL = BITRIX_WEBHOOK_BASE + "crm.lead.add.json"
BITRIX_CONTACT_LIST_URL = BITRIX_WEBHOOK_BASE + "crm.contact.list.json"
BITRIX_CONTACT_ADD_URL = BITRIX_WEBHOOK_BASE + "crm.contact.add.json"
BITRIX_LEAD_PRODUCTROWS_SET_URL = BITRIX_WEBHOOK_BASE + "crm.lead.productrows.set.json"

# ==== Bitrix24 lead integration START (helper) ====
def get_or_create_bitrix_contact(bitrix_name, bitrix_last_name, bitrix_second_name, user_email, phone_digits):
    """
    Находим или создаём контакт в Bitrix24 и возвращаем его ID.
    Если что-то пошло не так — возвращаем None и не мешаем созданию лида.
    """
    if not (phone_digits or user_email):
        return None

    try:
        # 1. Пытаемся найти контакт по телефону/email
        contact_filter = {}
        if phone_digits:
            contact_filter["PHONE"] = phone_digits
        if user_email:
            contact_filter["EMAIL"] = user_email

        list_payload = {
            "filter": contact_filter,
            "select": ["ID", "NAME", "LAST_NAME", "SECOND_NAME", "PHONE", "EMAIL"],
        }
        resp = requests.post(BITRIX_CONTACT_LIST_URL, json=list_payload, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        results = data.get("result") or []
        if results:
            contact_id = results[0].get("ID")
            return int(contact_id)

        # 2. Если не нашли — создаём новый контакт
        contact_fields = {
            "NAME": bitrix_name or "Покупатель сайта",
            "LAST_NAME": bitrix_last_name,
            "SECOND_NAME": bitrix_second_name,
        }
        if user_email:
            contact_fields["EMAIL"] = [{"VALUE": user_email, "VALUE_TYPE": "WORK"}]
        if phone_digits:
            contact_fields["PHONE"] = [{"VALUE": phone_digits, "VALUE_TYPE": "MOBILE"}]

        add_payload = {"fields": contact_fields}
        resp = requests.post(BITRIX_CONTACT_ADD_URL, json=add_payload, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        contact_id = data.get("result")
        return int(contact_id) if contact_id else None
    except Exception as exc:
        logger.error("Bitrix24 contact was not saved (%s)", type(exc).__name__)
        return None


def create_bitrix_lead(user_name, user_email, user_phone, summa, order_comment,
                       delivery_city, delivery_address, delivery_method, payment_method,
                       order, items, payment_method_text=""):
    order_id = getattr(order, "id", None)
    logger.info("Bitrix24 lead requested for order %s", order_id)

    fio_raw = (user_name or "").strip()
    fio_parts = [p for p in fio_raw.split(" ") if p]
    # Эвристика под типичное "Фамилия Имя Отчество"
    bitrix_last_name = fio_parts[0] if len(fio_parts) >= 2 else ""
    bitrix_name = fio_parts[1] if len(fio_parts) >= 2 else (fio_parts[0] if fio_parts else "")
    bitrix_second_name = " ".join(fio_parts[2:]) if len(fio_parts) >= 3 else ""

    phone_digits = format_phone_number(user_phone or "")

    try:
        summa_val = float(str(summa).replace(" ", "").replace(",", "."))
    except (TypeError, ValueError):
        summa_val = 0.0

    contact_id = get_or_create_bitrix_contact(
        bitrix_name=bitrix_name,
        bitrix_last_name=bitrix_last_name,
        bitrix_second_name=bitrix_second_name,
        user_email=user_email,
        phone_digits=phone_digits,
    )

    items_text_lines = []
    bitrix_product_rows = []
    for item in items:
        name = item.get("name", "")
        qty = item.get("quantity", 1)
        total = item.get("total", 0)
        price = item.get("price", 0)

        items_text_lines.append(f"{name} — {qty} шт. на {total} ₽")

        # Строка товара для раздела "Товары" лида
        try:
            qty_val = float(qty) or 1.0
        except (TypeError, ValueError):
            qty_val = 1.0
        try:
            price_val = float(price) if price not in (None, "") else 0.0
        except (TypeError, ValueError):
            price_val = 0.0

        if name:
            bitrix_product_rows.append({
                "PRODUCT_NAME": name,
                "PRICE": price_val,
                "QUANTITY": qty_val,
            })

    items_text = "\n".join(items_text_lines)

    contact_block_lines = []
    if fio_raw:
        contact_block_lines.append(f"Клиент: {fio_raw}")
    if phone_digits:
        contact_block_lines.append(f"Телефон: {phone_digits}")
    if user_email:
        contact_block_lines.append(f"Email: {user_email}")
    contact_block = "\n".join(contact_block_lines)

    comments = f"""
Заказ №{order.id}
{contact_block}
Сумма: {summa} ₽
Город: {delivery_city}
Адрес: {delivery_address}
Способ доставки: {delivery_method}
Способ оплаты: {payment_method}

Комментарий клиента:
{order_comment}

Состав заказа:
{items_text}
""".strip()

    payload_fields = {
        "TITLE": f"Новый заказ №{order.id} на {summa} ₽",
        "NAME": bitrix_name or "Покупатель сайта",
        "LAST_NAME": bitrix_last_name,
        "SECOND_NAME": bitrix_second_name,
        "STATUS_ID": "NEW",
        "SOURCE_ID": "WEB",
        "OPPORTUNITY": summa_val,
        "CURRENCY_ID": "RUB",
        "ADDRESS": delivery_address or "",
        "ADDRESS_CITY": delivery_city or "",
        # Кастомные поля для логистики/финансов
        "UF_CRM_1751643335415": delivery_address or "",             # {UfCrm1751643335415} — адрес
        "UF_CRM_1751643318677": (payment_method_text or payment_method or ""),  # {UfCrm1751643318677} — способ оплаты
        "UF_CRM_1773224427171": delivery_method or "",              # {UfCrm1773224427171} — способ доставки
        "PHONE": [] if not phone_digits else [
            {"VALUE": phone_digits, "VALUE_TYPE": "MOBILE"}
        ],
        "EMAIL": [] if not user_email else [
            {"VALUE": user_email, "VALUE_TYPE": "WORK"}
        ],
        "COMMENTS": comments,
    }
    if bitrix_product_rows:
        payload_fields["PRODUCT_ROWS"] = bitrix_product_rows
    if contact_id:
        payload_fields["CONTACT_ID"] = contact_id

    payload = {
        "fields": payload_fields,
        "params": {
            "REGISTER_SONET_EVENT": "Y"
        }
    }

    try:
        resp = requests.post(BITRIX_LEAD_ADD_URL, json=payload, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        # Если лид успешно создан и есть товары — устанавливаем продуктовые строки отдельно
        lead_id = data.get("result")
        if lead_id and bitrix_product_rows:
            productrows_payload = {
                "id": lead_id,
                "rows": bitrix_product_rows,
            }
            pr_resp = requests.post(
                BITRIX_LEAD_PRODUCTROWS_SET_URL,
                json=productrows_payload,
                timeout=10,
            )
            pr_resp.raise_for_status()
        logger.info("Bitrix24 lead saved for order %s", order_id)
    except Exception as exc:
        logger.error(
            "Bitrix24 lead was not created for order %s (%s)",
            order_id,
            type(exc).__name__,
        )

# ==== Bitrix24 lead integration END (helper) ====

from collections import defaultdict
class PaymentViewSet(viewsets.ModelViewSet):
    queryset = PaymentModel.objects.all()
    serializer_class = PaymentSerializer

    permission_classes = [AllowAny]
    def create(self, request):
        # Получаем текущее локальное время
        current_time = datetime.now()
        # Получаем данные из запроса
        user_email = request.data.get('user_email', '')
        user_name = request.data.get('user_name', '')
        user_phone = request.data.get('user_phone', '')
        summa = request.data.get('summa', '500.00')
        order_comment = request.data.get('order_comment', '')
        delivery_city = request.data.get('delivery_city', '')
        delivery_address = request.data.get('delivery_address', '')
        delivery_method = request.data.get('delivery_method', 'самовывоз')
        payment_method = request.data.get('payment_method', 'онлайн')
        payment_method_text = request.data.get('payment_method_text', '')
        isAuthenticated = request.data.get('isAuthenticated', False)
        items = request.data.get('items', [])
        idempotence_key = str(uuid.uuid4())
        print(f"Сгенерированный idempotence_key: {idempotence_key}")
        formatted_phone = format_phone_number(user_phone)
        print(delivery_city)
        city, created = City.objects.get_or_create(name=delivery_city)
        print(f"город {city}")
        print(f"formatted_phone {formatted_phone}")
        print(f"isAuthenticated {isAuthenticated}")


        # Создаем заказ
        # if request.user.is_authenticated:
        #     user = request.user
        # else:
        #     # Проверяем, существует ли пользователь с таким номером телефона
        #     try:
        #         user = CustomUser.objects.get(phone=formatted_phone)
        #         if user.email != user_email:
        #             return Response(
        #                 {"error": "Пользователь с таким номером телефона уже зарегистрирован с другим адресом электронной почты."},
        #                 status=status.HTTP_400_BAD_REQUEST
        #             )
        #     except CustomUser.DoesNotExist:
        #         # Если пользователя нет, создаем нового
        #         user = CustomUser.objects.create(
        #             phone=formatted_phone,
        #             email=user_email,
        #             is_active=False,
        #             type='FL'
        #         )
        if request.user.is_authenticated:
            user = request.user
        else:
            try:
                user = CustomUser.objects.get(phone=formatted_phone)

                if user_email:
                    # Если email уже занят другим пользователем — не пытаемся привязать и не падаем в UniqueViolation
                    if CustomUser.objects.filter(email__iexact=user_email).exclude(pk=user.pk).exists():
                        return Response(
                            {"error": "Пользователь с таким email уже существует. Чтобы сделать заказ, авторизируйтесь на сайте или введите другие данные."},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                    if user.email and user.email != user_email:
                        return Response(
                            {"error": "Пользователь с таким номером телефона уже зарегистрирован с другим email. Чтобы сделать заказ, авторизируйтесь на сайте или введите другие данные."},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                    if not user.email:
                        user.email = user_email
                        user.save(update_fields=["email"])
                else:
                    user_email = user.email or None

            except CustomUser.DoesNotExist:
                # ⚠️ Проверяем, нет ли пользователя с таким email
                if user_email and CustomUser.objects.filter(email=user_email).exists():
                    user = CustomUser.objects.get(email=user_email)
                    # Если у найденного пользователя нет телефона — привязываем
                    if not user.phone:
                        user.phone = formatted_phone
                        user.save(update_fields=["phone"])
                    else:
                        return Response(
                            {"error": "Пользователь с таким email уже существует. Чтобы сделать заказ, авторизируйтесь на сайте или введите другие данные."},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                else:
                    user = CustomUser.objects.create(
                        phone=formatted_phone,
                        email=user_email,
                        is_active=False,
                        type='FL'
                    )

            # user, created = CustomUser.objects.get_or_create(
            #     phone=formatted_phone,
            #     email=user_email
            # )
            # if created:
            #     user.is_active = False
            #     user.type = 'FL'
            #     user.save()
        order = Order.objects.create(
            user=user,
            user_name=user_name,
            status='не оплачен',
            order_comment=order_comment,
            delivery_city=city,
            delivery_address=delivery_address,
            delivery_method=delivery_method,
            payment_method=payment_method,
            payment_method_text=payment_method_text,
            pay_price=summa
        )
        # 💥 Очистка корзины СРАЗУ после создания заказа
        if request.user.is_authenticated:
            print("Очищаем корзину сразу после создания заказа")
            Cart.objects.filter(user=user).delete()
            print("Корзина пользователя очищена")


        grouped_items = defaultdict(lambda: {"quantity": 0, "total": 0.0, "name": ""})

        for item in items:
            product_id = item.get("product_id")
            if not product_id:
                continue
            quantity = int(item.get("quantity", 1))
            item_total = float(item.get("total", 0))
            name = item.get("name", "")
            grouped_items[product_id]["quantity"] += quantity
            grouped_items[product_id]["total"] += item_total
            grouped_items[product_id]["name"] = name

        total_sum = 0
        receipt_items = []

        for product_id, data in grouped_items.items():
            quantity = data["quantity"]
            item_total = data["total"]
            name = data["name"]

            OrderItem.objects.create(order=order, product_id=product_id, quantity=quantity)

            total_sum += item_total

            receipt_items.append({
                "description": f"{name}, {quantity} шт.",
                "quantity": quantity,
                "amount": {
                    "value": f"{item_total:.2f}",
                    "currency": "RUB"
                },
                "vat_code": 1,
                "payment_subject": "commodity",
                "payment_mode": "full_payment"
            })

        # ==== Bitrix24 lead integration START (call) ====
        create_bitrix_lead(
            user_name=user_name,
            user_email=user_email,
            user_phone=user_phone,
            summa=summa,
            order_comment=order_comment,
            delivery_city=delivery_city,
            delivery_address=delivery_address,
            delivery_method=delivery_method,
            payment_method=payment_method,
            order=order,
            items=items,
            payment_method_text=payment_method_text,
        )
        # ==== Bitrix24 lead integration END (call) ====

        # # Инициализация переменной для общей суммы
        # total_sum = 0
        # receipt_items = []  # Список для чека
        #
        # for product_id, data in grouped_items.items():
        #     quantity = data["quantity"]
        #     item_total = data["total"]
        #     name = data["name"]
        #
        #     # создаём единственную запись для каждого продукта
        #     OrderItem.objects.create(order=order, product_id=product_id, quantity=quantity)
        #     total_sum += item_total
        #
        #     # добавляем в чек
        #     receipt_items.append({
        #         "description": f"Товар {product_id}, {name}, {quantity} шт.",
        #         "quantity": 1.0,
        #         "amount": {
        #             "value": f"{item_total:.2f}",
        #             "currency": "RUB"
        #         },
        #         "vat_code": 1,
        #         "payment_subject": "commodity",
        #         "payment_mode": "full_payment"
        #     })

        # Добавляем предметы в заказ
        # for item in items:
        #     name = item.get('name')
        #     product_id = item.get('product_id')  # ID продукта
        #     quantity = int(item.get('quantity', 1))  # Количество
        #     item_total = float(item.get('total', 0))  # Итоговая сумма товара с учетом скидки
        #     if product_id:
        #         # Сохраняем элемент заказа
        #         order_item = OrderItem.objects.create(order=order, product_id=product_id, quantity=quantity)
        #         total_sum += item_total  # Добавляем к общей сумме
        #         # Добавляем товар в receipt.items
        #         receipt_items.append({
        #             "description": f"Товар {product_id}, {name}, {quantity} шт.",  # Название товара
        #             "quantity": 1.0,  # Количество
        #             "amount": {
        #                 "value": f"{item_total:.2f}",  # Сумма товара с учетом скидки
        #                 "currency": "RUB"  # Валюта товара
        #             },
        #             "vat_code": 1,  # Код НДС (если требуется)
        #             "payment_subject": "commodity",  # Тип товара
        #             "payment_mode": "full_payment"  # Режим оплаты
        #         })



        
        # Если способ оплаты "при получении" — не создаём платёж, а сразу возвращаем финиш
        if payment_method == 'при получении':
            print(f'Выбран метод: {payment_method}')
            # Можно сохранить заказ с нужным статусом
            order.status = 'не оплачен'
            print(f'order-status: {order.status}')
            order.save(update_fields=['status'])
            print(f'заказ сохранён: {order.id}')
            # 💥 Проверяем и логируем корзину пользователя
            if request.user.is_authenticated:
                user_cart = Cart.objects.filter(user=user)
                if user_cart.exists():
                    print(f"✅ Найдена корзина пользователя {user.phone}:")
                    for item in user_cart:
                        print(f"  • Товар ID={item.product.id}, количество={item.quantity}")
                    # Удаляем корзину
                    user_cart.delete()
                    print("🗑 Корзина успешно удалена.")
                else:
                    print(f"⚠ Корзина пользователя {user.phone} пуста или отсутствует.")
            # Возвращаем URL страницы завершения заказа
            # return Response({"confirmation_url": "https://gk-polus.ru/pay-finish"}, status=status.HTTP_201_CREATED)
            return Response({"confirmation_url": "https://gk-polus.ru/pay-succefull", "order_id": order.id}, status=status.HTTP_201_CREATED)


        try:
            receipt_data = {
                "items": receipt_items,
                "phone": formatted_phone,  # телефон обязателен, но если пустой — не передавать
            }
            # Создаем платеж через API
            payment_api_response = Payment.create({
                "amount": {
                    "value": f"{summa}",  # Сумма платежа с учетом скидок
                    "currency": "RUB"  # Валюта
                },
                "confirmation": {
                    "type": "redirect",
                    # "return_url": "https://gk-polus.ru/pay-finish"  # URL для перенаправления
                    "return_url": "https://gk-polus.ru/pay-succefull"  # URL для перенаправления
                },
                "capture": True,  # Захват платежа
                "metadata": {
                    "order_id": order.id,
                    "user_id": request.user.id,  # Дополнительные данные, если нужны
                    "email": user_email  or "",  # Email пользователя
                    "phone": formatted_phone,  # Телефон пользователя
                },
                "description": f"Заказ №{order.id}",
                "receipt": receipt_data,
                "refundable": False,  # Возможность возврата
                "test": True  # Режим тестирования
            }, idempotence_key)
            # Сохраняем платеж в базе данных
            payment_record = PaymentModel.objects.create(
                user=user,
                # order_id=order.id,
                order=order,
                amount=total_sum,
                currency='RUB',
                status='pending',  # Начальный статус
                created_at=current_time,  # Дата создания платежа из ответа API
                updated_at=current_time,  # Дата обновления платежа из ответа API
                yookassa_id=payment_api_response.id
            )
            print(f"Платеж успешно создан: {payment_api_response}")
            # Очистка корзины после успешной оплаты

        except Exception as e:
            print(f"Ошибка при создании платежа: {e}")
            return Response({"error": "Ошибка при создании платежа"}, status=status.HTTP_400_BAD_REQUEST)
        # Возвращаем URL для перенаправления
        confirmation_url = payment_api_response.confirmation.confirmation_url
        print(f"URL для перенаправления: {confirmation_url}")
        return Response({"confirmation_url": confirmation_url, "order_id": order.id}, status=status.HTTP_201_CREATED)
    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            self.perform_destroy(instance)
            return Response(status=status.HTTP_204_NO_CONTENT)

        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['POST'])
    def bulk_create(self, request):
        serializer = self.get_serializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)

    @action(detail=True, methods=['GET', 'PUT'])
    def detail_edit(self, request, pk=None):
        payment = self.get_object()

        if request.method == 'GET':
            serializer = self.get_serializer(payment)
            return Response(serializer.data)

        elif request.method == 'PUT':
            serializer = self.get_serializer(payment, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)


    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])

        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Проверяем, что все ID существуют
            existing_count = self.queryset.filter(id__in=ids).count()
            if existing_count != len(ids):
                return Response(
                    {'detail': 'Некоторые объекты не найдены'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Массовое удаление
            deleted_count, _ = self.queryset.filter(id__in=ids).delete()

            return Response(
                {'detail': f'Успешно удалено {deleted_count} объектов'},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
from .models import Payment as PaymentModel
from django.utils import timezone
@api_view(['GET'])
@permission_classes([AllowAny])
def payment_status(request, order_id):
    try:
        payment = PaymentModel.objects.filter(order__id=order_id).latest('created_at')
        return Response({'status': payment.status})
    except PaymentModel.DoesNotExist:
        return Response({'status': 'not_found'}, status=404)

@api_view(['GET'])
@permission_classes([AllowAny])
def order_status(request, order_id):
    try:
        order = Order.objects.get(id=order_id)
        return Response({
            'status': order.status,
            'payment_method': order.payment_method
        })
    except Order.DoesNotExist:
        return Response({'status': 'not_found'}, status=404)
from django.views import View


from django.http import JsonResponse

import json

from rest_framework import status


from django.utils import timezone
class PaymentWebhookView(APIView):
    permission_classes = [AllowAny]  # Даем доступ всем пользователям
    def post(self, request):
        try:
            body = json.loads(request.body)
        except json.JSONDecodeError:
            return Response({'error': 'Некорректные данные'}, status=400)
        event_type = body.get('event')
        payment_data = body.get('object', {})
        if event_type and payment_data:
            payment_id = payment_data.get('id')
            price = payment_data.get('amount') or {}
            order_id = payment_data.get('metadata', {}).get('order_id')
            logger.info("Payment webhook %s for order %s", event_type, order_id)
            # Повтор уведомления об оплате меняет статус того же заказа и не создаёт лид.
            if event_type == "payment.succeeded":
                order = get_object_or_404(Order, id=order_id)
                order.status = 'оплачен'
                order.pay_price = price.get('value')
                order.save()
                payment = get_object_or_404(PaymentModel, order_id=order_id)
                try:
                    payment.status = 'succeeded'
                    payment.updated_at = timezone.now()
                    payment.save()
                except Exception as exc:
                    logger.error(
                        "Payment status was not saved for order %s (%s)",
                        order_id,
                        type(exc).__name__,
                    )
                return Response({'status': 'success'}, status=200)
            elif event_type == "payment.canceled":
                order = get_object_or_404(Order, id=order_id)
                order.status = 'оформлен'
                order.save()
                payment = get_object_or_404(PaymentModel, yookassa_id=payment_id)
                payment.status = 'canceled'
                payment.updated_at = timezone.now()
                payment.save()
                return Response({'status': 'success'}, status=200)
        return Response({'error': 'Некорректные данные'}, status=400)

# class CreateOrderFromExistingViewSet(viewsets.ViewSet):
#     permission_classes = [AllowAny]
#     def create(self, request):
#         # Получаем order_id из тела запроса
#         order_id = request.data.get('order_id')
#         if not order_id:
#             return Response({"error": "order_id не предоставлен."}, status=status.HTTP_400_BAD_REQUEST)
#         # Получаем текущее время
#         current_time = datetime.now()
#         # Получаем существующий заказ
#         try:
#             existing_order = Order.objects.get(id=order_id)
#         except Order.DoesNotExist:
#             return Response({"error": "Заказ не найден."}, status=status.HTTP_404_NOT_FOUND)
#         # Проверяем статус заказа
#         if existing_order.status == 'не оплачен':
#             # Если заказ не оплачен, просто используем данные из существующего заказа для создания платежа
#             user = existing_order.user
#             order_comment = existing_order.order_comment
#             delivery_city = existing_order.delivery_city
#             delivery_address = existing_order.delivery_address
#             delivery_method = existing_order.delivery_method
#             payment_method = existing_order.payment_method
#             payment_method_text = existing_order.payment_method_text
#             # Используем данные пользователя из существующего заказа
#             user_email = user.email
#             user_phone = user.phone
#             # Инициализация переменной для общей суммы
#             total_sum = 0
#             receipt_items = []  # Список для чека
#             # Копируем товары из существующего заказа
#             for item in existing_order.order_items.all():
#                 item_total = item.product.price * item.quantity * (1 - item.product.discount / 100)  # Итоговая сумма товара с учетом скидки
#                 total_sum += item_total  # Добавляем к общей сумме
#                 # Добавляем товар в receipt.items
#                 receipt_items.append({
#                     "description": f"Товар {item.product.id}, {item.product.name}, {item.quantity} шт.",
#                     "quantity": item.quantity,
#                     "amount": {
#                         "value": f"{item_total:.2f}",
#                         "currency": "RUB"
#                     },
#                     "vat_code": 1,
#                     "payment_subject": "commodity",
#                     "payment_mode": "full_payment"
#                 })
#             # Создаем платеж через API
#             idempotence_key = str(uuid.uuid4())
#             try:
#                 payment_api_response = Payment.create({
#                     "amount": {
#                         "value": f"{total_sum:.2f}",
#                         "currency": "RUB"
#                     },
#                     "confirmation": {
#                         "type": "redirect",
#                         # "return_url": "https://gk-polus.ru/pay-finish"
#                         "return_url": "https://gk-polus.ru/pay-succefull"
#                     },
#                     "capture": True,
#                     "metadata": {
#                         "order_id": existing_order.id,
#                         "user_id": user.id,
#                         "email": user_email,
#                         "phone": user_phone,
#                     },
#                     "description": f"Заказ №{existing_order.id}",
#                     "receipt": {
#                         "items": receipt_items,
#                         "email": user_email,
#                         "phone": user_phone,
#                     },
#                     "refundable": False,
#                     "test": True
#                 }, idempotence_key)
#                 # Сохраняем платеж в базе данных
#                 payment_record = PaymentModel.objects.create(
#                     user=user,
#                     # order_id=existing_order.id,
#                     order=existing_order,
#                     amount=total_sum,
#                     currency='RUB',
#                     status='pending',
#                     created_at=current_time,
#                     updated_at=current_time
#                 )
#                 # Возвращаем URL для перенаправления
#                 confirmation_url = payment_api_response.confirmation.confirmation_url
#                 return Response({"confirmation_url": confirmation_url}, status=status.HTTP_201_CREATED)
#             except Exception as e:
#                 return Response({"error": "Ошибка при создании платежа", "order_id": existing_order.id}, status=status.HTTP_400_BAD_REQUEST)
#         else:
#             # Если статус заказа другой, создаем новый заказ на основе существующего
#             user = existing_order.user
#             new_order = Order.objects.create(
#                 user=user,
#                 status='не оплачен',
#                 order_comment=existing_order.order_comment,
#                 delivery_city=existing_order.delivery_city,
#                 delivery_address=existing_order.delivery_address,
#                 delivery_method=existing_order.delivery_method,
#                 payment_method=existing_order.payment_method,
#                 payment_method_text=existing_order.payment_method_text,
#             )
#             # Инициализация переменной для общей суммы
#             total_sum = 0
#             receipt_items = []  # Список для чека
#             # Копируем товары из существующего заказа
#             for item in existing_order.order_items.all():
#                 order_item = OrderItem.objects.create(order=new_order, product=item.product, quantity=item.quantity)
#                 item_total = item.product.price * item.quantity * (1 - item.product.discount / 100)  # Итоговая сумма товара с учетом скидки
#                 total_sum += item_total  # Добавляем к общей сумме
#                 # Добавляем товар в receipt.items
#                 receipt_items.append({
#                     "description": f"Товар {item.product.id}, {item.product.name}, {item.quantity} шт.",
#                     "quantity": item.quantity,
#                     "amount": {
#                         "value": f"{item_total:.2f}",
#                         "currency": "RUB"
#                     },
#                     "vat_code": 1,
#                     "payment_subject": "commodity",
#                     "payment_mode": "full_payment"
#                 })
#             # Создаем платеж через API
#             idempotence_key = str(uuid.uuid4())
#             try:
#                 payment_api_response = Payment.create({
#                     "amount": {
#                         "value": f"{total_sum:.2f}",
#                         "currency": "RUB"
#                     },
#                     "confirmation": {
#                         "type": "redirect",
#                         # "return_url": "https://gk-polus.ru/pay-finish"
#                         "return_url": "https://gk-polus.ru/pay-succefull"
#                     },
#                     "capture": True,
#                     "metadata": {
#                         "order_id": new_order.id,
#                         "user_id": user.id,
#                     },
#                     "description": f"Заказ №{new_order.id}",
#                     "receipt": {
#                         "items": receipt_items,
#                         "email": user.email,
#                         "phone": user.phone,
#                     },
#                     "refundable": False,
#                     "test": True
#                 }, idempotence_key)
#                 # Сохраняем платеж в базе данных
#                 payment_record = PaymentModel.objects.create(
#                     user=user,
#                     # order_id=new_order.id,
#                     order=new_order,
#                     amount=total_sum,
#                     currency='RUB',
#                     status='pending',
#                     created_at=current_time,
#                     updated_at=current_time,
#                     yookassa_id=payment_api_response.id
#                 )
#                 # Возвращаем URL для перенаправления
#                 confirmation_url = payment_api_response.confirmation.confirmation_url
#                 return Response({"confirmation_url": confirmation_url, 'order_id': new_order.id}, status=status.HTTP_201_CREATED)
#             except Exception as e:
#                 return Response({"error": "Ошибка при создании платежа"}, status=status.HTTP_400_BAD_REQUEST)
#




class CreateOrderFromExistingViewSet(viewsets.ViewSet):
    permission_classes = [AllowAny]

    def create_payment(self, order, user, user_email, user_phone, receipt_items, total_sum):
        current_time = datetime.now()
        idempotence_key = str(uuid.uuid4())
        formatted_phone = format_phone_number(user_phone)

        try:
            payment_api_response = Payment.create({
                "amount": {
                    "value": f"{total_sum:.2f}",
                    "currency": "RUB"
                },
                "confirmation": {
                    "type": "redirect",
                    "return_url": "https://gk-polus.ru/pay-succefull"
                },
                "capture": True,
                "metadata": {
                    "order_id": order.id,
                    "user_id": user.id,
                    "email": user_email or "",
                    "phone": formatted_phone
                },
                "description": f"Заказ №{order.id}",
                "receipt": {
                    "items": receipt_items,
                    "email": user_email or "",
                    "phone": formatted_phone
                },
                "refundable": False,
                "test": True
            }, idempotence_key)

            # Сохраняем платёж
            PaymentModel.objects.create(
                user=user,
                order=order,
                amount=total_sum,
                currency='RUB',
                status='pending',
                created_at=current_time,
                updated_at=current_time,
                yookassa_id=payment_api_response.id
            )

            return payment_api_response.confirmation.confirmation_url

        except Exception as e:
            return None

    def create(self, request):
        order_id = request.data.get('order_id')
        if not order_id:
            return Response({"error": "order_id не предоставлен."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            existing_order = Order.objects.get(id=order_id)
        except Order.DoesNotExist:
            return Response({"error": "Заказ не найден."}, status=status.HTTP_404_NOT_FOUND)

        user = existing_order.user
        user_email = user.email
        user_phone = user.phone

        # Общая сумма и чек
        total_sum = 0
        receipt_items = []

        for item in existing_order.order_items.all():
            product = item.product
            quantity = item.quantity
            item_total = product.price * quantity * (1 - product.discount / 100)
            total_sum += item_total

            receipt_items.append({
                "description": f"Товар {product.id}, {product.name}, {quantity} шт.",
                "quantity": quantity,
                "amount": {
                    "value": f"{item_total:.2f}",
                    "currency": "RUB"
                },
                "vat_code": 1,
                "payment_subject": "commodity",
                "payment_mode": "full_payment"
            })

        # Если заказ ещё не оплачен — используем его напрямую
        if existing_order.status == 'не оплачен':
            confirmation_url = self.create_payment(
                order=existing_order,
                user=user,
                user_email=user_email,
                user_phone=user_phone,
                receipt_items=receipt_items,
                total_sum=total_sum
            )

            if confirmation_url:
                return Response({"confirmation_url": confirmation_url, "order_id": existing_order.id}, status=status.HTTP_201_CREATED)
            else:
                return Response({"error": "Ошибка при создании платежа", "order_id": existing_order.id}, status=status.HTTP_400_BAD_REQUEST)

        # Иначе — создаём новый заказ на основе существующего
        new_order = Order.objects.create(
            user=user,
            status='не оплачен',
            order_comment=existing_order.order_comment,
            delivery_city=existing_order.delivery_city,
            delivery_address=existing_order.delivery_address,
            delivery_method=existing_order.delivery_method,
            payment_method=existing_order.payment_method,
            payment_method_text=existing_order.payment_method_text,
        )

        for item in existing_order.order_items.all():
            OrderItem.objects.create(order=new_order, product=item.product, quantity=item.quantity)

        confirmation_url = self.create_payment(
            order=new_order,
            user=user,
            user_email=user_email,
            user_phone=user_phone,
            receipt_items=receipt_items,
            total_sum=total_sum
        )

        if confirmation_url:
            return Response({"confirmation_url": confirmation_url, "order_id": new_order.id}, status=status.HTTP_201_CREATED)
        else:
            return Response({"error": "Ошибка при создании платежа"}, status=status.HTTP_400_BAD_REQUEST)