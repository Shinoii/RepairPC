class UserDomainError(Exception):
    """Base class for user module domain errors."""


class LastAdminProtectedError(UserDomainError):
    """Raised when an action would leave no active administrators."""


class TelegramNotConfiguredError(UserDomainError):
    """Raised when Telegram integration settings are missing or invalid."""


class InvalidTelegramInviteError(UserDomainError):
    """Raised when an invite token is unknown, expired, revoked, or already used."""


class TelegramAlreadyLinkedError(UserDomainError):
    """Raised when the invited user already has a linked Telegram account."""


class TelegramIdAlreadyLinkedError(UserDomainError):
    """Raised when a Telegram ID is already linked to another user."""
