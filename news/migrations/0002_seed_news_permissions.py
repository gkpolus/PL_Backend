from django.db import migrations


def seed(apps, schema_editor):
    Page = apps.get_model('users', 'Page')
    PermissionType = apps.get_model('users', 'PermissionType')
    Permission = apps.get_model('users', 'Permission')

    page, _created = Page.objects.get_or_create(name='news', defaults={'title': 'Новости'})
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


def unseed(apps, schema_editor):
    Page = apps.get_model('users', 'Page')
    Permission = apps.get_model('users', 'Permission')
    page = Page.objects.filter(name='news').first()
    if page:
        Permission.objects.filter(page=page).delete()
        page.delete()


class Migration(migrations.Migration):
    dependencies = [
        ('news', '0001_initial'),
        ('users', '0002_page_permissiontype_alter_permission_options_and_more'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
