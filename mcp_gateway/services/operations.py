from django.db import transaction
from django.utils import timezone

from mcp_gateway.audit import write_audit
from mcp_gateway.exceptions import MCPError
from mcp_gateway.models import MCPPendingOperation
from mcp_gateway.policy import clear_policy_cache, require_tool
from mcp_gateway.services.articles import apply_article_delete
from mcp_gateway.services.categories import apply_category_delete
from mcp_gateway.services.characteristics import apply_kind_delete, apply_unit_delete
from mcp_gateway.services.common import lock_pending, mark_expired_if_needed, operation_for_connection
from mcp_gateway.services.media import apply_media_delete
from mcp_gateway.services.products import apply_product_delete, apply_product_update

_APPLY = {
    'products_prepare_update': apply_product_update,
    'products_prepare_delete': apply_product_delete,
    'categories_prepare_delete': apply_category_delete,
    'articles_prepare_delete': apply_article_delete,
    'media_prepare_delete': apply_media_delete,
    'characteristics_kinds_prepare_delete': apply_kind_delete,
    'characteristics_units_prepare_delete': apply_unit_delete,
}


def get_operation(connection, operation_id, client_label=''):
    operation = mark_expired_if_needed(operation_for_connection(connection, operation_id))
    return {
        'ok': True,
        'operation': {
            'id': operation.id,
            'tool_name': operation.tool_name,
            'entity': operation.entity,
            'status': operation.status,
            'expires_at': operation.expires_at.isoformat(),
            'preview': operation.preview,
            'result': operation.result,
        },
    }


def cancel_operation(connection, operation_id, client_label=''):
    operation = mark_expired_if_needed(operation_for_connection(connection, operation_id))
    if operation.status != MCPPendingOperation.STATUS_PENDING:
        raise MCPError(f'Операцию нельзя отменить, статус: {operation.status}')
    operation.status = MCPPendingOperation.STATUS_CANCELLED
    operation.save(update_fields=['status'])
    write_audit(
        connection=connection,
        tool_name='operations_cancel',
        entity=operation.entity,
        object_id=operation.id,
        operation='cancel',
        result='ok',
        client_label=client_label,
    )
    return {'ok': True, 'status': operation.status}


@transaction.atomic
def apply_operation(connection, operation_id, client_label=''):
    clear_policy_cache(connection)
    operation = lock_pending(connection, operation_id)
    handler = _APPLY.get(operation.tool_name)
    if handler is None:
        raise MCPError('Этот тип операции нельзя применить')
    source_tool = operation.tool_name
    require_tool(connection, source_tool)
    result = handler(connection, operation.payload, client_label=client_label)
    operation.status = MCPPendingOperation.STATUS_APPLIED
    operation.applied_at = timezone.now()
    operation.result = result
    operation.save(update_fields=['status', 'applied_at', 'result'])
    write_audit(
        connection=connection,
        tool_name='operations_apply',
        entity=operation.entity,
        object_id=operation.id,
        operation='apply',
        changes={'status': result.get('status'), 'tool': source_tool},
        result=result.get('status') or 'ok',
        client_label=client_label,
    )
    return {'ok': True, 'operation_id': operation.id, 'result': result}
