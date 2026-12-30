import base64
import hashlib
import io
import secrets
import string

import pyotp
import qrcode
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core import signing
from django.core.cache import cache
from django.utils import timezone

from users.models import UserProfile, UserTotp

CHALLENGE_SALT = 'users.admin.2fa'
CHALLENGE_MAX_AGE = 300
TOTP_ISSUER = 'POLUS'
TOTP_DIGITS = 6
TOTP_INTERVAL = 30
TOTP_VALID_WINDOW = 1
BACKUP_CODE_COUNT = 8
MAX_FAILED_ATTEMPTS = 5
GENERIC_LOGIN_ERROR = 'Неверный телефон или пароль.'
GENERIC_CODE_ERROR = 'Неверный код подтверждения.'
CHALLENGE_EXPIRED_ERROR = 'Сессия входа истекла. Введите телефон и пароль снова.'
TOO_MANY_ATTEMPTS_ERROR = 'Слишком много неверных попыток. Войдите снова.'
PASSWORD_ONLY_BLOCKED = 'Для входа используйте двухфакторную проверку.'


def _fernet():
    digest = hashlib.sha256(settings.SECRET_KEY.encode('utf-8')).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(secret):
    return _fernet().encrypt(secret.encode('utf-8')).decode('utf-8')


def decrypt_secret(token):
    try:
        return _fernet().decrypt(token.encode('utf-8')).decode('utf-8')
    except (InvalidToken, ValueError, TypeError):
        return None


def generate_secret():
    return pyotp.random_base32()


def totp_for_secret(secret):
    return pyotp.TOTP(secret, digits=TOTP_DIGITS, interval=TOTP_INTERVAL)


def current_timestep():
    return int(timezone.now().timestamp()) // TOTP_INTERVAL


def provisioning_uri(secret, account_name):
    return totp_for_secret(secret).provisioning_uri(
        name=account_name or 'admin',
        issuer_name=TOTP_ISSUER,
    )


def qr_data_uri(otpauth_uri):
    image = qrcode.make(otpauth_uri)
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    encoded = base64.b64encode(buffer.getvalue()).decode('ascii')
    return f'data:image/png;base64,{encoded}'


def generate_backup_codes():
    alphabet = string.ascii_uppercase + string.digits
    codes = []
    for _ in range(BACKUP_CODE_COUNT):
        raw = ''.join(secrets.choice(alphabet) for _ in range(8))
        codes.append(f'{raw[:4]}-{raw[4:]}')
    return codes


def hash_backup_codes(codes):
    return [make_password(normalize_backup_code(code)) for code in codes]


def normalize_backup_code(code):
    return ''.join(ch for ch in str(code or '').upper() if ch.isalnum())


def normalize_totp_code(code):
    return ''.join(ch for ch in str(code or '') if ch.isdigit())


def user_requires_admin_2fa(user):
    if not user or not getattr(user, 'is_active', False):
        return False
    if user.is_staff or user.is_superuser or user.is_admin:
        return True
    try:
        profile = user.profile
    except UserProfile.DoesNotExist:
        profile = None
    if profile is not None:
        if profile.roles.exists() or profile.custom_permissions.exists():
            return True
    return UserTotp.objects.filter(user=user, is_confirmed=True).exists()


def totp_is_enabled(user):
    return UserTotp.objects.filter(user=user, is_confirmed=True).exists()


def get_or_create_pending_totp(user):
    totp = UserTotp.objects.filter(user=user).first()
    if totp and totp.is_confirmed:
        return totp, decrypt_secret(totp.secret_encrypted)
    if totp is not None:
        secret = decrypt_secret(totp.secret_encrypted)
        if secret:
            return totp, secret
    secret = generate_secret()
    if totp is None:
        totp = UserTotp.objects.create(
            user=user,
            secret_encrypted=encrypt_secret(secret),
            is_confirmed=False,
            backup_codes=[],
            failed_attempts=0,
        )
    else:
        totp.secret_encrypted = encrypt_secret(secret)
        totp.is_confirmed = False
        totp.backup_codes = []
        totp.last_used_timestep = None
        totp.failed_attempts = 0
        totp.confirmed_at = None
        totp.save(update_fields=[
            'secret_encrypted',
            'is_confirmed',
            'backup_codes',
            'last_used_timestep',
            'failed_attempts',
            'confirmed_at',
            'updated_at',
        ])
    return totp, secret


def setup_payload(user, secret):
    account = user.phone or user.email or str(user.pk)
    uri = provisioning_uri(secret, account)
    return {
        'otpauth_uri': uri,
        'secret': secret,
        'qr_code': qr_data_uri(uri),
    }


def make_challenge(user_id, purpose):
    return signing.dumps({
        'uid': user_id,
        'purpose': purpose,
        'nonce': secrets.token_hex(8),
    }, salt=CHALLENGE_SALT)


def load_challenge(token):
    try:
        payload = signing.loads(token, salt=CHALLENGE_SALT, max_age=CHALLENGE_MAX_AGE)
    except signing.BadSignature:
        return None
    if not isinstance(payload, dict) or 'uid' not in payload or 'purpose' not in payload:
        return None
    return payload


def _attempt_cache_key(challenge_token):
    digest = hashlib.sha256(str(challenge_token).encode('utf-8')).hexdigest()
    return f'admin-2fa-fail:{digest}'


def challenge_attempts_exceeded(challenge_token):
    return cache.get(_attempt_cache_key(challenge_token), 0) >= MAX_FAILED_ATTEMPTS


def register_failed_attempt(challenge_token, totp=None):
    key = _attempt_cache_key(challenge_token)
    attempts = cache.get(key, 0) + 1
    cache.set(key, attempts, CHALLENGE_MAX_AGE)
    if totp is not None:
        totp.failed_attempts = (totp.failed_attempts or 0) + 1
        totp.save(update_fields=['failed_attempts', 'updated_at'])
    return attempts >= MAX_FAILED_ATTEMPTS


def clear_failed_attempts(challenge_token, totp=None):
    cache.delete(_attempt_cache_key(challenge_token))
    if totp is not None and totp.failed_attempts:
        totp.failed_attempts = 0
        totp.save(update_fields=['failed_attempts', 'updated_at'])


def match_totp_timestep(totp, code):
    secret = decrypt_secret(totp.secret_encrypted)
    if not secret:
        return None
    normalized = normalize_totp_code(code)
    if len(normalized) != TOTP_DIGITS:
        return None
    engine = totp_for_secret(secret)
    timestep = current_timestep()
    for offset in range(-TOTP_VALID_WINDOW, TOTP_VALID_WINDOW + 1):
        candidate = timestep + offset
        if totp.last_used_timestep is not None and candidate <= totp.last_used_timestep:
            continue
        if engine.at(candidate * TOTP_INTERVAL) == normalized:
            return candidate
    return None


def verify_totp_code(totp, code):
    candidate = match_totp_timestep(totp, code)
    if candidate is None:
        return False
    totp.last_used_timestep = candidate
    totp.save(update_fields=['last_used_timestep', 'updated_at'])
    return True


def consume_backup_code(totp, code):
    normalized = normalize_backup_code(code)
    if len(normalized) < 8:
        return False
    remaining = []
    matched = False
    for hashed in totp.backup_codes or []:
        if not matched and check_password(normalized, hashed):
            matched = True
            continue
        remaining.append(hashed)
    if not matched:
        return False
    totp.backup_codes = remaining
    totp.save(update_fields=['backup_codes', 'updated_at'])
    return True


def confirm_totp_setup(totp, code):
    candidate = match_totp_timestep(totp, code)
    if candidate is None:
        return None
    backup_codes = generate_backup_codes()
    totp.backup_codes = hash_backup_codes(backup_codes)
    totp.is_confirmed = True
    totp.confirmed_at = timezone.now()
    totp.failed_attempts = 0
    totp.last_used_timestep = candidate
    totp.save(update_fields=[
        'backup_codes',
        'is_confirmed',
        'confirmed_at',
        'failed_attempts',
        'last_used_timestep',
        'updated_at',
    ])
    return backup_codes


def verify_second_factor(totp, code):
    if totp is None or not totp.is_confirmed:
        return False
    if verify_totp_code(totp, code):
        return True
    return consume_backup_code(totp, code)


def reset_user_totp(user):
    UserTotp.objects.filter(user=user).delete()
