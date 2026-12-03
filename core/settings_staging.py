import os

from django.core.exceptions import ImproperlyConfigured

os.environ['DEBUG'] = 'True'
os.environ['ALLOWED_HOSTS'] = '127.0.0.1,localhost,testserver,host.docker.internal'
os.environ['FRONTEND_ORIGINS'] = (
    'http://127.0.0.1:8080,http://localhost:8080'
)

if not os.environ.get('SECRET_KEY'):
    raise ImproperlyConfigured('Set a temporary local SECRET_KEY for staging.')

from .settings import *  # noqa: F403

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    },
}
