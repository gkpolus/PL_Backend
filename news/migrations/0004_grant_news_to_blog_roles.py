from django.db import migrations


def grant(apps, schema_editor):
    Page = apps.get_model('users', 'Page')
    Permission = apps.get_model('users', 'Permission')
    UserRole = apps.get_model('users', 'UserRole')
    UserProfile = apps.get_model('users', 'UserProfile')

    news_page = Page.objects.filter(name='news').first()
    if not news_page:
        return

    news_perms = {
        perm.permission_type.name: perm
        for perm in Permission.objects.filter(page=news_page).select_related('permission_type')
    }
    if not news_perms:
        return

    for role in UserRole.objects.all():
        blog_types = set(
            role.permissions.filter(page__name='blog').values_list(
                'permission_type__name', flat=True
            )
        )
        for name in blog_types:
            perm = news_perms.get(name)
            if perm:
                role.permissions.add(perm)

    for profile in UserProfile.objects.all():
        blog_types = set(
            profile.custom_permissions.filter(page__name='blog').values_list(
                'permission_type__name', flat=True
            )
        )
        for name in blog_types:
            perm = news_perms.get(name)
            if perm:
                profile.custom_permissions.add(perm)


def ungrant(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        ('news', '0003_newsitem_ordering'),
        ('users', '0004_code_created_at'),
    ]

    operations = [
        migrations.RunPython(grant, ungrant),
    ]
