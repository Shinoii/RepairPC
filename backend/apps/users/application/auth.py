from django.contrib.auth import authenticate
from django.http import HttpRequest

from apps.users.infrastructure.models import User


def authenticate_user(request: HttpRequest, *, email: str, password: str) -> User | None:
    normalized_email = email.strip().lower()
    return authenticate(request, email=normalized_email, password=password)
