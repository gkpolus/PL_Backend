"""Local test settings. Keeps MCP tests off the production Postgres."""

from settings.settings import *  # noqa: F401,F403

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': str(BASE_DIR / 'mcp_gateway_test.sqlite3'),
    }
}

# tickets.0015 emits SQL sqlite cannot parse. MCP tests do not use that app.
MIGRATION_MODULES = {'tickets': None}
