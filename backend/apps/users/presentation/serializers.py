from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.users.domain.roles import ROLE_CHOICES, UserRole
from apps.users.infrastructure.models import User


class UserSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    telegram_linked = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "full_name",
            "role",
            "is_active",
            "telegram_id",
            "telegram_linked",
            "date_joined",
        )
        read_only_fields = fields

    def get_telegram_linked(self, obj: User) -> bool:
        return obj.telegram_id is not None


class LoginSerializer(serializers.Serializer):  # type: ignore[type-arg]
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False, write_only=True)

    def validate_email(self, value: str) -> str:
        return value.strip().lower()


class UserCreateSerializer(serializers.Serializer):  # type: ignore[type-arg]
    email = serializers.EmailField()
    full_name = serializers.CharField(max_length=255, allow_blank=True, required=False, default="")
    role = serializers.ChoiceField(choices=ROLE_CHOICES, default=UserRole.EXECUTOR.value)
    password = serializers.CharField(trim_whitespace=False, write_only=True)

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("Пользователь с таким email уже существует.")
        return normalized

    def validate(self, attrs: dict[str, object]) -> dict[str, object]:
        email = str(attrs["email"])
        full_name = str(attrs.get("full_name", ""))
        password = str(attrs["password"])
        try:
            validate_password(password, user=User(email=email, full_name=full_name))
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from exc
        return attrs


class UserUpdateSerializer(serializers.Serializer):  # type: ignore[type-arg]
    full_name = serializers.CharField(max_length=255, allow_blank=True, required=False)
    role = serializers.ChoiceField(choices=ROLE_CHOICES, required=False)
    is_active = serializers.BooleanField(required=False)

    def validate(self, attrs: dict[str, object]) -> dict[str, object]:
        if not attrs:
            raise serializers.ValidationError("Нужно передать хотя бы одно поле для изменения.")
        return attrs
