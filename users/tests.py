import time

import pyotp
from django.test import Client, TestCase, override_settings
from rest_framework.test import APIClient

from users.models import CustomUser, UserTotp
from users.totp import decrypt_secret, totp_for_secret


def fresh_totp_code(secret, totp_obj=None):
    engine = totp_for_secret(secret)
    timestep = int(time.time()) // 30
    if totp_obj is not None and totp_obj.last_used_timestep is not None and timestep <= totp_obj.last_used_timestep:
        timestep = totp_obj.last_used_timestep + 1
    return engine.at(timestep * 30)


@override_settings(DEBUG=True)
class AdminTotpAuthTests(TestCase):
    def setUp(self):
        self.api = APIClient()
        self.client = Client()
        self.staff = CustomUser.objects.create_user(
            email='staff-2fa@example.com',
            phone='79990001122',
            password='StaffPass123',
            is_active=True,
            is_staff=True,
        )
        self.customer = CustomUser.objects.create_user(
            email='customer-2fa@example.com',
            phone='79990003344',
            password='CustomerPass123',
            is_active=True,
            is_staff=False,
        )

    def _setup_staff_totp(self):
        start = self.api.post('/api/admin/login/', {
            'phone': self.staff.phone,
            'password': 'StaffPass123',
        }, format='json')
        self.assertEqual(start.status_code, 200)
        self.assertTrue(start.data['setup_required'])
        secret = start.data['secret']
        code = totp_for_secret(secret).now()
        verify = self.api.post('/api/admin/login/verify/', {
            'challenge_token': start.data['challenge_token'],
            'code': code,
        }, format='json')
        self.assertEqual(verify.status_code, 200)
        self.assertIn('access_token', verify.data)
        self.assertEqual(len(verify.data['backup_codes']), 8)
        return verify.data

    def test_password_login_does_not_issue_tokens_for_staff(self):
        response = self.api.post('/api/login/', {
            'phone': self.staff.phone,
            'password': 'StaffPass123',
        }, format='json')
        self.assertEqual(response.status_code, 403)
        self.assertNotIn('access_token', response.data)

        token_response = self.api.post('/api/token/', {
            'phone': self.staff.phone,
            'password': 'StaffPass123',
        }, format='json')
        self.assertEqual(token_response.status_code, 403)

    def test_customer_password_login_still_works(self):
        response = self.api.post('/api/login/', {
            'phone': self.customer.phone,
            'password': 'CustomerPass123',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertIn('access_token', response.data)

    def test_admin_login_requires_second_factor(self):
        response = self.api.post('/api/admin/login/', {
            'phone': self.staff.phone,
            'password': 'StaffPass123',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['setup_required'])
        self.assertNotIn('access_token', response.data)
        self.assertIn('challenge_token', response.data)
        self.assertIn('qr_code', response.data)

    def test_wrong_password_is_generic(self):
        response = self.api.post('/api/admin/login/', {
            'phone': self.staff.phone,
            'password': 'wrong-password',
        }, format='json')
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data['error'], 'Неверный телефон или пароль.')

    def test_setup_and_repeat_login_with_totp(self):
        setup = self._setup_staff_totp()
        totp = UserTotp.objects.get(user=self.staff)
        self.assertTrue(totp.is_confirmed)

        start = self.api.post('/api/admin/login/', {
            'phone': self.staff.phone,
            'password': 'StaffPass123',
        }, format='json')
        self.assertEqual(start.status_code, 200)
        self.assertTrue(start.data['totp_required'])
        self.assertFalse(start.data['setup_required'])

        secret = decrypt_secret(totp.secret_encrypted)
        totp.refresh_from_db()
        code = fresh_totp_code(secret, totp)
        verify = self.api.post('/api/admin/login/verify/', {
            'challenge_token': start.data['challenge_token'],
            'code': code,
        }, format='json')
        self.assertEqual(verify.status_code, 200)
        self.assertIn('access_token', verify.data)
        self.assertNotIn('backup_codes', verify.data)
        self.assertTrue(setup['access_token'])

    def test_backup_code_login(self):
        setup = self._setup_staff_totp()
        backup_code = setup['backup_codes'][0]
        start = self.api.post('/api/admin/login/', {
            'phone': self.staff.phone,
            'password': 'StaffPass123',
        }, format='json')
        verify = self.api.post('/api/admin/login/verify/', {
            'challenge_token': start.data['challenge_token'],
            'code': backup_code,
        }, format='json')
        self.assertEqual(verify.status_code, 200)
        self.assertIn('access_token', verify.data)

        start_again = self.api.post('/api/admin/login/', {
            'phone': self.staff.phone,
            'password': 'StaffPass123',
        }, format='json')
        reused = self.api.post('/api/admin/login/verify/', {
            'challenge_token': start_again.data['challenge_token'],
            'code': backup_code,
        }, format='json')
        self.assertEqual(reused.status_code, 400)

    def test_wrong_code_and_attempt_limit(self):
        self._setup_staff_totp()
        start = self.api.post('/api/admin/login/', {
            'phone': self.staff.phone,
            'password': 'StaffPass123',
        }, format='json')
        token = start.data['challenge_token']
        statuses = []
        for _ in range(5):
            response = self.api.post('/api/admin/login/verify/', {
                'challenge_token': token,
                'code': '000000',
            }, format='json')
            statuses.append(response.status_code)
        self.assertEqual(statuses[-1], 429)
        self.assertTrue(all(status == 400 for status in statuses[:-1]))

    def test_django_admin_requires_totp(self):
        login_page = self.client.get('/admin/login/')
        self.assertEqual(login_page.status_code, 200)

        password_step = self.client.post('/admin/login/', {
            'username': self.staff.phone,
            'password': 'StaffPass123',
            'next': '/admin/',
        })
        self.assertEqual(password_step.status_code, 302)
        self.assertIn('/admin/login/2fa/', password_step['Location'])

        admin_index = self.client.get('/admin/')
        self.assertEqual(admin_index.status_code, 302)
        self.assertIn('/admin/login/', admin_index['Location'])

        setup_page = self.client.get('/admin/login/2fa/')
        self.assertEqual(setup_page.status_code, 200)
        totp = UserTotp.objects.get(user=self.staff)
        secret = decrypt_secret(totp.secret_encrypted)
        code = totp_for_secret(secret).now()
        confirm = self.client.post('/admin/login/2fa/', {'code': code})
        self.assertEqual(confirm.status_code, 302)
        self.assertIn('/admin/login/2fa/backup/', confirm['Location'])

        still_closed = self.client.get('/admin/')
        self.assertEqual(still_closed.status_code, 302)

        finish = self.client.post('/admin/login/2fa/backup/')
        self.assertEqual(finish.status_code, 302)
        opened = self.client.get('/admin/')
        self.assertEqual(opened.status_code, 200)
        self.assertTrue(self.client.session.get('admin_totp_verified'))
