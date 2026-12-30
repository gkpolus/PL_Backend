from django.db import migrations


PERMISSION_TYPES = (
    ('view', 'Просмотр'),
    ('create', 'Создание'),
    ('edit', 'Изменение'),
    ('delete', 'Удаление'),
)


def seed(apps, schema_editor):
    Page = apps.get_model('users', 'Page')
    PermissionType = apps.get_model('users', 'PermissionType')
    Permission = apps.get_model('users', 'Permission')

    page, _created = Page.objects.get_or_create(name='backups', defaults={'title': 'Бэкапы'})
    for name, title in PERMISSION_TYPES:
        permission_type, _created = PermissionType.objects.get_or_create(
            name=name,
            defaults={'title': title},
        )
        Permission.objects.get_or_create(page=page, permission_type=permission_type)


def unseed(apps, schema_editor):
    Page = apps.get_model('users', 'Page')
    Permission = apps.get_model('users', 'Permission')
    page = Page.objects.filter(name='backups').first()
    if page:
        Permission.objects.filter(page=page).delete()
        page.delete()


class Migration(migrations.Migration):

    dependencies = [
        ('backups', '0001_initial'),
        ('users', '0004_code_created_at'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
