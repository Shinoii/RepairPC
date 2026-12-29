from django.db.models import Q, QuerySet
from rest_framework.exceptions import ValidationError

from apps.users.domain.roles import ROLE_CHOICES
from apps.users.infrastructure.models import User

_ORDERING_FIELDS = {"email", "full_name", "role", "is_active", "date_joined"}
_BOOLEAN_VALUES = {"true": True, "1": True, "false": False, "0": False}
_VALID_ROLES = {value for value, _ in ROLE_CHOICES}


def _parse_bool(value: str, field_name: str) -> bool:
    normalized = value.strip().lower()
    if normalized not in _BOOLEAN_VALUES:
        raise ValidationError({field_name: ["Ожидается значение true или false."]})
    return _BOOLEAN_VALUES[normalized]


def apply_user_filters(
    queryset: QuerySet[User],
    *,
    search: str | None,
    role: str | None,
    is_active: str | None,
    ordering: str | None,
) -> QuerySet[User]:
    if search and search.strip():
        term = search.strip()
        queryset = queryset.filter(Q(email__icontains=term) | Q(full_name__icontains=term))

    if role:
        if role not in _VALID_ROLES:
            raise ValidationError({"role": ["Недопустимая роль."]})
        queryset = queryset.filter(role=role)

    if is_active is not None and is_active != "":
        queryset = queryset.filter(is_active=_parse_bool(is_active, "is_active"))

    if ordering:
        fields: list[str] = []
        for raw_field in ordering.split(","):
            field = raw_field.strip()
            if not field:
                continue
            field_name = field[1:] if field.startswith("-") else field
            if field_name not in _ORDERING_FIELDS:
                raise ValidationError({"ordering": ["Недопустимое поле сортировки."]})
            fields.append(field)
        queryset = queryset.order_by(*fields) if fields else queryset.order_by("email")
    else:
        queryset = queryset.order_by("email")

    return queryset
