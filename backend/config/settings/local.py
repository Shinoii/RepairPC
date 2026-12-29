from config.env import get_bool_env, get_env

from .base import *

SECRET_KEY = get_env("DJANGO_SECRET_KEY", "dev-insecure-secret-key-change-me")
DEBUG = get_bool_env("DJANGO_DEBUG", default=True)
SESSION_COOKIE_SECURE = get_bool_env("DJANGO_SECURE_COOKIES", default=False)
CSRF_COOKIE_SECURE = get_bool_env("DJANGO_SECURE_COOKIES", default=False)
