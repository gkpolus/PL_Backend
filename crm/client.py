import logging
import os

import requests

from crm.exceptions import BitrixError

logger = logging.getLogger(__name__)

# Пока секрет не вынесен на сервер, сохраняем действующий вебхук заказов.
_FALLBACK_WEBHOOK = 'https://gk-polus.bitrix24.ru/rest/125/mccdfdj9p0rpsprq/'

PERMISSION_ERRORS = {
    'ACCESS_DENIED',
    'NO_AUTH_FOUND',
    'WRONG_AUTH_TYPE',
    'INVALID_CREDENTIALS',
    'insufficient_scope',
    'user_access_error',
}
FIELD_ERRORS = {
    'ERROR_CORE',
    'INVALID_ARG_VALUE',
}


def webhook_base():
    base = (os.getenv('BITRIX_WEBHOOK_BASE') or _FALLBACK_WEBHOOK).strip()
    if not base.endswith('/'):
        base += '/'
    return base


def portal_origin():
    base = webhook_base()
    marker = '/rest/'
    if marker in base:
        return base.split(marker, 1)[0]
    return 'https://gk-polus.bitrix24.ru'


def lead_url(lead_id):
    if not lead_id:
        return None
    return f'{portal_origin()}/crm/lead/details/{int(lead_id)}/'


class BitrixClient:
    def __init__(self, timeout=15):
        self.timeout = timeout
        self.base = webhook_base()

    def call(self, method, payload=None):
        url = self.base + method + '.json'
        try:
            response = requests.post(url, json=payload or {}, timeout=self.timeout)
        except requests.Timeout as exc:
            raise BitrixError('BITRIX_TIMEOUT', retryable=True, unclear=True) from exc
        except requests.RequestException as exc:
            raise BitrixError('BITRIX_UNAVAILABLE', retryable=True, unclear=True) from exc

        if response.status_code in (401, 403):
            raise BitrixError('BITRIX_PERMISSION')
        if response.status_code >= 500:
            raise BitrixError('BITRIX_UNAVAILABLE', retryable=True, unclear=True)
        if response.status_code >= 400:
            raise BitrixError('BITRIX_HTTP', retryable=True, unclear=True)

        try:
            data = response.json()
        except ValueError as exc:
            raise BitrixError('BITRIX_BAD_RESPONSE', retryable=True, unclear=True) from exc

        error = data.get('error')
        if error:
            error_text = str(error)
            description = str(data.get('error_description') or '')
            if error_text in PERMISSION_ERRORS or 'access' in description.lower():
                raise BitrixError('BITRIX_PERMISSION')
            if error_text in FIELD_ERRORS or 'field' in description.lower():
                raise BitrixError('BITRIX_FIELD')
            raise BitrixError('BITRIX_ERROR', retryable=True)
        return data
