from django.contrib.auth import authenticate
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from users.totp import PASSWORD_ONLY_BLOCKED, user_requires_admin_2fa

from users.models import CustomUser, UserTotp
from users.totp import (
    CHALLENGE_EXPIRED_ERROR,
    GENERIC_CODE_ERROR,
    GENERIC_LOGIN_ERROR,
    TOO_MANY_ATTEMPTS_ERROR,
    challenge_attempts_exceeded,
    clear_failed_attempts,
    confirm_totp_setup,
    get_or_create_pending_totp,
    load_challenge,
    make_challenge,
    register_failed_attempt,
    reset_user_totp,
    setup_payload,
    totp_is_enabled,
    verify_second_factor,
)


def _issue_tokens(user):
    refresh = RefreshToken.for_user(user)
    return {
        'access_token': str(refresh.access_token),
        'refresh_token': str(refresh),
    }


def _find_user_by_phone(phone):
    phone = (phone or '').strip()
    if not phone:
        return None
    return CustomUser.objects.filter(phone=phone).first()


@method_decorator(csrf_exempt, name='dispatch')
class AdminLoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        phone = request.data.get('phone')
        password = request.data.get('password')
        user = _find_user_by_phone(phone)
        authenticated = None
        if user is not None:
            authenticated = authenticate(request, phone=user.phone, password=password)
        if authenticated is None or not authenticated.is_active or authenticated.ban:
            return Response({'error': GENERIC_LOGIN_ERROR}, status=401)

        totp = UserTotp.objects.filter(user=authenticated).first()
        if totp and totp.is_confirmed:
            return Response({
                'challenge_token': make_challenge(authenticated.pk, 'verify'),
                'setup_required': False,
                'totp_required': True,
            })

        pending, secret = get_or_create_pending_totp(authenticated)
        payload = {
            'challenge_token': make_challenge(authenticated.pk, 'setup'),
            'setup_required': True,
            'totp_required': False,
        }
        payload.update(setup_payload(authenticated, secret))
        return Response(payload)


@method_decorator(csrf_exempt, name='dispatch')
class AdminLoginVerifyView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        challenge_token = request.data.get('challenge_token')
        code = request.data.get('code')
        payload = load_challenge(challenge_token)
        if payload is None:
            return Response({'error': CHALLENGE_EXPIRED_ERROR}, status=400)
        if challenge_attempts_exceeded(challenge_token):
            return Response({'error': TOO_MANY_ATTEMPTS_ERROR}, status=429)

        user = CustomUser.objects.filter(pk=payload['uid'], is_active=True).first()
        if user is None or user.ban:
            return Response({'error': CHALLENGE_EXPIRED_ERROR}, status=400)

        totp = UserTotp.objects.filter(user=user).first()
        purpose = payload.get('purpose')

        if purpose == 'setup':
            if totp is None or totp.is_confirmed:
                return Response({'error': CHALLENGE_EXPIRED_ERROR}, status=400)
            backup_codes = confirm_totp_setup(totp, code)
            if not backup_codes:
                locked = register_failed_attempt(challenge_token, totp)
                status = 429 if locked else 400
                error = TOO_MANY_ATTEMPTS_ERROR if locked else GENERIC_CODE_ERROR
                return Response({'error': error}, status=status)
            clear_failed_attempts(challenge_token, totp)
            data = _issue_tokens(user)
            data['backup_codes'] = backup_codes
            data['setup_completed'] = True
            return Response(data)

        if purpose != 'verify' or totp is None or not totp.is_confirmed:
            return Response({'error': CHALLENGE_EXPIRED_ERROR}, status=400)

        if not verify_second_factor(totp, code):
            locked = register_failed_attempt(challenge_token, totp)
            status = 429 if locked else 400
            error = TOO_MANY_ATTEMPTS_ERROR if locked else GENERIC_CODE_ERROR
            return Response({'error': error}, status=status)

        clear_failed_attempts(challenge_token, totp)
        return Response(_issue_tokens(user))


class AdminTotpResetView(APIView):
    permission_classes = [IsAuthenticated]
    authentication_classes = [JWTAuthentication]

    def post(self, request, user_id):
        if not request.user.is_superuser:
            return Response({'error': 'Сбросить 2FA может только суперпользователь.'}, status=403)
        user = CustomUser.objects.filter(pk=user_id).first()
        if user is None:
            return Response({'error': 'Пользователь не найден.'}, status=404)
        reset_user_totp(user)
        return Response({'ok': True, 'totp_enabled': False})


class AdminTotpStatusView(APIView):
    permission_classes = [IsAuthenticated]
    authentication_classes = [JWTAuthentication]

    def get(self, request):
        return Response({'totp_enabled': totp_is_enabled(request.user)})


class PasswordTokenObtainPairView(TokenObtainPairView):
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if user_requires_admin_2fa(serializer.user):
            return Response({'detail': PASSWORD_ONLY_BLOCKED}, status=403)
        return super().post(request, *args, **kwargs)
