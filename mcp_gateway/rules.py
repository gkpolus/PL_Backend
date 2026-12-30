from django.db import transaction

from mcp_gateway.models import MCPFieldRule, MCPGrant
from mcp_gateway.policy import clear_policy_cache
from mcp_gateway.registry import ACTIONS, ENTITIES

_FIELD_ACTIONS = {'read', 'create', 'update'}


def _known_fields(entity, action):
    spec = ENTITIES[entity]
    if action == 'read':
        return set(spec['read_fields'])
    return set(spec['write_fields']) | set(spec.get('create_identity_fields') or [])


def validate_grant_payload(grants, field_rules):
    if not isinstance(grants, list) or not isinstance(field_rules, list):
        raise ValueError('grants и field_rules должны быть списками')
    clean_grants = []
    seen_grants = set()
    for row in grants:
        entity = row.get('entity')
        action = row.get('action')
        if entity not in ENTITIES or action not in ACTIONS or action not in ENTITIES[entity]['actions']:
            raise ValueError(f'Недопустимое право {entity}.{action}')
        key = (entity, action)
        if key in seen_grants:
            continue
        seen_grants.add(key)
        clean_grants.append({'entity': entity, 'action': action})

    clean_rules = []
    seen_rules = set()
    for row in field_rules:
        entity = row.get('entity')
        action = row.get('action')
        field = row.get('field')
        effect = row.get('effect')
        if entity not in ENTITIES or action not in _FIELD_ACTIONS:
            raise ValueError(f'Недопустимое правило поля {entity}.{action}')
        if effect not in (MCPFieldRule.EFFECT_ALLOW, MCPFieldRule.EFFECT_DENY):
            raise ValueError('effect должен быть allow или deny')
        if field == '*':
            if effect != MCPFieldRule.EFFECT_DENY:
                raise ValueError('Правило * допустимо только как запрет')
        elif field not in _known_fields(entity, action):
            raise ValueError(f'Неизвестное поле {entity}.{field}')
        key = (entity, field, action, effect)
        if key in seen_rules:
            continue
        seen_rules.add(key)
        clean_rules.append({'entity': entity, 'field': field, 'action': action, 'effect': effect})
    return clean_grants, clean_rules


@transaction.atomic
def replace_owner_rules(owner, grants, field_rules):
    clean_grants, clean_rules = validate_grant_payload(grants, field_rules)
    owner.grants.all().delete()
    owner.field_rules.all().delete()
    MCPGrant.objects.bulk_create([
        MCPGrant(role=owner if owner.__class__.__name__ == 'MCPRole' else None,
                 connection=owner if owner.__class__.__name__ == 'MCPConnection' else None,
                 entity=row['entity'], action=row['action'])
        for row in clean_grants
    ])
    role = owner if owner.__class__.__name__ == 'MCPRole' else None
    connection = owner if owner.__class__.__name__ == 'MCPConnection' else None
    MCPFieldRule.objects.bulk_create([
        MCPFieldRule(role=role, connection=connection, **row)
        for row in clean_rules
    ])
    if connection is not None:
        clear_policy_cache(connection)
    return clean_grants, clean_rules
