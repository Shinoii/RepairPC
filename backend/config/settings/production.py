from config.env import ConfigurationError, get_env

from .base import *

SECRET_KEY = get_env("DJANGO_SECRET_KEY")
if len(SECRET_KEY) < 32:
    raise ConfigurationError("DJANGO_SECRET_KEY must contain at least 32 characters.")

DEBUG = False
