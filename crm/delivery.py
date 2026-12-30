import logging
import uuid
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from crm.client import BitrixClient, lead_url
from crm.contacts import resolve_contact
from crm.exceptions import BitrixError, ContactConflict
from crm.models import (
    ORIGINATOR_ID,
    STATE_DONE,
    STATE_ERROR,
    STATE_PARTIAL,
    STATE_PENDING,
    CrmDelivery,
)
from crm.payloads import (
    FILE_FIELD,
    build_order_fields,
    build_ticket_fields,
    find_lead_by_origin,
    missing_lead_fields,
    ticket_files,
)
from crm.sources import get_source, origin_id_for
from tickets.phone_fields import clean_text

logger = logging.getLogger(__name__)

RETRY_DELAYS = (
    timedelta(minutes=1),
    timedelta(minutes=5),
    timedelta(minutes=15),
)
MAX_ATTEMPTS = 4


def request_key_from(request):
    raw = ''
    if hasattr(request, 'data'):
        raw = request.data.get('request_key') or ''
    if not raw:
        raw = request.headers.get('Idempotency-Key') or request.META.get('HTTP_IDEMPOTENCY_KEY') or ''
    return clean_text(raw)[:64]


def existing_delivery_for_request(request_key):
    if not request_key:
        return None
    return CrmDelivery.objects.filter(request_key=request_key).first()


def enqueue_delivery(route, source_kind, source_id, request_key='', files_expected=0, product_rows_expected=0):
    origin_id = origin_id_for(route, source_id)
    delivery, created = CrmDelivery.objects.get_or_create(
        originator=ORIGINATOR_ID,
        origin_id=origin_id,
        defaults={
            'route': route,
            'source_kind': source_kind,
            'source_id': source_id,
            'request_key': request_key or None,
            'accepted_at': timezone.now(),
            'updated_at': timezone.now(),
            'state': STATE_PENDING,
            'files_expected': files_expected,
            'product_rows_expected': product_rows_expected,
            'next_action': 'Ожидает отправку в Битрикс24',
        },
    )
    if created:
        transaction.on_commit(lambda: process_delivery(delivery.id, immediate=True))
    return delivery


def delivery_public_dict(delivery):
    if not delivery:
        return None
    return {
        'id': delivery.id,
        'origin_id': delivery.origin_id,
        'route': delivery.route,
        'state': delivery.state,
        'lead_id': delivery.lead_id,
        'lead_url': lead_url(delivery.lead_id),
        'attempts': delivery.attempts,
        'error_code': delivery.error_code,
        'accepted_at': timezone.localtime(delivery.accepted_at).isoformat() if delivery.accepted_at else None,
        'updated_at': timezone.localtime(delivery.updated_at).isoformat() if delivery.updated_at else None,
        'delivered_at': timezone.localtime(delivery.delivered_at).isoformat() if delivery.delivered_at else None,
        'next_action': delivery.next_action,
        'conflict_contact_ids': delivery.conflict_contact_ids or [],
        'contact_id': delivery.contact_id,
    }


def delivery_for(route, source_id):
    return CrmDelivery.objects.filter(
        originator=ORIGINATOR_ID,
        origin_id=origin_id_for(route, source_id),
    ).first()


def _schedule_retry(delivery, error_code):
    attempts = delivery.attempts
    if attempts >= MAX_ATTEMPTS:
        delivery.touch(
            state=STATE_ERROR if not delivery.lead_id else STATE_PARTIAL,
            error_code=error_code,
            next_retry_at=None,
            next_action='Проверить ключ и повторить отправку вручную',
        )
        return
    delay = RETRY_DELAYS[min(attempts - 1, len(RETRY_DELAYS) - 1)]
    delivery.touch(
        state=STATE_PENDING if not delivery.lead_id else STATE_PARTIAL,
        error_code=error_code,
        next_retry_at=timezone.now() + delay,
        next_action=f'Повтор через {int(delay.total_seconds() // 60)} мин.',
    )


def _mark_error(delivery, error_code, next_action, conflict_ids=None):
    fields = {
        'state': STATE_ERROR,
        'error_code': error_code,
        'next_retry_at': None,
        'next_action': next_action,
    }
    if conflict_ids is not None:
        fields['conflict_contact_ids'] = conflict_ids
    if delivery.lead_id and error_code not in ('CONTACT_CONFLICT', 'CONTACT_MULTIPLE'):
        fields['state'] = STATE_PARTIAL
    delivery.touch(**fields)


def _order_items_payload(order):
    items = []
    for item in order.order_items.select_related('product').all():
        product = item.product
        price = getattr(product, 'price', 0) or 0
        discount = getattr(product, 'discount', 0) or 0
        try:
            unit = float(price) * (1 - float(discount) / 100)
        except (TypeError, ValueError):
            unit = 0.0
        items.append({
            'name': getattr(product, 'name', ''),
            'quantity': item.quantity,
            'price': unit,
            'total': unit * item.quantity,
        })
    return items


def _contact_inputs(delivery, source):
    if delivery.source_kind == 'order':
        user = getattr(source, 'user', None)
        return {
            'phone': getattr(user, 'phone', '') if user else '',
            'email': getattr(user, 'email', '') if user else '',
            'name': getattr(source, 'user_name', ''),
        }
    return {
        'phone': getattr(source, 'phone', ''),
        'email': getattr(source, 'email', ''),
        'name': getattr(source, 'user_name', ''),
    }


def process_delivery(delivery_id, immediate=False, manual=False):
    try:
        delivery = CrmDelivery.objects.get(pk=delivery_id)
    except CrmDelivery.DoesNotExist:
        return None

    if delivery.state == STATE_DONE:
        return delivery
    if delivery.state == STATE_ERROR and delivery.error_code in ('CONTACT_CONFLICT', 'CONTACT_MULTIPLE') and not delivery.contact_id:
        return delivery
    if not immediate and not manual and delivery.next_retry_at and delivery.next_retry_at > timezone.now():
        return delivery

    source = get_source(delivery.source_kind, delivery.source_id)
    if source is None:
        _mark_error(delivery, 'SOURCE_MISSING', 'Запись на сайте не найдена')
        return delivery

    client = BitrixClient()
    delivery.attempts += 1
    delivery.save(update_fields=['attempts'])

    try:
        existing = find_lead_by_origin(delivery.origin_id, client=client)
    except BitrixError as exc:
        if exc.unclear:
            _mark_error(delivery, 'LEAD_LOOKUP_UNCLEAR', 'Результат поиска лида неясен, отправка остановлена')
            return delivery
        if exc.retryable:
            _schedule_retry(delivery, exc.code)
            return delivery
        _mark_error(delivery, exc.code, 'Ошибка прав или полей, нужен разбор')
        return delivery

    try:
        contact_id = resolve_contact(
            selected_id=delivery.contact_id,
            client=client,
            **_contact_inputs(delivery, source),
        )
    except ContactConflict as exc:
        _mark_error(
            delivery,
            exc.reason,
            'Выбрать контакт вручную и продолжить с тем же ключом',
            conflict_ids=exc.contact_ids,
        )
        return delivery
    except BitrixError as exc:
        if exc.retryable:
            _schedule_retry(delivery, exc.code)
            return delivery
        _mark_error(delivery, exc.code, 'Ошибка прав или полей, нужен разбор')
        return delivery

    if contact_id:
        delivery.contact_id = contact_id
        delivery.save(update_fields=['contact_id'])

    product_rows = []
    files_count = 0
    if delivery.source_kind == 'order':
        items = _order_items_payload(source)
        fields, product_rows = build_order_fields(
            source, items, delivery.origin_id, contact_id=contact_id,
        )
        delivery.product_rows_expected = len(product_rows)
    else:
        fields, files_count = build_ticket_fields(
            source, delivery.route, delivery.origin_id, contact_id=contact_id,
        )
        delivery.files_expected = files_count
    delivery.save(update_fields=['product_rows_expected', 'files_expected'])

    lead_id = delivery.lead_id
    if existing:
        lead_id = int(existing.get('ID'))
        delivery.lead_id = lead_id
        delivery.save(update_fields=['lead_id'])
        full = client.call('crm.lead.get', {'id': lead_id}).get('result') or existing
        updates = missing_lead_fields(full, fields)
        updates.pop('PRODUCT_ROWS', None)
        if updates:
            try:
                client.call('crm.lead.update', {'id': lead_id, 'fields': updates})
            except BitrixError as exc:
                if FILE_FIELD in updates and exc.code == 'BITRIX_FIELD':
                    delivery.touch(
                        state=STATE_PARTIAL,
                        error_code='FILE_PENDING',
                        next_action='Дослать файлы в тот же лид',
                    )
                    return delivery
                if exc.retryable:
                    _schedule_retry(delivery, exc.code)
                    return delivery
                _mark_error(delivery, exc.code, 'Ошибка прав или полей, нужен разбор')
                return delivery
    else:
        try:
            created = client.call('crm.lead.add', {
                'fields': fields,
                'params': {'REGISTER_SONET_EVENT': 'Y'},
            })
        except BitrixError as exc:
            if exc.unclear:
                try:
                    recovered = find_lead_by_origin(delivery.origin_id, client=client)
                except BitrixError:
                    _mark_error(delivery, 'LEAD_LOOKUP_UNCLEAR', 'Результат создания лида неясен, отправка остановлена')
                    return delivery
                if recovered:
                    lead_id = int(recovered.get('ID'))
                else:
                    _schedule_retry(delivery, exc.code)
                    return delivery
            elif FILE_FIELD in fields:
                fields_without_files = dict(fields)
                fields_without_files.pop(FILE_FIELD, None)
                try:
                    created = client.call('crm.lead.add', {
                        'fields': fields_without_files,
                        'params': {'REGISTER_SONET_EVENT': 'Y'},
                    })
                    lead_id = created.get('result')
                    delivery.lead_id = int(lead_id) if lead_id else None
                    delivery.touch(
                        state=STATE_PARTIAL,
                        error_code='FILE_PENDING',
                        next_action='Дослать файлы в тот же лид',
                    )
                    return delivery
                except BitrixError as nested:
                    if nested.retryable:
                        _schedule_retry(delivery, nested.code)
                        return delivery
                    _mark_error(delivery, nested.code, 'Ошибка прав или полей, нужен разбор')
                    return delivery
            elif exc.retryable:
                _schedule_retry(delivery, exc.code)
                return delivery
            else:
                _mark_error(delivery, exc.code, 'Ошибка прав или полей, нужен разбор')
                return delivery
        else:
            lead_id = created.get('result')

        if not lead_id:
            _schedule_retry(delivery, 'LEAD_ID_MISSING')
            return delivery
        delivery.lead_id = int(lead_id)
        delivery.save(update_fields=['lead_id'])

    if product_rows:
        try:
            client.call('crm.lead.productrows.set', {
                'id': delivery.lead_id,
                'rows': product_rows,
            })
            delivery.product_rows_delivered = len(product_rows)
            delivery.save(update_fields=['product_rows_delivered'])
        except BitrixError:
            delivery.touch(
                state=STATE_PARTIAL,
                error_code='PRODUCT_ROWS_PENDING',
                next_action='Дослать товарные строки в тот же лид',
            )
            return delivery

    if files_count:
        try:
            current = client.call('crm.lead.get', {'id': delivery.lead_id}).get('result') or {}
            if not current.get(FILE_FIELD):
                encoded = fields.get(FILE_FIELD)
                if encoded:
                    client.call('crm.lead.update', {
                        'id': delivery.lead_id,
                        'fields': {FILE_FIELD: encoded},
                    })
            delivery.files_delivered = files_count
            delivery.save(update_fields=['files_delivered'])
        except BitrixError:
            delivery.touch(
                state=STATE_PARTIAL,
                error_code='FILE_PENDING',
                next_action='Дослать файлы в тот же лид',
            )
            return delivery

    if not contact_id and (_contact_inputs(delivery, source)['phone'] or _contact_inputs(delivery, source)['email']):
        delivery.touch(
            state=STATE_PARTIAL,
            error_code='CONTACT_PENDING',
            next_action='Повторить привязку контакта',
        )
        return delivery

    delivery.touch(
        state=STATE_DONE,
        error_code=None,
        delivered_at=timezone.now(),
        next_retry_at=None,
        next_action='',
        files_delivered=delivery.files_expected,
        product_rows_delivered=delivery.product_rows_expected,
        conflict_contact_ids=[],
    )
    return delivery


def process_due_deliveries(limit=50):
    now = timezone.now()
    qs = CrmDelivery.objects.filter(state__in=[STATE_PENDING, STATE_PARTIAL]).order_by('updated_at')
    processed = 0
    for delivery in qs[:limit]:
        if delivery.next_retry_at and delivery.next_retry_at > now:
            continue
        process_delivery(delivery.id)
        processed += 1
    return processed


def retry_delivery(delivery, selected_contact_id=None):
    client = BitrixClient()
    found = find_lead_by_origin(delivery.origin_id, client=client)
    if found:
        delivery.lead_id = int(found.get('ID'))
        delivery.save(update_fields=['lead_id'])
    if selected_contact_id:
        delivery.contact_id = int(selected_contact_id)
        delivery.conflict_contact_ids = []
        delivery.save(update_fields=['contact_id', 'conflict_contact_ids'])
    delivery.state = STATE_PENDING if not delivery.lead_id else STATE_PARTIAL
    delivery.next_retry_at = None
    delivery.error_code = None
    delivery.next_action = 'Повтор после проверки ключа'
    delivery.updated_at = timezone.now()
    delivery.save()
    return process_delivery(delivery.id, manual=True)


def new_request_key():
    return uuid.uuid4().hex
