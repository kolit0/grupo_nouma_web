import os
from pathlib import Path

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

ALLOWED_HOSTS = ['*']

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = 'django-insecure-h!+zvugc8ec44eq!ne2dwa^s0^$d5jb3qj$ptxf)763uvlibq6'



# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Mis Apps
    'empleados'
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

ROOT_URLCONF = 'project_core.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'templates')],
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

WSGI_APPLICATION = 'project_core.wsgi.application'


# Database
# https://docs.djangoproject.com/en/4.2/ref/settings/#databases

DB_ENGINE = os.environ.get('DB_ENGINE', 'sqlite').strip().lower()

if DB_ENGINE == 'postgresql':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.environ.get('DB_NAME', 'gruponou_crudCarnet'),
            'USER': os.environ.get('DB_USER', 'gruponou_admin'),
            'PASSWORD': os.environ.get('DB_PASSWORD', 'Nouma123.'),
            'HOST': os.environ.get('DB_HOST', 'localhost'),
            'PORT': os.environ.get('DB_PORT', '5432'),
        }
    }
elif DB_ENGINE == 'mysql':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.mysql',
            'NAME': os.environ.get('DB_NAME', 'gruponou_crudCarnet'),
            'USER': os.environ.get('DB_USER', 'gruponou_admin'),
            'PASSWORD': os.environ.get('DB_PASSWORD', ''),
            'HOST': os.environ.get('DB_HOST', 'localhost'),
            'PORT': os.environ.get('DB_PORT', '3306'),
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }


# Password validation
# https://docs.djangoproject.com/en/4.2/ref/settings/#auth-password-validators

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


# Internationalization
# https://docs.djangoproject.com/en/4.2/topics/i18n/

LANGUAGE_CODE = 'es-CO'
TIME_ZONE = 'America/Bogota'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/4.2/howto/static-files/

# En cPanel la aplicación se ejecuta bajo la subruta /Identiti/
if os.path.exists('/home/gruponou/public_html/Identiti'):
    STATIC_URL = '/Identiti/static/'
else:
    STATIC_URL = '/static/'

# Detección inteligente de carpeta static (local en la raíz del proyecto o dentro de la app)
STATIC_CANDIDATES = [
    BASE_DIR.parent.parent / 'static',
    BASE_DIR / 'static',
    BASE_DIR / 'empleados' / 'static',
]
STATICFILES_DIRS = [str(p) for p in STATIC_CANDIDATES if p.is_dir()]

if os.name == 'nt' or not os.path.exists('/home/gruponou/public_html/static/'):
    STATIC_ROOT = BASE_DIR / 'staticfiles'
else:
    STATIC_ROOT = '/home/gruponou/public_html/static/'

ADMIN_MEDIA_PREFIX = '/static/admin/'

# ==============================================================================
# Detección inteligente y unificada de carpeta media (fotos de empleados y QR)
# ==============================================================================
_CPANEL_PUBLIC_MEDIA = Path('/home/gruponou/public_html/media')

def _detect_media_root():
    # 1. Ruta canónica cPanel en producción (public_html/media)
    if _CPANEL_PUBLIC_MEDIA.is_dir():
        return str(_CPANEL_PUBLIC_MEDIA)
    
    # 2. Búsqueda hacia arriba de la raíz web (donde esté index.html y la carpeta media)
    curr = BASE_DIR
    for _ in range(4):
        candidate = curr / 'media'
        if candidate.is_dir() and (curr / 'index.html').exists():
            return str(candidate)
        curr = curr.parent

    # 3. Directorio media en carpeta padre inmediata
    if (BASE_DIR.parent / 'media').is_dir():
        return str(BASE_DIR.parent / 'media')

    # 4. Directorio media dos niveles arriba
    if (BASE_DIR.parent.parent / 'media').is_dir():
        return str(BASE_DIR.parent.parent / 'media')

    # 5. Carpeta media interna del proyecto
    return str(BASE_DIR / 'media')

MEDIA_ROOT = _detect_media_root()
MEDIA_URL = '/media/'

# Default primary key field type
# https://docs.djangoproject.com/en/4.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Configuración de Autenticación de Administrador
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'listar_empleados'
LOGOUT_REDIRECT_URL = 'login'

