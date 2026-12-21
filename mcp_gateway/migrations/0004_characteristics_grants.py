from django.db import migrations

CHAR_FIELDS = (
    'name', 'param_type', 'position', 'show_in_compare',
    'compare_direction', 'group_id', 'parameter_ids',
)


def seed(apps, schema_editor):
    MCPRole = apps.get_model('mcp_gateway', 'MCPRole')
    MCPGrant = apps.get_model('mcp_gateway', 'MCPGrant')
    MCPFieldRule = apps.get_model('mcp_gateway', 'MCPFieldRule')

    readonly = MCPRole.objects.filter(name='Только чтение').first()
    if readonly is not None:
        MCPGrant.objects.get_or_create(role=readonly, entity='characteristics', action='read')

    editor = MCPRole.objects.filter(name='Контент-менеджер').first()
    if editor is None:
        return
    for action in ('read', 'create', 'update'):
        MCPGrant.objects.get_or_create(role=editor, entity='characteristics', action=action)
    MCPFieldRule.objects.get_or_create(
        role=editor, entity='products', field='characteristics', action='update', effect='allow',
    )
    for field in CHAR_FIELDS:
        MCPFieldRule.objects.get_or_create(
            role=editor, entity='characteristics', field=field, action='create', effect='allow',
        )
        MCPFieldRule.objects.get_or_create(
            role=editor, entity='characteristics', field=field, action='update', effect='allow',
        )


def unseed(apps, schema_editor):
    MCPGrant = apps.get_model('mcp_gateway', 'MCPGrant')
    MCPFieldRule = apps.get_model('mcp_gateway', 'MCPFieldRule')
    MCPGrant.objects.filter(entity='characteristics').delete()
    MCPFieldRule.objects.filter(entity='characteristics').delete()
    MCPFieldRule.objects.filter(entity='products', field='characteristics').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('mcp_gateway', '0003_oauth_chatgpt'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
