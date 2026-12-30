from datetime import timedelta
from pathlib import Path
import os
import platform

from django.apps import AppConfig

# Allow local development via .env (never commit it).
try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    load_dotenv = None

BASE_DIR = Path(__file__).resolve().parent.parent

if load_dotenv:
    load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv('SECRET_KEY', 'sercret-keys')
DEBUG = os.getenv('DEBUG', 'False') == 'True'
DEBUG = True

YANDEX_CLIENT_ID = os.getenv('YANDEX_CLIENT_ID', '')
YANDEX_CLIENT_SECRET = os.getenv('YANDEX_CLIENT_SECRET', '')

VK_CLIENT_ID = os.getenv('VK_CLIENT_ID', '')
VK_CLIENT_SECRET = os.getenv('VK_CLIENT_SECRET', '')

_env_allowed_hosts = os.getenv('ALLOWED_HOSTS', '')
_env_hosts_list = [
    host.strip() for host in _env_allowed_hosts.split(',') if host.strip()
]

_LINUX_DEFAULT_HOSTS = [
    'admin.gk-polus.ru',
    'warios.agency',
    'localhost',
    '127.0.0.1',
    '89.169.2.241',
    '109.196.101.104',
    '0.0.0.0',
    '172.18.0.3',
    '89.23.98.140',
    'gk-polus.ru',
]

if platform.system() == 'Linux':
    ALLOWED_HOSTS = list(dict.fromkeys(_LINUX_DEFAULT_HOSTS + _env_hosts_list))
else:
    ALLOWED_HOSTS = _env_hosts_list or ['*']

INSTALLED_APPS = [
    "unfold",  # before django.contrib.admin
    "unfold.contrib.filters",  # optional, if special filters are needed
    "unfold.contrib.forms",  # optional, if special form elements are needed
    "unfold.contrib.inlines",  # optional, if special inlines are needed
    "unfold.contrib.import_export",  # optional, if django-import-export package is used
    "unfold.contrib.guardian",  # optional, if django-guardian package is used
    "unfold.contrib.simple_history",  # optional, if django-simple-history package is used
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'users',
    'orders',
    'products',
    'carts',
    'tickets',
    'blog',
    'news',
    'vacancies',
    'catalog',
    'sales',
    'faqs',
    'reviews',
    'pages',
    'mcp_gateway',
    'backups',
    'dobropolus',
    'crm',
    'drf_yasg',
    "corsheaders",
    'rest_framework',
    'rest_framework_simplejwt',
    'django_ckeditor_5',
    'django_filters',
    'storages',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    "corsheaders.middleware.CorsMiddleware",
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

AUTH_USER_MODEL = 'users.CustomUser'
ROOT_URLCONF = 'settings.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / "templates"],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'settings.wsgi.application'
ASGI_APPLICATION = 'settings.asgi.application'

if platform.system() == 'Linux':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql_psycopg2',
            'NAME': 'gk_polus',
            'USER': 'gk_polus_user',
            'PASSWORD': 'GKPOLUSROOT',
            'HOST': '111.88.227.130',
            'PORT': '5432',
        }
    }
elif platform.system() == 'Windows':
    # DATABASES = {
    #     'default': {
    #         'ENGINE': 'django.db.backends.sqlite3',
    #         'NAME': os.path.join(BASE_DIR, 'db.sqlite3'),
    #     }
    # }
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql_psycopg2',
            'NAME': 'gk_polus',
            'USER': 'gk_polus_user',
            'PASSWORD': 'GKPOLUSROOT',
            'HOST': '111.88.227.130',
            'PORT': '5432',
        }
    }
else:
    # DATABASES = {
    #     'default': {
    #         'ENGINE': 'django.db.backends.postgresql_psycopg2',
    #         'NAME': 'gk_polus',
    #         'USER': 'gk_polus_user',
    #         'PASSWORD': 'root',
    #         'HOST': '89.169.2.241',
    #         'PORT': '5432',
    #     }
    # DATABASES = {
    #     'default': {
    #         'ENGINE': 'django.db.backends.sqlite3',
    #         'NAME': os.path.join(BASE_DIR, 'db.sqlite3'),
    #     }
    # }

    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql_psycopg2',
            'NAME': 'gk_polus',
            'USER': 'gk_polus_user',
            'PASSWORD': 'GKPOLUSROOT',
            'HOST': '109.196.101.93',
            'PORT': '5432',
        }
    }

# CACHES = {
#     "default": {
#         "BACKEND": "django.core.cache.backends.memcached.PyMemcacheCache",
#         "LOCATION": os.environ.get('CACHE_URL', '127.0.0.1:11211'),
#     }
# }

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "unique-snowflake",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

CORS_ALLOW_ALL_ORIGINS = True

REST_FRAMEWORK = {
    # Use Django's standard `django.contrib.auth` permissions,
    # or allow read-only access for unauthenticated users.
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.DjangoModelPermissionsOrAnonReadOnly'
    ],
    'DEFAULT_AUTHENTICATION_CLASSES': (
        # ...
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend'
    ],
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(seconds=20),  # Время жизни токена доступа
    'REFRESH_TOKEN_LIFETIME': timedelta(days=1),  # Время жизни refresh-токена
    'ROTATE_REFRESH_TOKENS': False,
    'BLACKLIST_AFTER_ROTATION': True,
}

CORS_ALLOWED_ORIGINS = [
    'https://crm.gk-polus.ru',
    'https://admin.gk-polus.ru',
    'https://deadspace14.net',
    "https://example.com",
    "https://sub.example.com",
    "http://localhost:8080",
    "http://127.0.0.1:9000",
    'https://gk-polus.ru',
    'http://gk-polus.ru',
    'https://crm.gk-polus.ru',
    'https://crm.gk-polus.ru'
    # 'http://crm.gk-polus.ru'
]


# CORS_ORIGIN_WHITELIST = (
#     'http://localhost:3000',
#     'https://deadspace14.net:5049',
#     'https://deadspace14.net',
#     'https://gk-polus.ru',
#     'http://gk-polus.ru',
#     'https://crm.gk-polus.ru',
#     'http://crm.gk-polus.ru'
# )
CORS_ALLOW_METHODS = (
    "DELETE",
    "GET",
    "OPTIONS",
    "PATCH",
    "POST",
    "PUT",
)

CORS_ALLOW_HEADERS = (
    "accept",
    "authorization",
    "content-type",
    "user-agent",
    "x-csrftoken",
    "x-requested-with",
    'cache-control',
    #    "accept",
    "accept-encoding",
    #    "authorization",
    #    "content-type",
    "dnt",
    "origin",
    "user-agent",
    #    "x-csrftoken",
    #    "x-requested-with",
    "refresh_token"  # Добавили refresh_token

)

# Если нужны куки / авторизация
CORS_ALLOW_CREDENTIALS = True

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=120),  # Время жизни токена доступа
    'REFRESH_TOKEN_LIFETIME': timedelta(days=1),  # Время жизни refresh-токена
    'ROTATE_REFRESH_TOKENS': False,
    'BLACKLIST_AFTER_ROTATION': True,
}
LANGUAGE_CODE = 'ru-ru'
if platform.system() != 'Linux':
    TIME_ZONE = 'Asia/Novosibirsk'
else:
    TIME_ZONE = 'Europe/Moscow'

USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
STATIC_URL = 'static/'
STATIC_URL = '/static/'

STATIC_ROOT = os.path.join(BASE_DIR, "static")
# STATICFILES_DIRS = [
#     os.path.join(BASE_DIR, "assets"),
# ]

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

# --- S3-compatible storage for uploaded files (MEDIA) ---
# Active provider is configured via AWS_* env vars (Selectel / Timeweb / any S3-compatible).
# Backup Timeweb credentials can live in TIMEWEB_* (see sync_s3_buckets).
# IMPORTANT: do not hardcode credentials in this file; use environment variables.
USE_S3_MEDIA = os.getenv("USE_S3_MEDIA", "False") == "True"

if USE_S3_MEDIA:
    AWS_STORAGE_BUCKET_NAME = os.getenv("AWS_STORAGE_BUCKET_NAME", "")
    AWS_S3_REGION_NAME = os.getenv("AWS_S3_REGION_NAME", "ru-7")
    AWS_S3_ENDPOINT_URL = os.getenv("AWS_S3_ENDPOINT_URL", "https://s3.ru-7.storage.selcloud.ru")
    AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "")
    AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")

    # path — Timeweb / Selectel Path-Style; virtual — Selectel vHosted buckets
    AWS_S3_ADDRESSING_STYLE = os.getenv("AWS_S3_ADDRESSING_STYLE", "path")
    AWS_S3_SIGNATURE_VERSION = "s3v4"

    # Public media URLs. For Selectel prefer AWS_S3_CUSTOM_DOMAIN=<uuid>.selstorage.ru
    # (S3 API host is not for anonymous browser access).
    AWS_QUERYSTRING_AUTH = os.getenv("AWS_QUERYSTRING_AUTH", "False") == "True"
    _acl_raw = os.getenv("AWS_DEFAULT_ACL", "").strip()
    # Selectel: leave empty / "none" — ACL via bucket type/policy, not canned ACL.
    # Timeweb: often "public-read".
    if not _acl_raw or _acl_raw.lower() in ("none", "null"):
        AWS_DEFAULT_ACL = None
    else:
        AWS_DEFAULT_ACL = _acl_raw

    # Store uploads under /media/ prefix inside the bucket.
    AWS_LOCATION_MEDIA = os.getenv("AWS_LOCATION_MEDIA", "media")
    AWS_S3_CUSTOM_DOMAIN = os.getenv("AWS_S3_CUSTOM_DOMAIN", "").strip()

    _s3_options = {
        "bucket_name": AWS_STORAGE_BUCKET_NAME,
        "access_key": AWS_ACCESS_KEY_ID,
        "secret_key": AWS_SECRET_ACCESS_KEY,
        "region_name": AWS_S3_REGION_NAME,
        "endpoint_url": AWS_S3_ENDPOINT_URL,
        "addressing_style": AWS_S3_ADDRESSING_STYLE,
        "signature_version": AWS_S3_SIGNATURE_VERSION,
        "default_acl": AWS_DEFAULT_ACL,
        "querystring_auth": AWS_QUERYSTRING_AUTH,
        "location": AWS_LOCATION_MEDIA,
    }
    if AWS_S3_CUSTOM_DOMAIN:
        _s3_options["custom_domain"] = AWS_S3_CUSTOM_DOMAIN

    STORAGES = {
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": _s3_options,
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }

    # Django will use storage.url(...) for building file URLs.
    _media_prefix = AWS_LOCATION_MEDIA.strip("/")
    if AWS_S3_CUSTOM_DOMAIN:
        # Selectel public: https://<uuid>.selstorage.ru/media/<key>
        MEDIA_URL = f"https://{AWS_S3_CUSTOM_DOMAIN.strip('/')}/{_media_prefix}/"
    else:
        # Path-style API URL (Timeweb-style):
        #   https://s3.../<bucket>/<location>/<key>
        MEDIA_URL = (
            f"{AWS_S3_ENDPOINT_URL.rstrip('/')}/"
            f"{AWS_STORAGE_BUCKET_NAME}/{_media_prefix}/"
        )


from django.templatetags.static import static
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _

UNFOLD = {
    "SITE_TITLE": "Панель администратора",
    "SITE_HEADER": "Админка",

    "SITE_DROPDOWN": [
        {
            "icon": "diamond",
            "title": _("Панель администратора"),
            "link": "/admin",
        },

        # ...
    ],
    "SITE_SYMBOL": "speed",  # symbol from icon set
    "SITE_FAVICONS": [
        {
            "rel": "icon",
            "sizes": "32x32",
            "type": "image/svg+xml",
            "href": lambda request: static("favicon.svg"),
        },
    ],
    "BORDER_RADIUS": "6px",
    "SIDEBAR": {
        "show_search": True,  # Search in applications and models names
        "show_all_applications": True,  # Dropdown with all applications and models
        # "navigation": [
        #     {
        #         "title": _("Navigation"),
        #         "separator": True,  # Top border
        #         "collapsible": True,  # Collapsible group of links
        #         "items": [
        #             {
        #                 "title": _("Dashboard"),
        #                 "icon": "dashboard",  # Supported icon set: https://fonts.google.com/icons
        #                 "link": reverse_lazy("admin:index"),
        #                 "badge": "sample_app.badge_callback",
        #                 "permission": lambda request: request.user.is_superuser,
        #             },
        #             {
        #                 "title": _("Users"),
        #                 "icon": "people",
        #                 "link": reverse_lazy("admin:auth_user_changelist"),
        #             },
        #         ],
        #     },
        # ],
    },
    "DASHBOARD_CALLBACK": "users.views.dashboard_callback",
}


customColorPalette = [
    {
        'color': 'hsl(4, 90%, 58%)',
        'label': 'Red'
    },
    {
        'color': 'hsl(340, 82%, 52%)',
        'label': 'Pink'
    },
    {
        'color': 'hsl(291, 64%, 42%)',
        'label': 'Purple'
    },
    {
        'color': 'hsl(262, 52%, 47%)',
        'label': 'Deep Purple'
    },
    {
        'color': 'hsl(231, 48%, 48%)',
        'label': 'Indigo'
    },
    {
        'color': 'hsl(207, 90%, 54%)',
        'label': 'Blue'
    },
]

CKEDITOR_5_CUSTOM_CSS = 'path_to.css' # optional
# CKEDITOR_5_FILE_STORAGE = "path_to_storage.CustomStorage" # optional
CKEDITOR_5_CONFIGS = {
'default': {
    'toolbar': {
        'items': ['heading', '|', 'bold', 'italic', 'link',
                  'bulletedList', 'numberedList', 'blockQuote', 'imageUpload', ],
                }

},
'extends': {
    'blockToolbar': [
        'paragraph', 'heading1', 'heading2', 'heading3',
        '|',
        'bulletedList', 'numberedList',
        '|',
        'blockQuote',
    ],
    'toolbar': {
        'items': ['heading', '|', 'outdent', 'indent', '|', 'bold', 'italic', 'link', 'underline', 'strikethrough',
                  'code','subscript', 'superscript', 'highlight', '|', 'codeBlock', 'sourceEditing', 'insertImage',
                'bulletedList', 'numberedList', 'todoList', '|',  'blockQuote', 'imageUpload', '|',
                'fontSize', 'fontFamily', 'fontColor', 'fontBackgroundColor', 'mediaEmbed', 'removeFormat',
                'insertTable',
                ],
        'shouldNotGroupWhenFull': True
        },
    'image': {
        'toolbar': ['imageTextAlternative', '|', 'imageStyle:alignLeft',
                    'imageStyle:alignRight', 'imageStyle:alignCenter', 'imageStyle:side',  '|'],
        'styles': [
            'full',
            'side',
            'alignLeft',
            'alignRight',
            'alignCenter',
        ]

    },
    'table': {
        'contentToolbar': ['tableColumn', 'tableRow', 'mergeTableCells','tableProperties','tableCellProperties' ],
        'tableProperties': {
            'borderColors': customColorPalette,
            'backgroundColors': customColorPalette
        },
        'tableCellProperties': {
            'borderColors': customColorPalette,
            'backgroundColors': customColorPalette
        }
    },
    'heading': {
        'options': [
            {'model': 'paragraph', 'title': 'Paragraph', 'class': 'ck-heading_paragraph'},
            {'model': 'heading1', 'view': 'h1', 'title': 'Heading 1', 'class': 'ck-heading_heading1'},
            {'model': 'heading2', 'view': 'h2', 'title': 'Heading 2', 'class': 'ck-heading_heading2'},
            {'model': 'heading3', 'view': 'h3', 'title': 'Heading 3', 'class': 'ck-heading_heading3'}
        ]
    }
},
    'list': {
        'properties': {
            'styles': 'true',
            'startIndex': 'true',
            'reversed': 'true',
        }
    }
}

# Define a constant in settings.py to specify file upload permissions
CKEDITOR_5_FILE_UPLOAD_PERMISSION = "staff"  #

if platform.system() == 'Linux':
    CSRF_TRUSTED_ORIGINS = ["http://admin.gk-polus.ru", "https://admin.gk-polus.ru"]
else:
    pass

APPEND_SLASH=True



# SITE_URL = 'http://localhost:8000'
SITE_URL = "https://admin.gk-polus.ru"

# Сколько товаров одной категории можно держать в сравнении.
COMPARE_MAX_PER_CATEGORY = 10

# YOOKASSA_SHOP_ID = '1091046'
YOOKASSA_SHOP_ID = '1097575'
# YOOKASSA_SECRET_KEY = 'live_7bASMe2sVr7k9UJ2KZG2rGviOis9QrUFzpH9Ep7JiRM'
YOOKASSA_SECRET_KEY = 'test_6wKU5_HnglUH0OmKO1XCDFBVxQUjsbYt-4k6-DisTwU'


from yookassa import Configuration, Webhook
class SettingsConfig(AppConfig):
    name = 'settings'
    def ready(self):
        self.setup_webhook()
    def setup_webhook(self):
        # Настройка конфигурации
        Configuration.account_id = '1097575'  # Замените на ваш идентификатор магазина
        Configuration.secret_key = 'test_6wKU5_HnglUH0OmKO1XCDFBVxQUjsbYt-4k6-DisTwU'  # Ваш секретный ключ
        # Настройка вебхука
        webhook_events = [
            {"event": "payment.succeeded", "url": "https://admin.gk-polus.ru/api/callback/"},
            {"event": "payment.canceled", "url": "https://admin.gk-polus.ru/api/callback/"},
            {"event": "payment.waiting_for_capture", "url": "https://admin.gk-polus.ru/api/callback/"},
            # Добавьте другие события по мере необходимости
        ]
        for event in webhook_events:
            try:
                response = Webhook.add(event)
                print(f"Webhook для события {event['event']} настроен с ответом: {response}")
            except Exception as e:
                print(f"Ошибка при настройке вебхука для события {event['event']}: {e}")







USE_X_FORWARDED_HOST = True
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'no-reply@gk-polus.ru')
EMAIL_HOST = os.getenv('EMAIL_HOST', '')
if EMAIL_HOST:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
    EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '')
    EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
    EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS', 'True') == 'True'
    EMAIL_USE_SSL = os.getenv('EMAIL_USE_SSL', 'False') == 'True'
    EMAIL_TIMEOUT = int(os.getenv('EMAIL_TIMEOUT', '20'))
else:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

BACKUP_ROOT = os.getenv('BACKUP_ROOT', str(BASE_DIR / 'db_backups'))
BACKUP_KEEP = int(os.getenv('BACKUP_KEEP', '10'))