import io
import json
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from pages.models import HomeSlide, SiteScript
from users.models import CustomUser, Page, Permission, PermissionType, UserProfile


class SiteScriptsApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        SiteScript.objects.all().delete()
        self.enabled = SiteScript.objects.create(
            title='Enabled widget',
            code='<script>window.__enabled=1</script>',
            placement='head',
            is_enabled=True,
            sort_order=1,
        )
        self.disabled = SiteScript.objects.create(
            title='Disabled widget',
            code='<script>window.__disabled=1</script>',
            placement='body_end',
            is_enabled=False,
            sort_order=2,
        )

        page, _ = Page.objects.get_or_create(name='scripts', defaults={'title': 'Скрипты сайта'})
        self.perms = {}
        for name, title in (
            ('view', 'Просмотр'),
            ('create', 'Создание'),
            ('edit', 'Изменение'),
            ('delete', 'Удаление'),
        ):
            permission_type, _ = PermissionType.objects.get_or_create(name=name, defaults={'title': title})
            permission, _ = Permission.objects.get_or_create(page=page, permission_type=permission_type)
            self.perms[name] = permission

        self.manager = CustomUser.objects.create_user(
            email='scripts-manager@example.local',
            phone='+79990000001',
            password='pass',
            is_active=True,
        )
        UserProfile.objects.get_or_create(user=self.manager)
        self.manager.profile.custom_permissions.add(*self.perms.values())

        self.viewer = CustomUser.objects.create_user(
            email='scripts-viewer@example.local',
            phone='+79990000002',
            password='pass',
            is_active=True,
        )
        UserProfile.objects.get_or_create(user=self.viewer)

    def test_anonymous_list_returns_only_enabled_public_fields(self):
        response = self.client.get('/api/pages/site_scripts/')
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(len(payload), 1)
        self.assertEqual(payload[0]['id'], self.enabled.id)
        self.assertNotIn('is_enabled', payload[0])
        self.assertNotIn('created_at', payload[0])

    def test_anonymous_cannot_create_script(self):
        response = self.client.post(
            '/api/pages/site_scripts/',
            {'title': 'Hack', 'code': '<script>alert(1)</script>', 'placement': 'head'},
            format='json',
        )
        self.assertIn(response.status_code, (401, 403))
        self.assertFalse(SiteScript.objects.filter(title='Hack').exists())

    def test_manager_sees_disabled_scripts_and_can_toggle(self):
        self.client.force_authenticate(self.manager)
        response = self.client.get('/api/pages/site_scripts/')
        self.assertEqual(response.status_code, 200)
        ids = {item['id'] for item in response.json()}
        self.assertEqual(ids, {self.enabled.id, self.disabled.id})

        patch = self.client.patch(
            f'/api/pages/site_scripts/{self.enabled.id}/',
            {'is_enabled': False},
            format='json',
        )
        self.assertEqual(patch.status_code, 200)
        self.enabled.refresh_from_db()
        self.assertFalse(self.enabled.is_enabled)

        self.client.force_authenticate(user=None)
        public = self.client.get('/api/pages/site_scripts/')
        self.assertEqual(public.json(), [])

    def test_user_without_permission_cannot_write(self):
        self.client.force_authenticate(self.viewer)
        response = self.client.post(
            '/api/pages/site_scripts/',
            {'title': 'Nope', 'code': '<script>1</script>', 'placement': 'head'},
            format='json',
        )
        self.assertEqual(response.status_code, 403)


def _png(name='banner.png'):
    buffer = io.BytesIO()
    Image.new('RGB', (20, 10), 'red').save(buffer, 'PNG')
    return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/png')


class HomeSlidesApiTests(TestCase):
    url = '/api/pages/home_slides/'

    def setUp(self):
        self.client = APIClient()
        page, _ = Page.objects.get_or_create(name='seo', defaults={'title': 'SEO'})
        permission_type, _ = PermissionType.objects.get_or_create(name='edit', defaults={'title': 'Изменение'})
        permission, _ = Permission.objects.get_or_create(page=page, permission_type=permission_type)
        self.editor = CustomUser.objects.create_user(
            email='slides-editor@example.local', phone='+79990000011', password='pass', is_active=True,
        )
        self.editor.profile.custom_permissions.add(permission)
        self.customer = CustomUser.objects.create_user(
            email='slides-customer@example.local', phone='+79990000012', password='pass', is_active=True,
        )

    def test_seeded_slides_have_buttons(self):
        main = self.client.get(self.url, {'placement': 'main'}).json()
        promo = self.client.get(self.url, {'placement': 'promo'}).json()
        self.assertEqual(main[0]['buttons'], [
            {'label': 'Рассчитать по смете', 'url': '#estimate', 'color': '#cc1836'},
            {'label': 'Открыть каталог', 'url': '/catalog', 'color': ''},
        ])
        self.assertEqual(main[1]['buttons'][0]['url'], '/kalkulyatory/')
        self.assertEqual([s['theme'] for s in promo], ['red', 'light'])

    def test_public_cannot_write_or_see_hidden(self):
        hidden = HomeSlide.objects.create(title='Скрытый', is_published=False)
        ids = [s['id'] for s in self.client.get(self.url).json()]
        self.assertNotIn(hidden.id, ids)
        self.assertIn(self.client.post(self.url, {'title': 'X'}, format='json').status_code, (401, 403))
        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.post(self.url + 'reorder/', {'ids': ids}, format='json').status_code, 403)

    def test_create_with_image_and_buttons(self):
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, True)
        storage = {
            'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
            'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
        }
        self.client.force_authenticate(self.editor)
        buttons = [
            {'label': 'Один', 'url': '/catalog', 'color': '#112233'},
            {'label': 'Два', 'url': 'https://example.com', 'color': ''},
            {'label': 'Три', 'url': 'tel:+79990000000', 'color': '#ffffff'},
        ]
        with override_settings(MEDIA_ROOT=media, STORAGES=storage):
            response = self.client.post(self.url, {
                'title': 'Новый', 'placement': 'promo', 'image': _png(),
                'buttons': json.dumps(buttons), 'is_published': 'true',
            }, format='multipart')
            self.assertEqual(response.status_code, 201, response.content)
            data = response.json()
            self.assertEqual(data['buttons'], buttons)
            self.assertEqual(data['position'], 2)
            self.assertTrue(data['image'])

            cleared = self.client.patch(
                f"{self.url}{data['id']}/", {'image': '', 'buttons': '[]'}, format='multipart',
            )
            self.assertEqual(cleared.status_code, 200, cleared.content)
            self.assertIsNone(cleared.json()['image'])
            self.assertEqual(cleared.json()['buttons'], [])

    def test_invalid_buttons_rejected(self):
        self.client.force_authenticate(self.editor)
        for button in (
            {'label': '', 'url': '/a'},
            {'label': 'A', 'url': 'javascript:alert(1)'},
            {'label': 'A', 'url': '//evil.example'},
            {'label': 'A', 'url': '/a', 'color': 'red'},
        ):
            response = self.client.post(self.url, {'title': 'X', 'buttons': [button]}, format='json')
            self.assertEqual(response.status_code, 400, button)

    def test_reorder(self):
        self.client.force_authenticate(self.editor)
        ids = list(HomeSlide.objects.filter(placement='main').values_list('id', flat=True))
        response = self.client.post(self.url + 'reorder/', {'ids': ids[::-1]}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([s['id'] for s in self.client.get(self.url, {'placement': 'main'}).json()], ids[::-1])
        promo_id = HomeSlide.objects.filter(placement='promo').first().id
        mixed = self.client.post(self.url + 'reorder/', {'ids': [ids[0], promo_id]}, format='json')
        self.assertEqual(mixed.status_code, 400)
