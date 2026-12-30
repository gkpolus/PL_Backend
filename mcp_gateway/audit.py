from mcp_gateway.models import MCPAuditLog

_SECRET_KEYS = {
    'token', 'password', 'secret', 'authorization', 'access', 'refresh',
    'token_hash', 'access_token', 'refresh_token',
}


def scrub(value):
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if str(key).lower() in _SECRET_KEYS:
                cleaned[key] = '***'
            else:
                cleaned[key] = scrub(item)
        return cleaned
    if isinstance(value, list):
        return [scrub(item) for item in value]
    if isinstance(value, str) and value.startswith('mcp_'):
        return '***'
    return value


def write_audit(
    *,
    connection,
    tool_name='',
    entity='',
    object_id='',
    operation='',
    changes=None,
    result,
    error='',
    client_label='',
):
    return MCPAuditLog.objects.create(
        user_id=connection.user_id if connection is not None else None,
        connection=connection,
        tool_name=tool_name[:80],
        entity=(entity or '')[:64],
        object_id=str(object_id or '')[:64],
        operation=(operation or '')[:32],
        changes=scrub(changes) if changes is not None else None,
        result=result,
        error=(error or '')[:4000],
        client_label=(client_label or '')[:240],
    )
