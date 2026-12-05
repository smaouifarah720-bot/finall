from django.contrib.auth import authenticate, get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from rest_framework import serializers
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

from .roles import Role
from .services import validate_candidate_password


class SessionSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    role = serializers.ChoiceField(choices=[role.value for role in Role])


class MeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    email = serializers.EmailField(allow_blank=True)
    first_name = serializers.CharField(allow_blank=True)
    last_name = serializers.CharField(allow_blank=True)
    role = serializers.ChoiceField(choices=[role.value for role in Role])


def candidate_email(value):
    email = value.strip().lower()
    accounts = get_user_model().objects
    if accounts.filter(email__iexact=email).exists() or accounts.filter(username__iexact=email).exists():
        raise serializers.ValidationError("Un compte existe déjà avec cette adresse e-mail.")
    return email


class RegistrationSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=150)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    first_name = serializers.CharField(max_length=100)
    last_name = serializers.CharField(max_length=100)

    def validate_email(self, value):
        return candidate_email(value)

    def validate(self, attrs):
        try:
            validate_candidate_password(**attrs)
        except ValidationError as error:
            raise serializers.ValidationError({"password": error.messages}) from error
        return attrs


class EmailLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        account = get_user_model().objects.filter(
            email__iexact=attrs["email"].strip()
        ).first()
        user = None
        if account:
            user = authenticate(
                request=self.context.get("request"),
                username=account.get_username(),
                password=attrs["password"],
            )
        if user is None:
            raise serializers.ValidationError("E-mail ou mot de passe incorrect.")
        attrs["user"] = user
        return attrs


class SessionRefreshSerializer(TokenRefreshSerializer):
    @transaction.atomic
    def validate(self, attrs):
        refresh = self.token_class(attrs["refresh"])
        # Serialize rotations of the same token before Simple JWT checks revocation again.
        OutstandingToken.objects.select_for_update().filter(
            jti=refresh[api_settings.JTI_CLAIM]
        ).first()
        try:
            return super().validate(attrs)
        except get_user_model().DoesNotExist as error:
            raise InvalidToken("Le compte n’est plus disponible.") from error
