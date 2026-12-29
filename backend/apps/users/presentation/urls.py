from django.urls import path

from apps.users.presentation.views import (
    CsrfView,
    LoginView,
    LogoutView,
    MeView,
    TelegramInviteView,
    TelegramUnlinkView,
    UserDetailView,
    UserListCreateView,
)

urlpatterns = [
    path("auth/csrf/", CsrfView.as_view(), name="auth-csrf"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("users/", UserListCreateView.as_view(), name="user-list"),
    path("users/<int:pk>/", UserDetailView.as_view(), name="user-detail"),
    path(
        "users/<int:pk>/telegram-invite/",
        TelegramInviteView.as_view(),
        name="user-telegram-invite",
    ),
    path(
        "users/<int:pk>/telegram-link/",
        TelegramUnlinkView.as_view(),
        name="user-telegram-unlink",
    ),
]
