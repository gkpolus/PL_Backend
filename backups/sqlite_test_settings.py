"""Local test settings. Keeps backup tests off the production Postgres."""

from settings.settings import *  # noqa: F401,F403

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': str(BASE_DIR / 'backups_test.sqlite3'),
    }
}

MIGRATION_MODULES = {'tickets': None}
BACKUP_ROOT = str(BASE_DIR / 'db_backups_test')
