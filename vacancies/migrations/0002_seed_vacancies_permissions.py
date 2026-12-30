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
    UserRole = apps.get_model('users', 'UserRole')
    UserProfile = apps.get_model('users', 'UserProfile')

    pages = {}
    for name, title in (('vacancies', 'Вакансии'), ('hiring', 'Найм')):
        page, _ = Page.objects.get_or_create(name=name, defaults={'title': title})
        pages[name] = page
        for perm_name, perm_title in PERMISSION_TYPES:
            permission_type, _ = PermissionType.objects.get_or_create(
                name=perm_name,
                defaults={'title': perm_title},
            )
            Permission.objects.get_or_create(page=page, permission_type=permission_type)

    vac_perms = {
        p.permission_type.name: p
        for p in Permission.objects.filter(page=pages['vacancies']).select_related('permission_type')
    }
    hire_perms = {
        p.permission_type.name: p
        for p in Permission.objects.filter(page=pages['hiring']).select_related('permission_type')
    }

    for role in UserRole.objects.all():
        blog_types = set(
            role.permissions.filter(page__name='blog').values_list('permission_type__name', flat=True)
        )
        for name in blog_types:
            if name in vac_perms:
                role.permissions.add(vac_perms[name])

        inbox_types = set(
            role.permissions.filter(page__name='inbox').values_list('permission_type__name', flat=True)
        )
        for name in inbox_types:
            if name in hire_perms:
                role.permissions.add(hire_perms[name])
        # If role has vacancies view but no inbox, still give hiring view/edit for managers with blog
        if blog_types and 'view' in hire_perms:
            role.permissions.add(hire_perms['view'])
            if 'edit' in blog_types and 'edit' in hire_perms:
                role.permissions.add(hire_perms['edit'])

    for profile in UserProfile.objects.all():
        blog_types = set(
            profile.custom_permissions.filter(page__name='blog').values_list(
                'permission_type__name', flat=True
            )
        )
        for name in blog_types:
            if name in vac_perms:
                profile.custom_permissions.add(vac_perms[name])
            if name in hire_perms and name in ('view', 'edit'):
                profile.custom_permissions.add(hire_perms[name])


def unseed(apps, schema_editor):
    Page = apps.get_model('users', 'Page')
    Permission = apps.get_model('users', 'Permission')
    for name in ('vacancies', 'hiring'):
        page = Page.objects.filter(name=name).first()
        if page:
            Permission.objects.filter(page=page).delete()
            page.delete()


class Migration(migrations.Migration):
    dependencies = [
        ('vacancies', '0001_initial'),
        ('users', '0002_page_permissiontype_alter_permission_options_and_more'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
