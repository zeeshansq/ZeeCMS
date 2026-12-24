from pathlib import Path
from django.core.exceptions import ImproperlyConfigured
from .env import env_bool, env_int, env_list, env_str, load_env_file

BASE_DIR = Path(__file__).resolve().parent.parent

# Load active environment file (.env by default; override with ENV_FILE=.env.production)
load_env_file(BASE_DIR / env_str('ENV_FILE', '.env'))

# Core Django settings
DJANGO_ENV = env_str('DJANGO_ENV', 'development')
SECRET_KEY = env_str('DJANGO_SECRET_KEY', 'dev-fallback-secret-key-change-me')
DEBUG = env_bool('DJANGO_DEBUG', False)
ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS', '127.0.0.1,localhost')
CSRF_TRUSTED_ORIGINS = env_list('DJANGO_CSRF_TRUSTED_ORIGINS', '')

# Fail fast if production is started with a placeholder/weak secret key
if DJANGO_ENV.lower() == 'production' and (
    not SECRET_KEY
    or SECRET_KEY.startswith(('REPLACE_WITH_', 'dev-', 'django-insecure-'))
    or len(SECRET_KEY) < 32
):
    raise ImproperlyConfigured(
        'Production DJANGO_SECRET_KEY must be set to a unique random string (32+ chars) in .env.production.'
    )

SHOW_DEMO_CREDENTIALS = env_bool('SHOW_DEMO_CREDENTIALS', DEBUG)

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Local CMS apps
    'apps.accounts.apps.AccountsConfig',
    'apps.core.apps.CoreConfig',
    'apps.departments.apps.DepartmentsConfig',
    'apps.filestore.apps.FilestoreConfig',
    'apps.pages.apps.PagesConfig',
    'apps.navigation.apps.NavigationConfig',
    'apps.news.apps.NewsConfig',
    'apps.audit.apps.AuditConfig',
    'apps.api.apps.ApiConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'apps.core.context_processors.global_portal_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# Database (SQLite by default; switchable to PostgreSQL via .env)
DB_ENGINE = env_str('DB_ENGINE', 'sqlite').lower()
if DB_ENGINE == 'postgresql':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': env_str('DB_NAME', 'pnra_cms'),
            'HOST': env_str('DB_HOST', '127.0.0.1'),
            'PORT': env_str('DB_PORT', '5432'),
            'USER': env_str('DB_USER', ''),
            'PASSWORD': env_str('DB_PASSWORD', ''),
        }
    }
else:
    import os as _os
    _db_name = env_str('DB_NAME', 'db.sqlite3')
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': Path(_db_name) if _os.path.isabs(_db_name) else BASE_DIR / _db_name,
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = env_str('SITE_LANGUAGE_CODE', 'en-pk')
TIME_ZONE = env_str('SITE_TIME_ZONE', 'Asia/Karachi')
USE_I18N = True
USE_TZ = True

# Pakistan Regional Formatting (DD/MM/YYYY, 12-hour PKT, Monday start of week)
FIRST_DAY_OF_WEEK = env_int('SITE_FIRST_DAY_OF_WEEK', 1)
DATE_FORMAT = env_str('SITE_DATE_FORMAT', 'd M Y')
SHORT_DATE_FORMAT = env_str('SITE_SHORT_DATE_FORMAT', 'd/m/Y')
TIME_FORMAT = env_str('SITE_TIME_FORMAT', 'h:i A')
DATETIME_FORMAT = env_str('SITE_DATETIME_FORMAT', 'd M Y, h:i A')
SHORT_DATETIME_FORMAT = env_str('SITE_SHORT_DATETIME_FORMAT', 'd/m/Y h:i A')
DATE_INPUT_FORMATS = ['%d/%m/%Y', '%d-%m-%Y', '%Y-%m-%d']
THOUSAND_SEPARATOR = ','
DECIMAL_SEPARATOR = '.'

import os as _os
STATIC_URL = env_str('STATIC_URL', '/static/')
STATICFILES_DIRS = [BASE_DIR / 'static']
_static_root = env_str('STATIC_ROOT', 'staticfiles')
STATIC_ROOT = Path(_static_root) if _os.path.isabs(_static_root) else BASE_DIR / _static_root

MEDIA_URL = env_str('MEDIA_URL', '/media/')
_media_root = env_str('MEDIA_ROOT', 'media')
MEDIA_ROOT = Path(_media_root) if _os.path.isabs(_media_root) else BASE_DIR / _media_root
ALLOW_DIRECT_MEDIA_SERVING = env_bool('ALLOW_DIRECT_MEDIA_SERVING', False)

LOGIN_URL = '/accounts/login/'
LOGIN_REDIRECT_URL = '/portal/'
LOGOUT_REDIRECT_URL = '/'

# Upload safety & allowlists
MAX_UPLOAD_MB = env_int('MAX_UPLOAD_MB', 50)
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_BYTES
FILE_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_BYTES
ALLOWED_UPLOAD_EXTENSIONS = {
    ext.lower() if ext.startswith('.') else f'.{ext.lower()}'
    for ext in env_list(
        'ALLOWED_UPLOAD_EXTENSIONS',
        '.png,.jpg,.jpeg,.gif,.webp,.pdf,.doc,.docx,.xls,.xlsx,.csv,.ppt,.pptx,.txt,.md,.rtf,.odt,.ods,.odp,.zip',
    )
}
INLINE_SAFE_EXTENSIONS = {
    ext.lower() if ext.startswith('.') else f'.{ext.lower()}'
    for ext in env_list('INLINE_SAFE_EXTENSIONS', '.png,.jpg,.jpeg,.gif,.webp,.pdf,.txt')
}

# Session & HTTP Security
SESSION_COOKIE_AGE = env_int('SESSION_COOKIE_AGE', 28800)
SESSION_COOKIE_SECURE = env_bool('SESSION_COOKIE_SECURE', False)
SESSION_COOKIE_HTTPONLY = env_bool('SESSION_COOKIE_HTTPONLY', True)
SESSION_COOKIE_SAMESITE = env_str('SESSION_COOKIE_SAMESITE', 'Lax')
CSRF_COOKIE_SECURE = env_bool('CSRF_COOKIE_SECURE', False)
CSRF_COOKIE_HTTPONLY = env_bool('CSRF_COOKIE_HTTPONLY', False)
CSRF_COOKIE_SAMESITE = env_str('CSRF_COOKIE_SAMESITE', 'Lax')
X_FRAME_OPTIONS = env_str('X_FRAME_OPTIONS', 'SAMEORIGIN')
SECURE_SSL_REDIRECT = env_bool('SECURE_SSL_REDIRECT', False)
SECURE_HSTS_SECONDS = env_int('SECURE_HSTS_SECONDS', 0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool('SECURE_HSTS_INCLUDE_SUBDOMAINS', False)
SECURE_HSTS_PRELOAD = env_bool('SECURE_HSTS_PRELOAD', False)
SECURE_CONTENT_TYPE_NOSNIFF = env_bool('SECURE_CONTENT_TYPE_NOSNIFF', True)
SECURE_REFERRER_POLICY = env_str('SECURE_REFERRER_POLICY', 'same-origin')
TRUST_X_FORWARDED_FOR = env_bool('TRUST_X_FORWARDED_FOR', False)

# CMS Feature Toggles
AUDIT_LOG_ENABLED = env_bool('AUDIT_LOG_ENABLED', True)
AUDIT_LOG_MAX_DAYS = env_int('AUDIT_LOG_MAX_DAYS', 365)
AUDIT_LOG_DOWNLOADS = env_bool('AUDIT_LOG_DOWNLOADS', False)
PAGE_MAX_REVISIONS = env_int('PAGE_MAX_REVISIONS', 30)
DEFAULT_NEWS_TICKER_SPEED = env_int('DEFAULT_NEWS_TICKER_SPEED', 26)
DEFAULT_NEWS_TICKER_MAX_ITEMS = env_int('DEFAULT_NEWS_TICKER_MAX_ITEMS', 12)
ORG_ADMIN_EMAIL = env_str('ORG_ADMIN_EMAIL', 'admin@pnra.local')
DEFAULT_FROM_EMAIL = env_str('DEFAULT_FROM_EMAIL', 'noreply@pnra.local')

# Email (Django 6.1 MAILERS configuration driven by .env)
_email_backend = env_str('EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend')
if 'smtp' in _email_backend.lower():
    MAILERS = {
        'default': {
            'BACKEND': _email_backend,
            'OPTIONS': {
                'host': env_str('EMAIL_HOST', ''),
                'port': env_int('EMAIL_PORT', 587),
                'use_tls': env_bool('EMAIL_USE_TLS', True),
                'username': env_str('EMAIL_HOST_USER', ''),
                'password': env_str('EMAIL_HOST_PASSWORD', ''),
            },
        },
    }
else:
    MAILERS = {
        'default': {
            'BACKEND': _email_backend,
        },
    }

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Optional reverse-proxy TLS header (enable ONLY behind a trusted proxy that overwrites this header)
if env_bool('USE_X_FORWARDED_PROTO', False):
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Optional session expiry on browser close
SESSION_EXPIRE_AT_BROWSER_CLOSE = env_bool('SESSION_EXPIRE_AT_BROWSER_CLOSE', False)

# Structured Production Logging (console + rotating log file in logs/cms.log)
LOG_DIR = BASE_DIR / env_str('LOG_DIR', 'logs')
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_LEVEL = env_str('DJANGO_LOG_LEVEL', 'INFO').upper()

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'standard': {
            'format': '[{asctime}] {levelname} {name}: {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'standard',
        },
        'file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': str(LOG_DIR / 'cms.log'),
            'maxBytes': 5 * 1024 * 1024,  # 5 MB
            'backupCount': 5,
            'encoding': 'utf-8',
            'formatter': 'standard',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['console', 'file'],
            'level': LOG_LEVEL,
            'propagate': False,
        },
        'django.security': {
            'handlers': ['console', 'file'],
            'level': 'WARNING',
            'propagate': False,
        },
        'apps': {
            'handlers': ['console', 'file'],
            'level': LOG_LEVEL,
            'propagate': False,
        },
    },
}
