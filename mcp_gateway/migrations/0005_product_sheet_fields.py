from django.db import migrations

# Поля загрузочной таблицы, которые пишутся вместе с брендом и категорией.
SHEET_FIELDS = (
    'brand_id',
    'manufacturer_id',
    'category_ids',
    'subcategory_ids',
    'sub_subcategory_id',
    'tag_ids',
    'hit',
    'sale',
    'type',
)
TRIGGER_FIELDS = ('brand_id', 'category_ids', 'name')


def _grant(MCPFieldRule, owner_field, owner_id, action):
    for field in SHEET_FIELDS:
        lookup = {
            'entity': 'products',
            'field': field,
            'action': action,
            'effect': 'allow',
            owner_field: owner_id,
        }
        MCPFieldRule.objects.get_or_create(**lookup)


def seed(apps, schema_editor):
    MCPRole = apps.get_model('mcp_gateway', 'MCPRole')
    MCPFieldRule = apps.get_model('mcp_gateway', 'MCPFieldRule')

    editor = MCPRole.objects.filter(name='Контент-менеджер').first()
    if editor is not None:
        for action in ('create', 'update'):
            _grant(MCPFieldRule, 'role_id', editor.id, action)

    seen = set()
    rules = MCPFieldRule.objects.filter(
        entity='products',
        field__in=TRIGGER_FIELDS,
        action__in=('create', 'update'),
        effect='allow',
    )
    for rule in rules:
        key = (rule.role_id, rule.connection_id, rule.action)
        if key in seen:
            continue
        seen.add(key)
        if rule.role_id:
            _grant(MCPFieldRule, 'role_id', rule.role_id, rule.action)
        elif rule.connection_id:
            _grant(MCPFieldRule, 'connection_id', rule.connection_id, rule.action)


def unseed(apps, schema_editor):
    MCPFieldRule = apps.get_model('mcp_gateway', 'MCPFieldRule')
    MCPFieldRule.objects.filter(entity='products', field='tag_ids').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('mcp_gateway', '0004_characteristics_grants'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
