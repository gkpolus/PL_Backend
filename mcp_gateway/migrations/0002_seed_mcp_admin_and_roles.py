from django.db import migrations

PRODUCT_CONTENT_FIELDS = (
    'name', 'description', 'content',
    'seo_title', 'seo_description', 'seo_keywords', 'seo_tags',
    'alt_image', 'title_image',
)
ARTICLE_CONTENT_FIELDS = (
    'title', 'content',
    'seo_title', 'seo_description', 'seo_keywords', 'seo_tags',
    'alt_image', 'title_image',
)
READ_ENTITIES = ('products', 'categories', 'articles', 'media')


def seed(apps, schema_editor):
    Page = apps.get_model('users', 'Page')
    PermissionType = apps.get_model('users', 'PermissionType')
    Permission = apps.get_model('users', 'Permission')
    page, _created = Page.objects.get_or_create(name='mcp', defaults={'title': 'MCP'})
    for name, title in (
        ('view', 'Просмотр'),
        ('create', 'Создание'),
        ('edit', 'Изменение'),
        ('delete', 'Удаление'),
    ):
        permission_type, _created = PermissionType.objects.get_or_create(
            name=name,
            defaults={'title': title},
        )
        Permission.objects.get_or_create(page=page, permission_type=permission_type)

    MCPRole = apps.get_model('mcp_gateway', 'MCPRole')
    MCPGrant = apps.get_model('mcp_gateway', 'MCPGrant')
    MCPFieldRule = apps.get_model('mcp_gateway', 'MCPFieldRule')

    readonly, created = MCPRole.objects.get_or_create(
        name='Только чтение',
        defaults={'description': 'Чтение товаров, категорий, статей и медиа.'},
    )
    if created:
        MCPGrant.objects.bulk_create([
            MCPGrant(role=readonly, entity=entity, action='read')
            for entity in READ_ENTITIES
        ])

    editor, created = MCPRole.objects.get_or_create(
        name='Контент-менеджер',
        defaults={'description': 'Тексты и SEO. Цена, остаток и артикул товара закрыты.'},
    )
    if created:
        MCPGrant.objects.bulk_create([
            MCPGrant(role=editor, entity='products', action='read'),
            MCPGrant(role=editor, entity='products', action='update'),
            MCPGrant(role=editor, entity='categories', action='read'),
            MCPGrant(role=editor, entity='articles', action='read'),
            MCPGrant(role=editor, entity='articles', action='create'),
            MCPGrant(role=editor, entity='articles', action='update'),
            MCPGrant(role=editor, entity='articles', action='publish'),
            MCPGrant(role=editor, entity='media', action='read'),
            MCPGrant(role=editor, entity='media', action='create'),
        ])
        MCPFieldRule.objects.bulk_create(
            [
                MCPFieldRule(role=editor, entity='products', field=field, action='update', effect='allow')
                for field in PRODUCT_CONTENT_FIELDS
            ] + [
                MCPFieldRule(role=editor, entity='articles', field=field, action='update', effect='allow')
                for field in ARTICLE_CONTENT_FIELDS
            ] + [
                MCPFieldRule(role=editor, entity='articles', field=field, action='create', effect='allow')
                for field in ARTICLE_CONTENT_FIELDS
            ]
        )


def unseed(apps, schema_editor):
    MCPRole = apps.get_model('mcp_gateway', 'MCPRole')
    MCPRole.objects.filter(name__in=['Только чтение', 'Контент-менеджер']).delete()
    Page = apps.get_model('users', 'Page')
    Page.objects.filter(name='mcp').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('mcp_gateway', '0001_initial'),
        ('users', '0004_code_created_at'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
