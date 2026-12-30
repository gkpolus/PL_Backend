import hashlib
import json
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from mcp_gateway.audit import write_audit
from mcp_gateway.exceptions import MCPError, MCPLimitError
from mcp_gateway.models import MCPPendingOperation

PREVIEW_TTL = timedelta(minutes=30)
MAX_TEXT = 200_000


def canonical(payload):
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':'), default=str)


def payload_hash(payload):
    return hashlib.sha256(canonical(payload).encode('utf-8')).hexdigest()


def clamp_page_size(connection, page_size):
    try:
        size = int(page_size or 20)
    except (TypeError, ValueError):
        size = 20
    if size < 1:
        size = 1
    ceiling = min(int(connection.max_objects or 50), 100)
    return min(size, ceiling)


def ensure_object_limit(connection, count):
    if count > int(connection.max_objects or 50):
        raise MCPLimitError(
            f'Слишком много объектов: {count}. Лимит подключения: {connection.max_objects}'
        )


def clip_text(value, field):
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        raw = json.dumps(value, ensure_ascii=False)
        if len(raw) > MAX_TEXT:
            raise MCPError(f'Поле {field} слишком большое')
        return value
    text = str(value)
    if len(text) > MAX_TEXT:
        raise MCPError(f'Поле {field} слишком большое')
    return text


def json_safe(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if hasattr(value, 'isoformat'):
        return value.isoformat()
    return str(value)


def values_equal(left, right):
    return json_safe(left) == json_safe(right)


def prepare_operation(connection, tool_name, entity, payload, preview, client_label=''):
    items = payload.get('items') or []
    ensure_object_limit(connection, len(items) or 1)
    digest = payload_hash(payload)
    operation = MCPPendingOperation.objects.create(
        connection=connection,
        user_id=connection.user_id,
        tool_name=tool_name,
        entity=entity,
        payload=payload,
        payload_hash=digest,
        preview=preview,
        expires_at=timezone.now() + PREVIEW_TTL,
    )
    write_audit(
        connection=connection,
        tool_name=tool_name,
        entity=entity,
        object_id=str(operation.id),
        operation='prepare',
        changes={'count': len(items)},
        result='ok',
        client_label=client_label,
    )
    return {
        'ok': True,
        'operation_id': operation.id,
        'expires_at': operation.expires_at.isoformat(),
        'preview': preview,
    }


def operation_for_connection(connection, operation_id):
    try:
        operation = MCPPendingOperation.objects.get(pk=int(operation_id), connection=connection)
    except (MCPPendingOperation.DoesNotExist, TypeError, ValueError):
        raise MCPError('Операция не найдена для этого подключения')
    return operation


def mark_expired_if_needed(operation):
    if operation.status == MCPPendingOperation.STATUS_PENDING and operation.expires_at <= timezone.now():
        operation.status = MCPPendingOperation.STATUS_EXPIRED
        operation.save(update_fields=['status'])
    return operation


@transaction.atomic
def lock_pending(connection, operation_id):
    operation = (
        MCPPendingOperation.objects
        .select_for_update()
        .filter(pk=int(operation_id), connection=connection)
        .first()
    )
    if operation is None:
        raise MCPError('Операция не найдена для этого подключения')
    mark_expired_if_needed(operation)
    if operation.status != MCPPendingOperation.STATUS_PENDING:
        raise MCPError(f'Операцию нельзя выполнить повторно, статус: {operation.status}')
    if payload_hash(operation.payload) != operation.payload_hash:
        raise MCPError('Набор изменений повреждён')
    return operation
