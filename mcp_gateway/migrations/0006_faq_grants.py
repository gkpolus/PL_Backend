from django.db import migrations


def seed(apps, schema_editor):
    MCPFieldRule = apps.get_model('mcp_gateway', 'MCPFieldRule')
    seen = set()
    rules = MCPFieldRule.objects.filter(
        entity='products',
        field='description',
        action__in=('read', 'create', 'update'),
        effect='allow',
    )
    for rule in rules:
        key = (rule.role_id, rule.connection_id, rule.action)
        if key in seen:
            continue
        seen.add(key)
        lookup = {
            'entity': 'products',
            'field': 'faq',
            'action': rule.action,
            'effect': 'allow',
        }
        if rule.role_id:
            lookup['role_id'] = rule.role_id
        else:
            lookup['connection_id'] = rule.connection_id
        MCPFieldRule.objects.get_or_create(**lookup)


def unseed(apps, schema_editor):
    MCPFieldRule = apps.get_model('mcp_gateway', 'MCPFieldRule')
    MCPFieldRule.objects.filter(entity='products', field='faq').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('mcp_gateway', '0005_product_sheet_fields'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
