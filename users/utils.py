# import requests


# def send_sms(phone, text, sender='INFORM', apikey='NVX4N1UJWZ4B7H6QMC8RB6610L986U54OFW95CS6HOTJ71T5BUG81MFMN5H94SAJ'):
# def send_sms(phone, text, sender='INFORM', apikey='	M8T30FC79626Y445MORD5248W60GK8OS1AX48W23VK385Q2A2517Z7F01DPF8YTD'):
#     print(f"Отправка SMS на номер: {phone}")
#     print(f"Текст сообщения: {text}")
#     print(f"Имя отправителя: {sender}")
#     print(f"API ключ: {apikey}")
#     url = f"http://smspilot.ru/api.php?send={text}&to={phone}&from={sender}&apikey={apikey}&format=json"
#     print(f"URL для запроса: {url}")
#     response = requests.get(url)
#     print(f"Статус код ответа: {response.status_code}")
#
#     try:
#         result = response.json()
#         print(f"Ответ от API: {result}")
#
#         if 'error' in result:
#             error_description = result['error'].get('description_ru', 'Неизвестная ошибка')
#             raise Exception(f"Ошибка: {error_description}")
#     except ValueError as e:
#         print("Ошибка при парсинге JSON:", e)
#         raise Exception("Не удалось получить ответ от API")
#     return result



import requests

SMSPILOT_APIKEY = 'M8T30FC79626Y445MORD5248W60GK8OS1AX48W23VK385Q2A2517Z7F01DPF8YTD'
SMSPILOT_API_URL = "http://smspilot.ru/api.php"


def _send_smspilot_request(phone, text, sender, apikey=SMSPILOT_APIKEY):
    print(f"Отправка через SMSPilot на номер: {phone}")
    params = {
        "send": text,
        "to": phone,
        "from": sender,
        "apikey": apikey.strip(),
        "format": "json"
    }

    response = requests.get(SMSPILOT_API_URL, params=params)
    print(f"Статус код ответа: {response.status_code}")
    print(f"Тело ответа: {response.text!r}")  # добавь !r — покажет пустоту

    if not response.text.strip():
        print("⚠️ Пустой ответ от SMS API — вероятно, сообщение отправлено, но без JSON-ответа.")
        return {"status": "unknown", "message": "Пустой ответ от API"}

    try:
        result = response.json()
        print(f"Ответ от API: {result}")
        if 'error' in result:
            raise Exception(result['error'].get('description_ru', 'Неизвестная ошибка'))
        return result
    except Exception as e:
        print("Ошибка при обработке JSON:", e)
        return {"status": "error", "message": str(e)}


def send_sms(phone, text, sender='INFORM', apikey=SMSPILOT_APIKEY):
    return _send_smspilot_request(phone, text, sender, apikey)


def send_flashcall(phone, code, apikey=SMSPILOT_APIKEY):
    code = str(code).strip()
    if not code.isdigit() or len(code) != 4:
        raise ValueError("FLASHCALL нужен 4-значный код")
    return _send_smspilot_request(phone, code, 'FLASHCALL', apikey)


def check_smspilot_status(server_id, apikey=SMSPILOT_APIKEY):
    params = {
        "check": server_id,
        "apikey": apikey.strip(),
        "format": "json"
    }

    response = requests.get(SMSPILOT_API_URL, params=params)
    print(f"Проверка статуса SMSPilot {server_id}: {response.status_code}")
    print(f"Тело ответа статуса: {response.text!r}")

    if not response.text.strip():
        return {"status": "unknown", "message": "Пустой ответ от API"}

    try:
        result = response.json()
        print(f"Ответ статуса SMSPilot: {result}")
        if 'error' in result:
            raise Exception(result['error'].get('description_ru', 'Неизвестная ошибка'))
        return result
    except Exception as e:
        print("Ошибка при проверке статуса SMSPilot:", e)
        return {"status": "error", "message": str(e)}


from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

CODE_EXPIRY_MINUTES = 10
CODE_EXPIRY = timedelta(minutes=CODE_EXPIRY_MINUTES)


def code_is_expired(code_instance):
    created_at = getattr(code_instance, 'created_at', None)
    if not created_at:
        return False
    return timezone.now() - created_at > CODE_EXPIRY


def send_verification_email(email, verification_code):
    subject = 'Код входа — GK POLUS'
    message = (
        f'Ваш код для входа: {verification_code}\n\n'
        f'Код действует {CODE_EXPIRY_MINUTES} минут.\n'
        f'Если вы не запрашивали код, просто проигнорируйте это письмо.'
    )
    html_message = (
        '<div style="font-family:Arial,sans-serif;max-width:480px;">'
        '<h2 style="color:#CE2E41;">GK POLUS</h2>'
        f'<p>Ваш код для входа:</p>'
        f'<p style="font-size:28px;font-weight:700;letter-spacing:4px;">{verification_code}</p>'
        f'<p style="color:#666;">Код действует {CODE_EXPIRY_MINUTES} минут.</p>'
        '<p style="color:#999;font-size:12px;">Если вы не запрашивали код, проигнорируйте это письмо.</p>'
        '</div>'
    )
    send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [email],
        fail_silently=False,
        html_message=html_message,
    )