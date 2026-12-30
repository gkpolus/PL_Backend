"""Effective MCP permissions.

Role grants are a ceiling. Connection grants never expand that ceiling:
when both exist for an entity, the allow-set is their intersection.
A field deny on the role or the connection wins over any allow.
Update and create change a field only when that field is explicitly allowed,
except identity fields on create (article, slug) and entities that do not
use a field allow-list (media).
"""

from mcp_gateway.exceptions import MCPDenied
from mcp_gateway.registry import entity_spec, tool_spec

ACTION_DENY_FIELD = '*'
FIELD_ACTIONS = ('read', 'create', 'update')


def _policy(connection):
    cached = getattr(connection, '_mcp_policy', None)
    if cached is not None:
        return cached
    role_grants = []
    role_rules = []
    if connection.role_id:
        role_grants = list(connection.role.grants.all())
        role_rules = list(connection.role.field_rules.all())
    cached = {
        'role_grants': role_grants,
        'role_rules': role_rules,
        'conn_grants': list(connection.grants.all()),
        'conn_rules': list(connection.field_rules.all()),
        'tools': {row.tool_name: row.enabled for row in connection.tool_overrides.all()},
    }
    connection._mcp_policy = cached
    return cached


def clear_policy_cache(connection):
    if hasattr(connection, '_mcp_policy'):
        delattr(connection, '_mcp_policy')


def allowed_actions(connection, entity):
    policy = _policy(connection)
    role_actions = {row.action for row in policy['role_grants'] if row.entity == entity}
    conn_actions = {row.action for row in policy['conn_grants'] if row.entity == entity}
    if connection.role_id and conn_actions:
        actions = role_actions & conn_actions
    elif connection.role_id:
        actions = set(role_actions)
    else:
        actions = set(conn_actions)
    for action in list(actions):
        if _action_denied(policy, entity, action):
            actions.discard(action)
    return actions


def _action_denied(policy, entity, action):
    for row in policy['role_rules'] + policy['conn_rules']:
        if row.entity == entity and row.action == action and row.field == ACTION_DENY_FIELD and row.effect == 'deny':
            return True
    return False


def _matching(rules, entity, action, field):
    return [row for row in rules if row.entity == entity and row.action == action and row.field == field]


def _has_any_field_policy(rules, entity, action):
    return any(row.entity == entity and row.action == action and row.field != ACTION_DENY_FIELD for row in rules)


def field_allowed(connection, entity, action, field):
    if action not in allowed_actions(connection, entity):
        return False
    spec = entity_spec(entity)
    if action == 'publish':
        return field == spec.get('publish_field')
    if action == 'delete':
        return False
    if action == 'read' and field not in spec['read_fields']:
        return False
    if action in ('create', 'update'):
        known = set(spec['write_fields']) | set(spec.get('create_identity_fields') or [])
        if field not in known:
            return False
    policy = _policy(connection)
    if any(row.effect == 'deny' for row in _matching(policy['role_rules'], entity, action, field)):
        return False
    if any(row.effect == 'deny' for row in _matching(policy['conn_rules'], entity, action, field)):
        return False

    if action == 'create' and field in (spec.get('create_identity_fields') or []):
        return True

    conn_has = _has_any_field_policy(policy['conn_rules'], entity, action)
    role_has = _has_any_field_policy(policy['role_rules'], entity, action) if connection.role_id else False
    role_allow = any(row.effect == 'allow' for row in _matching(policy['role_rules'], entity, action, field))
    conn_allow = any(row.effect == 'allow' for row in _matching(policy['conn_rules'], entity, action, field))
    default_allow = action == 'read' or not spec.get('write_requires_field_allow', True)

    if connection.role_id:
        if not default_allow:
            if not role_allow:
                return False
            if conn_has and not conn_allow:
                return False
            return True
        if role_has and not role_allow:
            return False
        if conn_has and not conn_allow:
            return False
        return True

    if not default_allow:
        return conn_allow
    if conn_has and not conn_allow:
        return False
    return True


def readable_fields(connection, entity):
    spec = entity_spec(entity)
    return [field for field in spec['read_fields'] if field_allowed(connection, entity, 'read', field)]


def require_action(connection, entity, action):
    if action not in allowed_actions(connection, entity):
        raise MCPDenied(f'Действие {action} для «{entity}» не разрешено этому подключению')


def require_fields(connection, entity, action, fields):
    require_action(connection, entity, action)
    denied = [field for field in fields if not field_allowed(connection, entity, action, field)]
    if denied:
        raise MCPDenied('Поля закрыты для этого подключения: ' + ', '.join(denied))


def tool_enabled(connection, tool_name):
    policy = _policy(connection)
    if tool_name not in policy['tools']:
        return True
    return bool(policy['tools'][tool_name])


def require_tool(connection, tool_name):
    spec = tool_spec(tool_name)
    if spec is None:
        raise MCPDenied('Неизвестный инструмент')
    if not tool_enabled(connection, tool_name):
        raise MCPDenied(f'Инструмент {tool_name} выключен для этого подключения')
    if spec['entity'] and spec['action']:
        require_action(connection, spec['entity'], spec['action'])
    return spec
