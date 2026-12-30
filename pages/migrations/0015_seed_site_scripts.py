from django.db import migrations


PERMISSION_TYPES = (
    ('view', 'Просмотр'),
    ('create', 'Создание'),
    ('edit', 'Изменение'),
    ('delete', 'Удаление'),
)

YANDEX_METRIKA_CODE = '''<!-- Yandex.Metrika counter -->
<script type="text/javascript">
    (function(m,e,t,r,i,k,a){
        m[i]=m[i]||function(){(m[i].a=m[i].a||[]).push(arguments)};
        m[i].l=1*new Date();
        for (var j = 0; j < document.scripts.length; j++) {if (document.scripts[j].src === r) { return; }}
        k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,a.parentNode.insertBefore(k,a)
    })(window, document,'script','https://mc.yandex.ru/metrika/tag.js?id=105771421', 'ym');

    ym(105771421, 'init', {ssr:true, webvisor:true, clickmap:true, accurateTrackBounce:true, trackLinks:true});
</script>
<noscript><div><img src="https://mc.yandex.ru/watch/105771421" style="position:absolute; left:-9999px;" alt="" /></div></noscript>
<!-- /Yandex.Metrika counter -->'''

BITRIX24_CODE = '''<script>
(function(w,d,u){
        var s=d.createElement('script');s.async=true;s.src=u+'?'+(Date.now()/60000|0);
        var h=d.getElementsByTagName('script')[0];h.parentNode.insertBefore(s,h);
})(window,document,'https://cdn-ru.bitrix24.ru/b31417846/crm/site_button/loader_1_sncjwu.js');
</script>'''


def seed(apps, schema_editor):
    Page = apps.get_model('users', 'Page')
    PermissionType = apps.get_model('users', 'PermissionType')
    Permission = apps.get_model('users', 'Permission')
    UserRole = apps.get_model('users', 'UserRole')
    UserProfile = apps.get_model('users', 'UserProfile')
    SiteScript = apps.get_model('pages', 'SiteScript')

    page, _created = Page.objects.get_or_create(
        name='scripts',
        defaults={'title': 'Скрипты сайта'},
    )
    for name, title in PERMISSION_TYPES:
        permission_type, _created = PermissionType.objects.get_or_create(
            name=name,
            defaults={'title': title},
        )
        Permission.objects.get_or_create(page=page, permission_type=permission_type)

    script_perms = {
        perm.permission_type.name: perm
        for perm in Permission.objects.filter(page=page).select_related('permission_type')
    }

    for role in UserRole.objects.all():
        seo_types = set(
            role.permissions.filter(page__name='seo').values_list('permission_type__name', flat=True)
        )
        for name in seo_types:
            if name in script_perms:
                role.permissions.add(script_perms[name])

    for profile in UserProfile.objects.all():
        seo_types = set(
            profile.custom_permissions.filter(page__name='seo').values_list(
                'permission_type__name', flat=True
            )
        )
        for name in seo_types:
            if name in script_perms:
                profile.custom_permissions.add(script_perms[name])

    if not SiteScript.objects.exists():
        SiteScript.objects.create(
            title='Яндекс.Метрика',
            code=YANDEX_METRIKA_CODE,
            placement='head',
            is_enabled=True,
            sort_order=10,
        )
        SiteScript.objects.create(
            title='Bitrix24',
            code=BITRIX24_CODE,
            placement='head',
            is_enabled=True,
            sort_order=20,
        )


def unseed(apps, schema_editor):
    Page = apps.get_model('users', 'Page')
    Permission = apps.get_model('users', 'Permission')
    SiteScript = apps.get_model('pages', 'SiteScript')

    SiteScript.objects.filter(title__in=('Яндекс.Метрика', 'Bitrix24')).delete()
    page = Page.objects.filter(name='scripts').first()
    if page:
        Permission.objects.filter(page=page).delete()
        page.delete()


class Migration(migrations.Migration):

    dependencies = [
        ('pages', '0014_sitescript'),
        ('users', '0004_code_created_at'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
