from django.db import transaction
from django.shortcuts import render
from rest_framework import status, viewsets, permissions
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

# Create your views here.
from .models import Cart, CartItem
from .serializers import CartSerializer, CartItemSerializer


class CartItemViewSet(viewsets.ModelViewSet):
    queryset = CartItem.objects.all()
    serializer_class = CartItemSerializer
    permission_classes = [permissions.AllowAny]

    def update(self, request, pk=None):
        try:
            instance = self.get_object()
            serializer = self.get_serializer(instance, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def destroy(self, request, pk=None):
        try:
            instance = self.get_object()
            instance.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
class CartsList(viewsets.ModelViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Cart.objects.all()
    serializer_class = CartSerializer

    @action(detail=True, methods=['DELETE'])
    def clear(self, request, pk=None):
        try:
            cart = self.get_object()
            cart.items.all().delete()
            return Response({'message': 'Корзина очищена'}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['PUT'], url_path='update-items')
    def update_items(self, request, pk=None):
        cart = self.get_object()
        items_data = request.data.get('items', [])

        try:
            with transaction.atomic():
                updated_items = []
                for item_data in items_data:
                    item = cart.items.filter(id=item_data['id']).first()
                    if item:
                        item.quantity = item_data['quantity']
                        item.save()
                        updated_items.append(item)

                serializer = CartItemSerializer(updated_items, many=True)
                return Response({
                    'message': 'Количества товаров обновлены',
                    'items': serializer.data
                })

        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

    @action(detail=True, methods=['DELETE'])
    def delete_item(self, request, pk=None):
        try:
            cart = self.get_object()
            item_id = request.data.get('item_id')

            if not item_id:
                return Response(
                    {'error': 'Не указан ID товара для удаления'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Ищем товар в корзине
            cart_item = cart.items.filter(id=item_id).first()

            if not cart_item:
                return Response(
                    {'error': 'Товар не найден в корзине'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Удаляем товар
            cart_item.delete()

            return Response(
                {'success': True, 'message': 'Товар удален из корзины'},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    # @action(detail=True, methods=['GET', 'PUT'])
    # def detail_edit(self, request, pk=None):
    #     cart = self.get_object()
    #
    #     if request.method == 'GET':
    #         serializer = self.get_serializer(cart)
    #         return Response(serializer.data)
    #
    #     elif request.method == 'PUT':
    #         serializer = self.get_serializer(cart, data=request.data, partial=True)
    #         serializer.is_valid(raise_exception=True)
    #         serializer.save()
    #         return Response(serializer.data)

    @action(detail=True, methods=['PUT'])
    def update_items(self, request, pk=None):
        cart = self.get_object()
        items_data = request.data.get('items', [])
        print(items_data)

        try:
            with transaction.atomic():
                for item_data in items_data:
                    item = cart.items.filter(id=item_data['id']).first()
                    if item:
                        item.quantity = item_data['quantity']
                        item.save()

                serializer = self.get_serializer(cart)
                return Response(serializer.data)

        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )



class CartDetailView(APIView):
    permission_classes = [IsAuthenticated]  # Только авторизованные пользователи могут получить доступ
    def get(self, request):
        try:
            # Получаем корзину текущего пользователя
            cart, created = Cart.objects.get_or_create(user=request.user)  # Предполагается, что у вас есть связь между Cart и User
            serializer = CartSerializer(cart)
            return Response(serializer.data, status=200)
        except Cart.DoesNotExist:
            return Response({"detail": "Корзина не найдена."}, status=404)


    @action(detail=True, methods=['GET', 'PUT'])
    def detail_edit(self, request, pk=None):
        cart = self.get_object()

        if request.method == 'GET':
            serializer = self.get_serializer(cart)
            return Response(serializer.data)

        elif request.method == 'PUT':
            serializer = self.get_serializer(cart, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)


class transferCartToDatabase(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        print("Получен запрос для переноса корзины в базу данных.")

        # Получаем данные корзины из запроса
        data = request.data
        cart_data = data.get('cart', [])
        print(f"Данные корзины из запроса: {cart_data}")
        # Получаем или создаем корзину для текущего пользователя
        cart, created = Cart.objects.get_or_create(user=request.user)
        print(f"Корзина для пользователя {request.user.id} {'создана' if created else 'получена'}.")
        for item_data in cart_data:
            product_id = item_data.get('id')
            quantity = item_data.get('quantity', 1)  # Устанавливаем значение по умолчанию, если quantity не указано
            print(f"Обработка товара: ID = {product_id}, Количество = {quantity}")
            # Проверяем, существует ли товар в корзине
            cart_item, item_created = CartItem.objects.get_or_create(cart=cart, product_id=product_id)
            print(f"Товар {'создан' if item_created else 'найден'} в корзине.")
            if not item_created:
                # Если товар уже существует, суммируем количество
                if cart_item.quantity > quantity:
                    cart_item.quantity = cart_item.quantity
                    print(f"Суммируем количество товара: новое количество = {cart_item.quantity}")
                else:
                    cart_item.quantity = quantity
                    print(f"Суммируем количество товара: новое количество = {cart_item.quantity}")
            else:
                # Если товар новый, устанавливаем количество
                cart_item.quantity = quantity
                print(f"Устанавливаем количество товара: {cart_item.quantity}")
            # Сохраняем изменения
            cart_item.save()
            print(f"Товар {product_id} сохранен в корзине.")
        # Сериализуем корзину и возвращаем актуальные данные
        serializer = CartSerializer(cart)
        print("Корзина сериализована. Возвращаем данные.")
        return Response(serializer.data, status=status.HTTP_200_OK)


class AddToCart(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        print("Получен запрос для добавления товара в корзину.")

        # Получаем данные о товаре из запроса
        data = request.data
        product_id = data.get('id')
        quantity = data.get('quantity', 1)  # Устанавливаем значение по умолчанию, если quantity не указано
        print(f"Добавление товара: ID = {product_id}, Количество = {quantity}")
        # Получаем или создаем корзину для текущего пользователя
        cart, created = Cart.objects.get_or_create(user=request.user)
        print(f"Корзина для пользователя {request.user.id} {'создана' if created else 'получена'}.")
        # Проверяем, существует ли товар в корзине
        cart_item, item_created = CartItem.objects.get_or_create(cart=cart, product_id=product_id)
        print(f"Товар {'создан' if item_created else 'найден'} в корзине.")
        if not item_created:
            # Если товар уже существует, суммируем количество
            cart_item.quantity = quantity
            print(f"Суммируем количество товара: новое количество = {cart_item.quantity}")
        else:
            # Если товар новый, устанавливаем количество
            cart_item.quantity = quantity
            print(f"Устанавливаем количество товара: {cart_item.quantity}")
        # Сохраняем изменения
        cart_item.save()
        print(f"Товар {product_id} сохранен в корзине.")
        # Сериализуем корзину и возвращаем актуальные данные
        serializer = CartSerializer(cart)
        print("Корзина сериализована. Возвращаем данные.")
        return Response(serializer.data, status=status.HTTP_200_OK)



class Delete(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request):
        print("Получен запрос для добавления товара в корзину.")
        # Получаем данные о товаре из запроса
        data = request.data
        product_id = data.get('id')
        print(f'{product_id}')
        # Получаем или создаем корзину для текущего пользователя
        cart = Cart.objects.get(user=request.user)
        # Проверяем, существует ли товар в корзине
        cart_item = CartItem.objects.get(cart=cart, product_id=product_id)
        cart_item.delete()
        # Сериализуем корзину и возвращаем актуальные данные
        serializer = CartSerializer(cart)
        print("Корзина сериализована. Возвращаем данные.")
        return Response(serializer.data, status=status.HTTP_200_OK)