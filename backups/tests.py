import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from backups.models import DatabaseBackup
from users.models import UserProfile


User = get_user_model()


class BackupApiTests(TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.override = override_settings(BACKUP_ROOT=self.temp_dir)
        self.override.enable()
        self.client = APIClient()
        self.user = User.objects.create_user(
            phone='79001112233',
            email='backup-admin@example.local',
            password='pass',
            is_superuser=True,
            is_staff=True,
            is_active=True,
        )
        UserProfile.objects.get_or_create(user=self.user)

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_list_requires_auth(self):
        response = self.client.get('/api/backups/')
        self.assertEqual(response.status_code, 401)

    def test_superuser_can_list_backups(self):
        self.client.force_authenticate(self.user)
        response = self.client.get('/api/backups/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['items'], [])
        self.assertIsNone(response.data['active'])

    def test_download_missing_archive_returns_404(self):
        self.client.force_authenticate(self.user)
        backup = DatabaseBackup.objects.create(status=DatabaseBackup.STATUS_READY, archive_name='missing.zip')
        response = self.client.get(f'/api/backups/{backup.id}/download/')
        self.assertEqual(response.status_code, 404)

    @patch('backups.views.start_backup')
    def test_start_returns_created_backup(self, start_backup):
        backup = DatabaseBackup.objects.create(
            created_by=self.user,
            status=DatabaseBackup.STATUS_PENDING,
            message='Ожидание запуска',
        )
        start_backup.return_value = (backup, None)
        self.client.force_authenticate(self.user)
        response = self.client.post('/api/backups/')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['id'], backup.id)

    def test_ready_archive_can_be_downloaded(self):
        self.client.force_authenticate(self.user)
        archive = Path(self.temp_dir) / 'ready.zip'
        archive.write_bytes(b'PK\x03\x04fake')
        backup = DatabaseBackup.objects.create(
            status=DatabaseBackup.STATUS_READY,
            archive_name='ready.zip',
            archive_size=archive.stat().st_size,
        )
        response = self.client.get(f'/api/backups/{backup.id}/download/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/zip')
