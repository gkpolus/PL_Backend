from django.conf import settings
from django.db import IntegrityError, transaction
from django.shortcuts import render
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from drf_yasg import openapi
from rest_framework.decorators import action
from rest_framework.response import Response
from drf_yasg.utils import swagger_auto_schema
from rest_framework import viewsets, generics, status, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
import random
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.views import TokenObtainPairView
import requests

from orders.models import Order
from products.models import Product, Brand, Manufacturer
from tickets.models import TicketCalculationQuantityOfMaterials
from users.models import CustomUser, Code, Bank, Permission, UserPermission, GroupPermission, Page, UserRole, \
    UserProfile
from users.totp import PASSWORD_ONLY_BLOCKED, user_requires_admin_2fa
from users.serializers import CustomUserSerializer, UserRegistrationSerializer, VerificationCodeSerializer, \
    CompanySerializer, BankSerializer, VerifyCodeSerializer, UserRoleSerializer, UserRoleCreateUpdateSerializer
from .utils import (
    check_smspilot_status,
    send_flashcall,
    send_sms,
    send_verification_email,
    code_is_expired,
)
import re

class CustomUserViewSet(viewsets.ModelViewSet):
    queryset = CustomUser.objects.all()
    serializer_class = CustomUserSerializer
    permission_classes = [AllowAny]

    @action(detail=False, methods=['GET'])
    def check_email(self, request):
        """
        Проверка уникальности email
        Пример запроса: /api/products/check_slug/?slug=test-slug
        """
        email = request.query_params.get('email', '').strip()
        if not email:
            return Response(
                {'detail': 'Параметр email обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = CustomUser.objects.filter(email=email).exists()

        # При обновлении бренда исключаем текущий бренд из проверки
        if 'exclude' in request.query_params:
            exists = CustomUser.objects.filter(email=email).exclude(id=request.query_params['exclude']).exists()

        return Response({
            'exists': exists,
            'email': email,
            'message': 'Пользователь с таким email уже существует' if exists else 'email доступен'
        })

    @action(detail=False, methods=['GET'])
    def check_phone(self, request):
        """
        Проверка уникальности phone
        Пример запроса: /api/products/check_article/?article=test-slug
        """
        phone = request.query_params.get('phone', '').strip()
        if not phone:
            return Response(
                {'detail': 'Параметр phone обязателен'},
                status=status.HTTP_400_BAD_REQUEST
            )

        exists = CustomUser.objects.filter(phone=phone).exists()

        # При обновлении бренда исключаем текущий бренд из проверки
        if 'exclude' in request.query_params:
            exists = CustomUser.objects.filter(phone=phone).exclude(id=request.query_params['exclude']).exists()

        return Response({
            'exists': exists,
            'phone': phone,
            'message': 'Пользователь с таким phone уже существует' if exists else 'phone доступен'
        })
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

import string
class JWTRegisterView(generics.CreateAPIView):
    queryset = CustomUser.objects.all()
    permission_classes = (AllowAny,)
    serializer_class = UserRegistrationSerializer

    AUTH_METHOD_PHONE = 'phone'
    AUTH_METHOD_EMAIL = 'email'
    DELIVERY_METHOD_SMS = 'sms'
    DELIVERY_METHOD_FLASHCALL = 'flashcall'
    DELIVERY_METHODS = {DELIVERY_METHOD_SMS, DELIVERY_METHOD_FLASHCALL}

    def post(self, request, *args, **kwargs):
        auth_method = str(request.data.get('auth_method', self.AUTH_METHOD_PHONE)).strip().lower()
        if auth_method == self.AUTH_METHOD_EMAIL:
            return self._register_by_email(request)
        return self._register_by_phone(request)

    def _register_by_email(self, request):
        try:
            print("Получен запрос на вход по email.")
            email = self._normalize_email(request.data.get('email'))
            if not email or not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
                raise ValidationError("Введите корректный email.")

            new_user, created = CustomUser.objects.get_or_create(
                email=email,
                defaults={
                    'is_active': False,
                    'type': None,
                },
            )
            if created:
                new_user.set_unusable_password()
                new_user.save()
                UserProfile.objects.get_or_create(user=new_user)
                print(f"Пользователь {email} успешно создан.")

            verification_code = self._issue_fresh_code(new_user)
            send_verification_email(email, verification_code)
            print(f'Код подтверждения {verification_code} отправлен на email')

            message = (
                "Пользователь успешно создан. Код подтверждения отправлен на вашу почту."
                if created
                else "Код подтверждения отправлен на вашу почту."
            )
            return Response({
                "message": message,
                "delivery_method": "email",
                "auth_method": self.AUTH_METHOD_EMAIL,
            }, status=201)
        except ValidationError as e:
            print(f"Ошибка валидации: {str(e)}")
            return Response({"error": str(e)}, status=400)
        except Exception as e:
            print(f"Произошла ошибка при отправке email: {str(e)}")
            error_text = str(e)
            if 'authentication failed' in error_text.lower() or 'eula' in error_text.lower():
                user_message = (
                    'Не удалось отправить письмо: проверьте настройки почты no-reply@gk-polus.ru '
                    'в Яндекс.Почте (пароль приложения и принятие условий использования).'
                )
            else:
                user_message = 'Не удалось отправить код на почту. Попробуйте позже.'
            return Response({"error": user_message}, status=500)

    def _register_by_phone(self, request):
        try:
            print("Получен запрос на регистрацию.")
            email, phone, password = self._validate_request_data(request)
            delivery_method = self._get_delivery_method(request)
            new_user, created = CustomUser.objects.get_or_create(
                phone=phone,
                defaults={
                    'is_active': False,
                    'type': None
                }
            )
            if created:
                new_user.set_password(password)
                new_user.save()
                UserProfile.objects.get_or_create(user=new_user)
                print(f"Пользователь {new_user.phone} успешно создан.")
                verification_code = self._issue_fresh_code(new_user)
                print("Код подтверждения сохранен в базе данных.")
                send_result = self._send_verification_code(phone, verification_code, delivery_method)
                print(f'Код подтверждения {verification_code} отправлен через {delivery_method}')
                return Response(
                    self._get_delivery_response(delivery_method, send_result, is_new_user=True),
                    status=201
                )

            code_instance, code_created = Code.objects.get_or_create(user=new_user)
            if code_created or not code_instance.code:
                verification_code = self._issue_fresh_code(new_user)
            else:
                verification_code = code_instance.code

            send_result = self._send_verification_code(phone, verification_code, delivery_method)
            print(f'Код подтверждения {verification_code} отправлен через {delivery_method}')
            return Response(
                self._get_delivery_response(delivery_method, send_result),
                status=201
            )

        except ValidationError as e:
            print(f"Ошибка валидации: {str(e)}")
            return Response({"error": str(e)}, status=400)
        except Exception as e:
            print(f"Произошла ошибка: {str(e)}")
            return Response({"error": str(e)}, status=500)

    @staticmethod
    def _normalize_email(email):
        return (email or '').strip().lower()

    @classmethod
    def _issue_fresh_code(cls, user):
        verification_code = ''.join(random.choices(string.digits, k=4))
        code_instance, _ = Code.objects.get_or_create(user=user)
        code_instance.code = verification_code
        code_instance.save()
        return verification_code

    @staticmethod
    def _validate_request_data(request):
        email = request.data.get('email')
        phone = request.data.get('phone')
        password = request.data.get('password')
        if not email:
            # raise ValidationError("Email обязателен.")
            pass
        if not phone:
            raise ValidationError("Номер телефона обязателен.")
        if not password:
            # raise ValidationError("Пароль обязателен.")
            pass
        return email, phone, password

    @classmethod
    def _get_delivery_method(cls, request):
        delivery_method = request.data.get('delivery_method', cls.DELIVERY_METHOD_SMS)
        delivery_method = str(delivery_method).strip().lower()
        if delivery_method not in cls.DELIVERY_METHODS:
            raise ValidationError("Неверный способ доставки кода.")
        return delivery_method

    @classmethod
    def _send_verification_code(cls, phone, verification_code, delivery_method):
        if delivery_method == cls.DELIVERY_METHOD_FLASHCALL:
            return send_flashcall(phone, verification_code)
        return send_sms(phone, f'Ваш код подтверждения: {verification_code}')

    @classmethod
    def _get_delivery_message(cls, delivery_method, is_new_user=False):
        if delivery_method == cls.DELIVERY_METHOD_FLASHCALL:
            prefix = "Пользователь успешно создан. " if is_new_user else ""
            return f"{prefix}Вам поступит звонок. Введите последние 4 цифры номера звонящего."
        prefix = "Пользователь успешно создан. " if is_new_user else ""
        return f"{prefix}Код подтверждения отправлен на ваш номер телефона."

    @classmethod
    def _get_delivery_response(cls, delivery_method, send_result, is_new_user=False):
        response = {
            "message": cls._get_delivery_message(delivery_method, is_new_user=is_new_user),
            "delivery_method": delivery_method,
        }

        if isinstance(send_result, dict):
            send_items = send_result.get('send') or []
            if send_items:
                first_item = send_items[0]
                response["server_id"] = first_item.get("server_id")
                response["delivery_status"] = first_item.get("status")

        return response

    def _check_existing_user(self, email, request):
        existing_user = CustomUser.objects.filter(email=email).first()
        if existing_user:
            if not existing_user.is_active:
                print(f"Пользователь {email} уже зарегистрирован, но не активирован.")
                return Response({
                    "message": "Пользователь уже зарегистрирован, но не активирован. Код отправлен повторно."
                }, status=200)
            else:
                print(f"Пользователь {email} уже существует и активирован.")
                return Response({
                    "error": "Пользователь с таким email уже существует и активирован."
                }, status=400)
        return None
#Create your views here.
# class JWTRegisterView(generics.CreateAPIView):
#     queryset = CustomUser.objects.all()
#     permission_classes = (AllowAny,)
#     serializer_class = UserRegistrationSerializer
#
#     def post(self, request, *args, **kwargs):
#         try:
#             print("Получен запрос на регистрацию.")
#             email, phone, password = self._validate_request_data(request)
#             # Проверяем, существует ли пользователь с таким номером телефона
#             user, created = CustomUser.objects.get_or_create(phone=phone, defaults={'email': email})
#             verification_code = str(random.randint(1000000, 9999999))
#             print(f"Сгенерированный код подтверждения: {verification_code}")
#             if created:
#                 # Новый пользователь, сохраняем и отправляем код
#                 user.set_password(password)
#                 user.is_active = False
#                 user.save()
#                 Code.objects.create(code=verification_code, user=user)
#                 print("Код подтверждения сохранен в базе данных.")
#                 return Response({
#                     "message": "Пользователь успешно создан. Код подтверждения отправлен на ваш номер телефона."
#                 }, status=201)
#             else:
#                 # Пользователь уже существует
#                 print(f"Пользователь {phone} найден.")
#                 code_instance = Code.objects.filter(user=user).first()
#                 if code_instance:
#                     # Код уже существует, информируем пользователя
#                     return Response({
#                         "message": "Код подтверждения отправлен на ваш номер телефона ранее, проверьте ваше устройство."
#                     }, status=200)
#                 else:
#                     # Если кода нет, создаем новый
#                     Code.objects.create(code=verification_code, user=user)
#                     print("Код подтверждения сохранен в базе данных.")
#                     return Response({
#                         "message": "Код подтверждения отправлен на ваш номер телефона."
#                     }, status=201)
#         except ValidationError as e:
#             print(f"Ошибка валидации: {str(e)}")
#             return Response({"error": str(e)}, status=400)
#         except Exception as e:
#             print(f"Произошла ошибка: {str(e)}")
#             return Response({"error": str(e)}, status=500)
#
#     @staticmethod
#     def _validate_request_data(request):
#         email = request.data.get('email')
#         phone = request.data.get('phone')
#         password = request.data.get('password')
#
#         if not email:
#             # raise ValidationError("Email обязателен.")
#             pass
#         if not phone:
#             raise ValidationError("Номер телефона обязателен.")
#         if not password:
# #             raise ValidationError("Пароль обязателен.")
#             pass
#         return email, phone, password

# class VerifyCodeView(generics.GenericAPIView):
#     permission_classes = (AllowAny,)
#     def post(self, request, *args, **kwargs):
#         code = request.data.get('code')
#         phone = request.data.get('phone')
#         try:
#             user = CustomUser.objects.get(phone=phone)
#             code_user = Code.objects.get(user=user)
#
#             user_type = user.type
#
#             if code_user.code == code:
#                 user.is_active = True  # Активируем пользователя
#                 user.save()
#                 code_user.delete()  # Удаляем код после успешной проверки
#                 return Response({"message": "Пользователь успешно активирован.", "get_auth_user_type": user_type}, status=200)
#             else:
#                 return Response({"error": "Неверный код подтверждения."}, status=400)
#         except CustomUser.DoesNotExist:
#             return Response({"error": "Пользователь не найден."}, status=404)
#         except Code.DoesNotExist:
#             return Response({"error": "Код подтверждения не найден."}, status=404)
#         except Exception as e:
#             print(f"Произошла ошибка: {str(e)}")
#             return Response({"error": str(e)}, status=500)

# class VerifyCodeView(generics.GenericAPIView):
#     permission_classes = (AllowAny,)
#     serializer_class = VerifyCodeSerializer
#
#     def post(self, request, *args, **kwargs):
#         code = request.data.get('code')
#         phone = request.data.get('phone')
#
#         try:
#             user = CustomUser.objects.get(phone=phone)
#             code_user = Code.objects.get(user=user)
#             user_type = user.type
#
#             if code_user.code == code:
#                 if not user.is_active:
#                     user.is_active = True  # Активируем пользователя
#                     user.save()
#                     print(f'Пользователь активирован')
#                     code_user.delete()  # Удаляем код после успешной проверки
#                     print(f'Код очищен из базы данных')
#
#                     # Генерация токенов
#                     refresh = RefreshToken.for_user(user)
#                     print(f'Пользователь залогинен в ситеме')
#
#                     return Response({
#                         "message": "Пользователь успешно активирован.",
#                         "get_auth_user_type": user_type,
#                         "refresh": str(refresh),
#                         "access": str(refresh.access_token),
#                     }, status=200)
#                 else:
#                     print(f'Пользователь уже активирован в системе')
#                     code_user.delete()  # Удаляем код после успешной проверки
#                     print(f'Код очищен из базы данных')
#                     # Генерация токенов
#                     refresh = RefreshToken.for_user(user)
#                     print(f'Пользователь залогинен в ситеме')
#
#                     return Response({
#                         "message": "Пользователь успешно активирован.",
#                         "get_auth_user_type": user_type,
#                         "refresh": str(refresh),
#                         "access": str(refresh.access_token),
#                     }, status=200)
#
#                 return Response({"error": "Неверный код подтверждения."}, status=400)
#
#         except CustomUser.DoesNotExist:
#             return Response({"error": "Пользователь не найден."}, status=404)
#         except Code.DoesNotExist:
#             return Response({"error": "Код подтверждения не найден."}, status=404)
#         except Exception as e:
#             print(f"Произошла ошибка: {str(e)}")
#             return Response({"error": str(e)}, status=500)



class VerifyCodeView(generics.GenericAPIView):
    permission_classes = (AllowAny,)
    serializer_class = VerifyCodeSerializer

    def post(self, request, *args, **kwargs):
        serializer = VerifyCodeSerializer(data=request.data)
        if not serializer.is_valid():
            first_error = next(iter(serializer.errors.values()))[0]
            if isinstance(first_error, list):
                first_error = first_error[0]
            return Response({"error": str(first_error)}, status=400)

        code = serializer.validated_data['code']
        phone = serializer.validated_data.get('phone')
        email = serializer.validated_data.get('email')

        try:
            if email:
                user = CustomUser.objects.get(email=email)
            else:
                user = CustomUser.objects.get(phone=phone)
            code_user = Code.objects.get(user=user)
            user_type = user.type

            if code_is_expired(code_user):
                return Response(
                    {"error": "Срок действия кода истёк. Запросите новый код."},
                    status=400,
                )

            if code_user.code == code:
                if not user.is_active:
                    user.is_active = True
                    user.save()
                    print('Пользователь активирован')
                else:
                    print('Пользователь уже активирован в системе')

                code_user.delete()
                print('Код очищен из базы данных')

                refresh = RefreshToken.for_user(user)
                print('Пользователь залогинен в системе')

                return Response({
                    "message": "Пользователь успешно активирован.",
                    "get_auth_user_type": user_type,
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),
                }, status=200)

            return Response({"error": "Неверный код подтверждения."}, status=400)

        except CustomUser.DoesNotExist:
            return Response({"error": "Пользователь не найден."}, status=404)
        except Code.DoesNotExist:
            return Response({"error": "Код подтверждения не найден."}, status=404)
        except Exception as e:
            print(f"Произошла ошибка: {str(e)}")
            return Response({"error": str(e)}, status=500)


class VerificationDeliveryStatusView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        server_id = request.query_params.get('server_id')
        if not server_id:
            return Response({"error": "server_id обязателен."}, status=status.HTTP_400_BAD_REQUEST)

        result = check_smspilot_status(server_id)
        if result.get("status") == "error":
            return Response({"error": result.get("message")}, status=status.HTTP_400_BAD_REQUEST)

        check_items = result.get('check') or []
        if not check_items:
            return Response({"error": "Статус сообщения не найден."}, status=status.HTTP_404_NOT_FOUND)

        status_item = check_items[0]
        return Response({
            "server_id": status_item.get("server_id"),
            "phone": status_item.get("phone"),
            "status": str(status_item.get("status")),
            "error": status_item.get("error"),
            "error_ru": status_item.get("error_ru"),
            "error_en": status_item.get("error_en"),
        }, status=status.HTTP_200_OK)


class YandexAuthView(APIView):
    permission_classes = [AllowAny]

    token_url = 'https://oauth.yandex.ru/token'
    profile_url = 'https://login.yandex.ru/info'

    def post(self, request):
        code = request.data.get('code')
        redirect_uri = request.data.get('redirect_uri')

        if not code:
            return Response({"error": "Не передан код авторизации Яндекса."}, status=status.HTTP_400_BAD_REQUEST)
        if not redirect_uri:
            return Response({"error": "Не передан redirect_uri."}, status=status.HTTP_400_BAD_REQUEST)
        if not settings.YANDEX_CLIENT_ID or not settings.YANDEX_CLIENT_SECRET:
            return Response({"error": "Яндекс OAuth не настроен."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        try:
            token_response = requests.post(
                self.token_url,
                data={
                    'grant_type': 'authorization_code',
                    'code': code,
                    'client_id': settings.YANDEX_CLIENT_ID,
                    'client_secret': settings.YANDEX_CLIENT_SECRET,
                    'redirect_uri': redirect_uri,
                },
                timeout=10,
            )
            token_data = token_response.json()

            if token_response.status_code >= 400 or 'access_token' not in token_data:
                return Response(
                    {"error": token_data.get('error_description') or token_data.get('error') or "Не удалось получить токен Яндекса."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            profile_response = requests.get(
                self.profile_url,
                headers={'Authorization': f"OAuth {token_data['access_token']}"},
                params={'format': 'json'},
                timeout=10,
            )
            profile_data = profile_response.json()

            if profile_response.status_code >= 400:
                return Response(
                    {"error": profile_data.get('error_description') or "Не удалось получить профиль Яндекса."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            email = profile_data.get('default_email')
            if not email:
                emails = profile_data.get('emails') or []
                email = emails[0] if emails else None
            if not email:
                return Response({"error": "Яндекс не вернул email пользователя."}, status=status.HTTP_400_BAD_REQUEST)

            user, created = CustomUser.objects.get_or_create(
                email=email,
                defaults={
                    'first_name': profile_data.get('first_name') or '',
                    'last_name': profile_data.get('last_name') or '',
                    'is_active': True,
                    'type': None,
                },
            )

            update_fields = []
            if not user.is_active:
                user.is_active = True
                update_fields.append('is_active')
            if created:
                user.set_unusable_password()
                update_fields.append('password')
            if not user.first_name and profile_data.get('first_name'):
                user.first_name = profile_data.get('first_name')
                update_fields.append('first_name')
            if not user.last_name and profile_data.get('last_name'):
                user.last_name = profile_data.get('last_name')
                update_fields.append('last_name')
            if update_fields:
                user.save(update_fields=update_fields)

            refresh = RefreshToken.for_user(user)
            return Response({
                "message": "Пользователь авторизован через Яндекс.",
                "get_auth_user_type": user.type,
                "refresh": str(refresh),
                "access": str(refresh.access_token),
            }, status=status.HTTP_200_OK)
        except requests.RequestException:
            return Response({"error": "Ошибка соединения с Яндекс OAuth."}, status=status.HTTP_502_BAD_GATEWAY)
        except ValueError:
            return Response({"error": "Некорректный ответ Яндекс OAuth."}, status=status.HTTP_502_BAD_GATEWAY)
        except Exception as e:
            print(f"Ошибка авторизации через Яндекс: {str(e)}")
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class VkAuthView(APIView):
    permission_classes = [AllowAny]

    token_url = 'https://id.vk.ru/oauth2/auth'
    user_info_url = 'https://id.vk.ru/oauth2/user_info'

    @staticmethod
    def _normalize_phone(phone):
        if not phone:
            return None
        digits = ''.join(ch for ch in str(phone) if ch.isdigit())
        if not digits:
            return None
        if digits.startswith('8') and len(digits) == 11:
            digits = f'7{digits[1:]}'
        if len(digits) == 10:
            digits = f'7{digits}'
        return f'+{digits}'

    def _issue_tokens(self, user):
        refresh = RefreshToken.for_user(user)
        return Response({
            "message": "Пользователь авторизован через VK ID.",
            "get_auth_user_type": user.type,
            "email": user.email,
            "refresh": str(refresh),
            "access": str(refresh.access_token),
        }, status=status.HTTP_200_OK)

    @staticmethod
    def _format_integrity_error(exc):
        message = str(exc)
        if 'users_phone_key' in message or '(phone)=' in message:
            return (
                'Этот номер телефона уже привязан к другому аккаунту. '
                'Войдите по телефону или обратитесь в поддержку.'
            )
        if 'users_email_key' in message or '(email)=' in message:
            return (
                'Этот email уже привязан к другому аккаунту. '
                'Войдите по почте или обратитесь в поддержку.'
            )
        return 'Не удалось войти через VK ID. Попробуйте другой способ авторизации.'

    def _get_or_create_user(self, profile):
        user_info = profile.get('user') or {}
        email = (user_info.get('email') or '').strip().lower() or None
        phone = self._normalize_phone(user_info.get('phone'))
        vk_user_id = user_info.get('user_id')
        first_name = user_info.get('first_name') or ''
        last_name = user_info.get('last_name') or ''
        synthetic_email = f'vk_{vk_user_id}@oauth.gk-polus.local' if vk_user_id else None

        user = None
        created = False

        # Сначала телефон: пользователь мог зарегистрироваться по SMS/звонку.
        if phone:
            user = CustomUser.objects.filter(phone=phone).first()
        if not user and email:
            user = CustomUser.objects.filter(email__iexact=email).first()
        if not user and synthetic_email:
            user = CustomUser.objects.filter(email=synthetic_email).first()

        if not user:
            created = True
            user = CustomUser(
                first_name=first_name,
                last_name=last_name,
                is_active=True,
                type=None,
            )
            if email:
                user.email = email
            elif synthetic_email:
                user.email = synthetic_email
            if phone:
                user.phone = phone
            if not user.email and not user.phone:
                return None, False
            user.set_unusable_password()
            user.save()
        else:
            update_fields = []
            if not user.is_active:
                user.is_active = True
                update_fields.append('is_active')
            if not user.first_name and first_name:
                user.first_name = first_name
                update_fields.append('first_name')
            if not user.last_name and last_name:
                user.last_name = last_name
                update_fields.append('last_name')
            if phone and not user.phone:
                user.phone = phone
                update_fields.append('phone')
            if email and not user.email:
                email_taken = CustomUser.objects.filter(email__iexact=email).exclude(pk=user.pk).exists()
                if not email_taken:
                    user.email = email
                    update_fields.append('email')
            if update_fields:
                user.save(update_fields=update_fields)

        return user, created

    def post(self, request):
        code = request.data.get('code')
        redirect_uri = request.data.get('redirect_uri')
        code_verifier = request.data.get('code_verifier')
        device_id = request.data.get('device_id')
        state = request.data.get('state')

        if not code:
            return Response({"error": "Не передан код авторизации VK ID."}, status=status.HTTP_400_BAD_REQUEST)
        if not redirect_uri:
            return Response({"error": "Не передан redirect_uri."}, status=status.HTTP_400_BAD_REQUEST)
        if not code_verifier:
            return Response({"error": "Не передан code_verifier."}, status=status.HTTP_400_BAD_REQUEST)
        if not device_id:
            return Response({"error": "Не передан device_id."}, status=status.HTTP_400_BAD_REQUEST)
        if not state:
            return Response({"error": "Не передан state."}, status=status.HTTP_400_BAD_REQUEST)
        if not settings.VK_CLIENT_ID:
            return Response({"error": "VK ID OAuth не настроен."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        try:
            token_response = requests.post(
                self.token_url,
                data={
                    'grant_type': 'authorization_code',
                    'code': code,
                    'code_verifier': code_verifier,
                    'redirect_uri': redirect_uri,
                    'client_id': settings.VK_CLIENT_ID,
                    'device_id': device_id,
                    'state': state,
                },
                headers={'Content-Type': 'application/x-www-form-urlencoded'},
                timeout=10,
            )
            token_data = token_response.json()

            if token_response.status_code >= 400 or 'access_token' not in token_data:
                return Response(
                    {
                        "error": token_data.get('error_description')
                        or token_data.get('error')
                        or "Не удалось получить токен VK ID.",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            profile_response = requests.post(
                self.user_info_url,
                data={
                    'client_id': settings.VK_CLIENT_ID,
                    'access_token': token_data['access_token'],
                },
                headers={'Content-Type': 'application/x-www-form-urlencoded'},
                timeout=10,
            )
            profile_data = profile_response.json()

            if profile_response.status_code >= 400 or 'user' not in profile_data:
                return Response(
                    {
                        "error": profile_data.get('error_description')
                        or profile_data.get('error')
                        or "Не удалось получить профиль VK ID.",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            user, _created = self._get_or_create_user(profile_data)
            if not user:
                return Response(
                    {"error": "VK ID не вернул данные, по которым можно создать пользователя."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            return self._issue_tokens(user)
        except IntegrityError as e:
            print(f"Ошибка авторизации через VK ID (IntegrityError): {str(e)}")
            return Response(
                {"error": self._format_integrity_error(e)},
                status=status.HTTP_409_CONFLICT,
            )
        except requests.RequestException:
            return Response({"error": "Ошибка соединения с VK ID."}, status=status.HTTP_502_BAD_GATEWAY)
        except ValueError:
            return Response({"error": "Некорректный ответ VK ID."}, status=status.HTTP_502_BAD_GATEWAY)
        except Exception as e:
            print(f"Ошибка авторизации через VK ID: {str(e)}")
            error_text = str(e)
            if 'duplicate key value violates unique constraint' in error_text:
                error_text = self._format_integrity_error(e)
            return Response({"error": error_text}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class JWTLoginView(TokenObtainPairView):
    permission_classes = (AllowAny,)

    @swagger_auto_schema(
        operation_summary="Авторизация пользователя",
        operation_description="Выполняет авторизацию пользователя и возвращает access и refresh токены.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'email': openapi.Schema(type=openapi.TYPE_STRING, description='Email пользователя'),
                'password': openapi.Schema(type=openapi.TYPE_STRING, description='Пароль пользователя'),
            },
            required=['email', 'password']
        ),
        responses={
            200: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'access_token': openapi.Schema(type=openapi.TYPE_STRING, description='Access токен для доступа'),
                    'refresh_token': openapi.Schema(type=openapi.TYPE_STRING,
                                                    description='Refresh токен для обновления'),
                }
            ),
            401: "Неверные учетные данные"
        }
    )
    @csrf_exempt
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if user_requires_admin_2fa(serializer.user):
            return Response({'detail': PASSWORD_ONLY_BLOCKED}, status=403)

        # Получаем стандартные токены через родительский метод
        response = super().post(request, *args, **kwargs)

        # Изменяем имена ключей в ответе
        response_data = response.data
        return Response({
            'access_token': response_data.get('access'),
            'refresh_token': response_data.get('refresh'),
        })

class JWTLogoutView(APIView):
    permission_classes = (IsAuthenticated,)

    @swagger_auto_schema(
        operation_summary="Логаут пользователя",
        operation_description="Удаляет refresh-токен из черного списка, чтобы завершить сессию пользователя.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'refresh_token': openapi.Schema(type=openapi.TYPE_STRING, description='Refresh токен пользователя'),
            },
            required=['refresh_token']
        ),
        responses={
            205: "Logout successful",
            400: "Invalid token or request data"
        }
    )
    @csrf_exempt
    def post(self, request):
        try:
            refresh_token = request.data["refresh_token"]
            token = RefreshToken(refresh_token)
            token.blacklist()

            return Response(status=205)
        except Exception as e:
            return Response(status=400)

class UserProfileInfoView(APIView):
    permission_classes = [IsAuthenticated]
    authentication_classes = [JWTAuthentication]
    serializer_class = CustomUserSerializer

    @swagger_auto_schema(
        operation_summary="Получение информации о пользователе",
        operation_description="Возвращает данные о текущем авторизованном пользователе.",
        responses={
            200: openapi.Response(
                description="Информация о пользователе",
                schema=serializer_class
            ),
            401: "Неверные или отсутствующие учетные данные",
        },
        manual_parameters=[
            openapi.Parameter(
                'Authorization',
                openapi.IN_HEADER,
                description="JWT токен для авторизации",
                type=openapi.TYPE_STRING,
                required=True
            )
        ]
    )
    def get(self, request):
        user = request.user
        serializer = self.serializer_class(user)
        return Response(serializer.data)

    @swagger_auto_schema(
        operation_summary="Обновление информации о пользователе",
        operation_description="Позволяет обновить часть данных текущего авторизованного пользователя.",
        request_body=serializer_class,
        responses={
            200: openapi.Response(
                description="Успешное обновление данных",
                schema=serializer_class
            ),
            400: "Неверные данные",
            401: "Неверные или отсутствующие учетные данные",
        }
    )
    def patch(self, request):
        user = request.user
        serializer = self.serializer_class(user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


def dashboard_callback(request, context):
    users = CustomUser.objects.all()
    products = Product.objects.all()
    brands = Brand.objects.all()
    manufacturers = Manufacturer.objects.all()
    orders = Order.objects.all()
    tiket2 = TicketCalculationQuantityOfMaterials.objects.all()
    context.update({
        "users_count": users.count(),
        "users_fl": users.filter(type='FL').count(),
        "users_ul": users.filter(type='UL').count(),
        "products_count": products.count(),
        "products_amount": products.count(),
        "brands_count": brands.count(),
        "manufacturers_count": manufacturers.count(),
        "orders_count": orders.count(),
        "tiket2_count": tiket2.count()
    })

    return context


from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from .serializers import UserUpdateSerializer
from .models import Company
from .models import CustomUser  # Импортируйте вашу модель пользователя


from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import CustomUser, Company  # Импортируйте ваши модели
class UserUpdateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @staticmethod
    def _normalize_email(value):
        return (value or '').strip().lower() or None

    def put(self, request, *args, **kwargs):
        user = request.user
        user_type = request.data.get('type')

        if user_type not in ('FL', 'UL'):
            return Response({"error": "Укажите тип учётной записи."}, status=status.HTTP_400_BAD_REQUEST)

        requested_email = self._normalize_email(request.data.get('email'))
        current_email = self._normalize_email(user.email)

        if requested_email and requested_email != current_email:
            if CustomUser.objects.filter(email__iexact=requested_email).exclude(pk=user.pk).exists():
                return Response(
                    {
                        "error": (
                            "Этот email уже привязан к другому аккаунту. "
                            "Войдите по почте или обратитесь в поддержку."
                        )
                    },
                    status=status.HTTP_409_CONFLICT,
                )
            user.email = requested_email
        elif not current_email and not requested_email:
            return Response({"error": "Укажите email."}, status=status.HTTP_400_BAD_REQUEST)

        password = request.data.get('password')
        if password:
            user.set_password(password)

        user.type = user_type

        try:
            user.save()
        except IntegrityError as exc:
            message = str(exc)
            if 'users_email_key' in message or '(email)=' in message:
                return Response(
                    {
                        "error": (
                            "Этот email уже привязан к другому аккаунту. "
                            "Войдите по почте или обратитесь в поддержку."
                        )
                    },
                    status=status.HTTP_409_CONFLICT,
                )
            raise

        if user_type == 'UL':
            company_name = request.data.get('company_name', '')
            inn = request.data.get('inn', '')
            company, _created = Company.objects.get_or_create(user=user)
            company.name = company_name
            company.inn = inn
            company.save()

        return Response({"message": "Данные пользователя успешно обновлены."}, status=status.HTTP_200_OK)


class SubmitFormView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request):
        user = request.user
        last_name = request.data.get('last_name')
        first_name = request.data.get('first_name')
        patronymic = request.data.get('patronymic')
        # Обновление данных пользователя
        user.first_name = first_name
        user.last_name = last_name
        user.save()
        # Получение данных о компании и банке из запроса
        company_data = request.data.get('company', {})
        bank_data = request.data.get('bank', {})

        company_name = request.data.get('company_name')
        kompany_inn = request.data.get('kompany_inn')
        ogrn = request.data.get('ogrn')
        kpp = request.data.get('kpp')
        ul_address = request.data.get('ul_address')
        bank_name = request.data.get('bank_name')
        bank_inn = request.data.get('bank_inn')
        bik = request.data.get('bik')
        settlement = request.data.get('settlement')
        correspondent = request.data.get('correspondent')

        print("Название компании:", company_name)
        print("ИНН компании:", kompany_inn)
        print("ОГРН:", ogrn)
        print("КПП:", kpp)
        print("Юридический адрес:", ul_address)
        print("Название банка:", bank_name)
        print("ИНН банка:", bank_inn)
        print("БИК:", bik)
        print("Расчетный счет:", settlement)
        print("Корреспондентский счет:", correspondent)


        # Поиск компании по ИНН
        company = Company.objects.filter(user=user).first()
        if not company:
            # Если компании не существует, создаем новую
            company = Company.objects.create(
                name=company_name,
                inn=kompany_inn,
                ogrn=ogrn,
                kpp=kpp,
                ul_address=ul_address,
                user=user
            )
            created_company = True
        else:
            created_company = False
            company.inn = kompany_inn
            company.ogrn = ogrn
            company.kpp = kpp
            company.ul_address = kompany_inn
            company.user = user
            company.save()

        # Поиск банка по БИК
        bank = Bank.objects.filter(user=user).first()
        if not bank:
            # Если банка не существует, создаем новый
            bank = Bank.objects.create(
                name=bank_name,
                bik=bik,
                inn=bank_inn,
                settlement=settlement,
                correspondent=correspondent,
                user=user
            )
            created_bank = True
        else:
            created_bank = False
            bank.name = bank_name
            bank.bik = bik
            bank.inn = bank_inn
            bank.settlement = settlement
            bank.correspondent = correspondent
            bank.user = user
            bank.save()
        # Возвращаем ответ
        return Response({
            'message': 'Данные успешно обновлены',
            'created_company': created_company,
            'created_bank': created_bank,
        })

        #
        # company_serializer = CompanySerializer(data=request.data.get('company'))
        # bank_serializer = BankSerializer(data=request.data.get('bank'))

        # if company_serializer.is_valid() and bank_serializer.is_valid():
        #     company_data = company_serializer.validated_data
        #     bank_data = bank_serializer.validated_data
        #     company_data.save()
        #     bank_data.save()
        #
        #     return Response({
        #         'company': company_serializer.validated_data,
        #         'bank': bank_serializer.validated_data
        #     }, status=status.HTTP_201_CREATED)


        # return Response({'message': 'Данные успешно получены!'}, status=status.HTTP_200_OK)


from .serializers import (
    PermissionSerializer,
    UserPermissionSerializer,
    GroupPermissionSerializer
)

class PermissionViewSet(viewsets.ModelViewSet):
    queryset = Permission.objects.all()
    serializer_class = PermissionSerializer
    # permission_classes = [IsAdminUser]

class UserPermissionViewSet(viewsets.ModelViewSet):
    queryset = UserPermission.objects.all()
    serializer_class = UserPermissionSerializer
#     permission_classes = [IsAdminUser]

class GroupPermissionViewSet(viewsets.ModelViewSet):
    queryset = GroupPermission.objects.all()
    serializer_class = GroupPermissionSerializer
#     permission_classes = [IsAdminUser]

import re


class UserCreateAPIView(APIView):
    """
    API для создания и обновления пользователей
    Поддерживает создание как обычных пользователей, так и суперпользователей,
    а также обновление существующих пользователей по ID
    """
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        print(request.data)
        try:
            user_id = request.data.get('id')

            # Если передан ID - это запрос на обновление
            if user_id:
                return self.update_user(request, user_id)
            # Иначе - создание нового пользователя
            else:
                return self.create_user(request)

        except ValidationError as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            # Логирование ошибки для администратора
            print(f"Ошибка при обработке пользователя: {str(e)}")
            return Response(
                {'error': 'Произошла ошибка при обработке пользователя'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def create_user(self, request):
        print(request.data)
        """Создание нового пользователя"""
        required_fields = ['phone', 'email', 'password']
        missing_fields = [field for field in required_fields if field not in request.data]

        if missing_fields:
            return Response(
                {'error': f'Обязательные поля отсутствуют: {", ".join(missing_fields)}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Валидация email
        email = request.data['email'].strip()
        if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
            return Response(
                {'email': 'Введите корректный email адрес'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Валидация пароля
        password = request.data['password']
        if len(password) < 8:
            return Response(
                {'password': 'Пароль должен содержать минимум 8 символов'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Проверка уникальности phone и email
        if CustomUser.objects.filter(phone=request.data['phone']).exists():
            return Response(
                {'phone': 'Пользователь с таким phone уже существует'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if CustomUser.objects.filter(email=email).exists():
            return Response(
                {'email': 'Пользователь с таким email уже существует'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Создание пользователя
        user_data = {
            'first_name': request.data.get('first_name', ''),
            'last_name': request.data.get('last_name', ''),
            'patronymic': request.data.get('patronymic', ''),
            'phone': request.data['phone'],
            'email': email,
            'password': password,
            'is_active': request.data.get('is_active', True),
            'type': request.data.get('type', 'FL'),
            'is_staff': request.data.get('is_staff', False),
            'is_admin': request.data.get('is_admin', False),
            'is_superuser': request.data.get('is_superuser', False)
        }

        # Создание суперпользователя (если запрошено)
        is_superuser = user_data['is_superuser']

        if is_superuser:
            user = CustomUser.objects.create_superuser(**user_data)
        else:
            # user = CustomUser.objects.create_user(**user_data)
            user = CustomUser.objects.create_user(
                email=email,
                phone=request.data['phone'],
                password=password,  # передаём явно
                **{k: v for k, v in user_data.items() if k not in ['email', 'phone', 'password']}
            )

        # Обновление ManyToMany связей
        if 'roles' in request.data:
            role_objects = request.data.getlist('roles')
            user.profile.roles.set(role_objects)  # Устанавливаем роли
        if 'custom_permissions' in request.data:
            permission_objects = request.data.getlist('custom_permissions')
            user.profile.custom_permissions.set(permission_objects)  # Устанавливаем индивидуальные права
        user.profile.save()  # Сохраняем изменения профиля
        return self.get_user_response(user, status.HTTP_201_CREATED)

    def update_user(self, request, user_id):
        """Обновление существующего пользователя"""
        try:
            user = CustomUser.objects.get(id=user_id)
        except CustomUser.DoesNotExist:
            return Response(
                {'error': 'Пользователь не найден'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Обновляем только разрешенные поля
        updatable_fields = [
            'first_name', 'last_name', 'patronymic',
            'phone', 'email', 'is_active', 'type',
            'is_staff', 'is_admin', 'is_superuser'
        ]

        # Валидация email, если он предоставлен
        if 'email' in request.data:
            email = request.data['email'].strip()
            if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
                return Response(
                    {'email': 'Введите корректный email адрес'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            # Проверка уникальности email
            if CustomUser.objects.filter(email=email).exclude(id=user_id).exists():
                return Response(
                    {'email': 'Пользователь с таким email уже существует'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            user.email = email

        # Валидация phone, если он предоставлен
        if 'phone' in request.data:
            phone = request.data['phone']
            # Проверка уникальности phone
            if CustomUser.objects.filter(phone=phone).exclude(id=user_id).exists():
                return Response(
                    {'phone': 'Пользователь с таким phone уже существует'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            user.phone = phone

        # Обновление остальных полей
        for field in updatable_fields:
            if field in request.data and field not in ['email', 'phone']:
                setattr(user, field, request.data[field])

        # Если предоставлен пароль - обновляем его
        if 'password' in request.data:
            password = request.data['password']
            if len(password) < 8:
                return Response(
                    {'password': 'Пароль должен содержать минимум 8 символов'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            user.set_password(password)

        # Обновление ManyToMany связей
        if 'roles' in request.data:
            role_objects = request.data.getlist('roles')
            user.profile.roles.set(role_objects)  # Устанавливаем роли
        if 'custom_permissions' in request.data:
            permission_objects = request.data.getlist('custom_permissions')
            user.profile.custom_permissions.set(permission_objects)  # Устанавливаем индивидуальные права
        user.profile.save()  # Сохраняем изменения профиля
        user.save()
        return self.get_user_response(user, status.HTTP_200_OK)

    def get_user_response(self, user, status_code):
        """Формирование ответа с данными пользователя"""
        response_data = {
            'id': user.id,
            'email': user.email,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'patronymic': user.patronymic,
            'phone': user.phone,
            'is_active': user.is_active,
            'is_staff': user.is_staff,
            'is_superuser': user.is_superuser,
            'type': user.type,
            'date_joined': user.date_joined
        }
        return Response(response_data, status=status_code)




from django.views.decorators.http import require_GET
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse

@login_required
@require_GET
def get_permissions(request):
    permissions = getattr(request.user, '_cached_permissions', {})
    return JsonResponse({'permissions': permissions})


class PermissionCheckView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Права уже есть в JWT, но можно пересчитать для надёжности
        permissions = {}
        for role in request.user.profile.roles.all():
            for perm in role.permissions.all():
                if perm.page.name not in permissions:
                    permissions[perm.page.name] = {}
                permissions[perm.page.name][perm.permission_type.name] = True

        return Response({'permissions': permissions})

class RoleListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        roles = UserRole.objects.prefetch_related(
            'permissions',
            'permissions__page',
            'permissions__permission_type'
        ).all()

        data = []
        for role in roles:
            permissions_dict = {}

            # Группируем права по страницам
            for perm in role.permissions.all():
                page_name = perm.page.name
                perm_type = perm.permission_type.name

                if page_name not in permissions_dict:
                    permissions_dict[page_name] = []

                if perm_type not in permissions_dict[page_name]:
                    permissions_dict[page_name].append(perm_type)

            data.append({
                'id': role.id,
                'name': role.name,
                'permissions': permissions_dict
            })

        return Response(data)


class RoleViewSet(viewsets.ModelViewSet):
    queryset = UserRole.objects.prefetch_related('permissions').all()
    permission_classes = [AllowAny]

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return UserRoleCreateUpdateSerializer
        return UserRoleSerializer

    @action(detail=False, methods=['POST'])
    def bulk_create(self, request):
        serializer = self.get_serializer(data=request.data, many=True)
        try:
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            headers = self.get_success_headers(serializer.data)
            return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['DELETE'])
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])

        if not ids:
            return Response(
                {'detail': 'Не предоставлены ID для удаления'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            with transaction.atomic():
                # Проверяем существование всех ролей
                existing_roles = self.queryset.filter(id__in=ids)
                if existing_roles.count() != len(ids):
                    missing_ids = set(ids) - set(existing_roles.values_list('id', flat=True))
                    return Response(
                        {'detail': f'Следующие роли не найдены: {missing_ids}'},
                        status=status.HTTP_404_NOT_FOUND
                    )

                # Удаляем роли
                deleted_count, _ = existing_roles.delete()

                return Response(
                    {'detail': f'Успешно удалено {deleted_count} ролей'},
                    status=status.HTTP_200_OK
                )
        except Exception as e:
            return Response(
                {'detail': f'Ошибка при удалении: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def create(self, request, *args, **kwargs):
        try:
            return super().create(request, *args, **kwargs)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def update(self, request, *args, **kwargs):
        try:
            return super().update(request, *args, **kwargs)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class PermissionListView(APIView):
    permission_classes = [AllowAny]
    def get(self, request):
        perms = Permission.objects.select_related('page', 'permission_type').all()
        data = [{
            'id': p.id,
            'page': {'id': p.page.id, 'title': p.page.title},
            'permission_type': {'id': p.permission_type.id, 'title': p.permission_type.title}
        } for p in perms]
        return Response(data)

class PageListView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        pages = Page.objects.all().values('id', 'title')
        return Response(list(pages))

class UserPermissionsView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, user_id):
        profile = request.user.profile
        return Response({
            'roles': list(profile.roles.values_list('id', flat=True)),
            'permissions': list(profile.custom_permissions.values_list('id', flat=True))
        })