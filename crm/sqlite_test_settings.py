"""Local test settings. Keeps CRM tests off the production Postgres."""

from settings.settings import *  # noqa: F401,F403

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': str(BASE_DIR / 'crm_test.sqlite3'),
    }
}

PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

# tickets.0015 emits SQL sqlite cannot parse. Current ticket tables are created from models.
MIGRATION_MODULES = {'tickets': None}
