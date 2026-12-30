import os
from urllib.parse import parse_qs, urlparse

from django.utils import timezone

from crm.client import BitrixClient
from crm.files import encode_stored_file
from crm.models import ORIGINATOR_ID
from tickets.phone_fields import clean_text, normalize_phone

ALLOWED_UTM = (
    'utm_source',
    'utm_medium',
    'utm_campaign',
    'utm_content',
    'utm_term',
)
FILE_FIELD = 'UF_CRM_1772005054129'
CALC_TITLE_PREFIX = 'Калькулятор: '
CALC_FILE_PREFIX = 'polnyj-raschet'
# Поле COMMENTS в Битрикс24 ограничено 64 КБ, кириллица занимает два байта на символ.
COMMENT_LIMIT = 20000


def isoformat(value):
    if not value:
        return None
    if timezone.is_naive(value):
        value = timezone.make_aware(value, timezone.get_current_timezone())
    return timezone.localtime(value).isoformat()


def extract_utm(page):
    query = parse_qs(urlparse(page or '').query)
    result = {}
    mapping = {
        'utm_source': 'UTM_SOURCE',
        'utm_medium': 'UTM_MEDIUM',
        'utm_campaign': 'UTM_CAMPAIGN',
        'utm_content': 'UTM_CONTENT',
        'utm_term': 'UTM_TERM',
    }
    for key in ALLOWED_UTM:
        values = query.get(key) or []
        if values and clean_text(values[0]):
            result[mapping[key]] = clean_text(values[0])
    return result


def _phone_field(phone):
    digits = normalize_phone(phone) if clean_text(phone) else ''
    if not digits:
        return None
    return [{'VALUE': digits, 'VALUE_TYPE': 'MOBILE'}]


def _email_field(email):
    value = clean_text(email)
    if not value:
        return None
    return [{'VALUE': value, 'VALUE_TYPE': 'WORK'}]


def ticket_files(ticket):
    related = getattr(ticket, 'files', None)
    if related is None:
        return []
    return list(related.all())


def _shorten_calculation(text, ticket_name, ticket):
    if len(text) <= COMMENT_LIMIT or not ticket_name.startswith(CALC_TITLE_PREFIX):
        return text
    for stored in ticket_files(ticket):
        filename = os.path.basename(stored.file.name or '')
        if filename.startswith(CALC_FILE_PREFIX):
            head = text[:COMMENT_LIMIT].rsplit('\n', 1)[0]
            return f'{head}\n…\nПолный расчёт во вложении: {filename}'
    return text


def build_ticket_fields(ticket, route, origin_id, contact_id=None):
    ticket_name = clean_text(getattr(ticket, 'ticket_name', '')) or route
    title = f'{ticket_name} №{ticket.id}'
    accepted = isoformat(getattr(ticket, 'creation_date', None) or timezone.now())
    channel = clean_text(getattr(ticket, 'communication_method', ''))
    page = clean_text(getattr(ticket, 'page', ''))
    text = clean_text(getattr(ticket, 'text', ''))
    address = clean_text(getattr(ticket, 'user_address', ''))
    inn = clean_text(getattr(ticket, 'inn', ''))
    name = clean_text(getattr(ticket, 'user_name', ''))

    text = _shorten_calculation(text, ticket_name, ticket)

    comment_lines = []
    if text:
        comment_lines.append(text)
    if address:
        comment_lines.append(f'Адрес: {address}')
    if inn:
        comment_lines.append(f'ИНН: {inn}')
    if channel:
        comment_lines.append(f'Канал связи: {channel}')

    source_parts = [
        f'Форма: {ticket_name}',
        f'Код: {route}',
    ]
    if channel:
        source_parts.append(f'Канал: {channel}')
    if page:
        source_parts.append(f'Путь: {page}')
    if accepted:
        source_parts.append(f'Время: {accepted}')

    fields = {
        'TITLE': title,
        'STATUS_ID': 'NEW',
        'SOURCE_ID': 'WEB',
        'ORIGINATOR_ID': ORIGINATOR_ID,
        'ORIGIN_ID': origin_id,
        'COMMENTS': '\n'.join(comment_lines),
        'SOURCE_DESCRIPTION': '; '.join(source_parts),
    }
    if name:
        fields['NAME'] = name
    phone = _phone_field(getattr(ticket, 'phone', ''))
    email = _email_field(getattr(ticket, 'email', ''))
    if phone:
        fields['PHONE'] = phone
    if email:
        fields['EMAIL'] = email
    if contact_id:
        fields['CONTACT_ID'] = int(contact_id)
    fields.update(extract_utm(page))

    encoded_files = [encode_stored_file(item) for item in ticket_files(ticket)]
    if encoded_files:
        fields[FILE_FIELD] = encoded_files
    return fields, len(encoded_files)


def build_order_fields(order, items, origin_id, contact_id=None):
    user = getattr(order, 'user', None)
    user_name = clean_text(getattr(order, 'user_name', ''))
    user_email = clean_text(getattr(user, 'email', '') if user else '')
    user_phone = clean_text(getattr(user, 'phone', '') if user else '')
    city = ''
    if getattr(order, 'delivery_city', None):
        city = clean_text(getattr(order.delivery_city, 'name', order.delivery_city))
    address = clean_text(getattr(order, 'delivery_address', ''))
    delivery_method = clean_text(getattr(order, 'delivery_method', ''))
    payment_method = clean_text(getattr(order, 'payment_method_text', '') or getattr(order, 'payment_method', ''))
    comment = clean_text(getattr(order, 'order_comment', ''))
    summa = getattr(order, 'pay_price', 0) or 0
    try:
        summa_val = float(str(summa).replace(' ', '').replace(',', '.'))
    except (TypeError, ValueError):
        summa_val = 0.0

    item_lines = []
    product_rows = []
    for item in items:
        name = item.get('name', '')
        qty = item.get('quantity', 1)
        total = item.get('total', 0)
        price = item.get('price', 0)
        item_lines.append(f'{name} — {qty} шт. на {total} ₽')
        if name:
            try:
                qty_val = float(qty) or 1.0
            except (TypeError, ValueError):
                qty_val = 1.0
            try:
                price_val = float(price) if price not in (None, '') else 0.0
            except (TypeError, ValueError):
                price_val = 0.0
            product_rows.append({
                'PRODUCT_NAME': name,
                'PRICE': price_val,
                'QUANTITY': qty_val,
            })

    comments = '\n'.join([
        f'Заказ №{order.id}',
        f'Клиент: {user_name}' if user_name else '',
        f'Телефон: {user_phone}' if user_phone else '',
        f'Email: {user_email}' if user_email else '',
        f'Сумма: {summa} ₽',
        f'Город: {city}' if city else '',
        f'Адрес: {address}' if address else '',
        f'Способ доставки: {delivery_method}' if delivery_method else '',
        f'Способ оплаты: {payment_method}' if payment_method else '',
        f'Комментарий клиента: {comment}' if comment else '',
        'Состав заказа:',
        '\n'.join(item_lines),
    ]).strip()

    fields = {
        'TITLE': f'Заказ №{order.id} на {summa} ₽',
        'STATUS_ID': 'NEW',
        'SOURCE_ID': 'WEB',
        'ORIGINATOR_ID': ORIGINATOR_ID,
        'ORIGIN_ID': origin_id,
        'OPPORTUNITY': summa_val,
        'CURRENCY_ID': 'RUB',
        'COMMENTS': comments,
        'SOURCE_DESCRIPTION': f'Форма: заказ; Код: order; Время: {isoformat(order.order_date)}',
        'UF_CRM_1751643335415': address,
        'UF_CRM_1751643318677': payment_method,
        'UF_CRM_1773224427171': delivery_method,
    }
    if user_name:
        parts = [part for part in user_name.split(' ') if part]
        if len(parts) >= 2:
            fields['LAST_NAME'] = parts[0]
            fields['NAME'] = parts[1]
            if len(parts) > 2:
                fields['SECOND_NAME'] = ' '.join(parts[2:])
        else:
            fields['NAME'] = user_name
    phone = _phone_field(user_phone)
    email = _email_field(user_email)
    if phone:
        fields['PHONE'] = phone
    if email:
        fields['EMAIL'] = email
    if address:
        fields['ADDRESS'] = address
    if city:
        fields['ADDRESS_CITY'] = city
    if contact_id:
        fields['CONTACT_ID'] = int(contact_id)
    if product_rows:
        fields['PRODUCT_ROWS'] = product_rows
    return fields, product_rows


def find_lead_by_origin(origin_id, client=None):
    client = client or BitrixClient()
    data = client.call('crm.lead.list', {
        'filter': {
            'ORIGINATOR_ID': ORIGINATOR_ID,
            'ORIGIN_ID': origin_id,
        },
        'select': ['ID', 'CONTACT_ID', 'TITLE', FILE_FIELD, 'ORIGIN_ID'],
    })
    rows = data.get('result') or []
    if not rows:
        return None
    return rows[0]


def missing_lead_fields(existing, desired):
    if not existing:
        return desired
    updates = {}
    for key, value in desired.items():
        if key in ('ORIGINATOR_ID', 'ORIGIN_ID', 'STATUS_ID'):
            continue
        current = existing.get(key)
        if current in (None, '', [], {}):
            updates[key] = value
    return updates
