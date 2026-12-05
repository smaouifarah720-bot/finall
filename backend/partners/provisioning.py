from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import get_password_validators, validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers, status
from rest_framework.response import Response

from accounts.roles import IsAdministrator, Role
from accounts.serializers import candidate_email
from banking.serializers import EligiblePartnerSerializer

from .models import Partner


class PartnerCreateSerializer(serializers.ModelSerializer):
    domains = serializers.ListField(
        child=serializers.CharField(max_length=80), allow_empty=False, max_length=20,
    )
    email = serializers.EmailField(max_length=150, write_only=True)
    password = serializers.CharField(write_only=True, trim_whitespace=False, min_length=8)

    class Meta:
        model = Partner
        fields = ["name", "domains", "email", "password"]

    def validate_email(self, email):
        return candidate_email(email)

    def validate(self, attrs):
        validators = [
            {**entry, "OPTIONS": {**entry.get("OPTIONS", {}), "min_length": 8}}
            if entry["NAME"] == "django.contrib.auth.password_validation.MinimumLengthValidator" else entry
            for entry in settings.AUTH_PASSWORD_VALIDATORS
        ]
        try:
            email = attrs["email"]
            contact = get_user_model()(username=email, email=email)
            validate_password(attrs["password"], user=contact, password_validators=get_password_validators(validators))
        except ValidationError as error:
            raise serializers.ValidationError({"password": error.messages}) from error
        return attrs

    def create(self, validated_data):
        email = validated_data.pop("email")
        password = validated_data.pop("password")
        domains = list(dict.fromkeys(validated_data.pop("domains")))
        try:
            with transaction.atomic():
                contact = get_user_model().objects.create_user(username=email, email=email, password=password)
                contact.groups.add(Group.objects.get_or_create(name=Role.PARTNER)[0])
                return Partner.objects.create(
                    **validated_data, domains=domains, domain=domains[0], contact_user=contact,
                )
        except IntegrityError as error:
            raise serializers.ValidationError("Le nom de société ou l’adresse e-mail est déjà utilisé.") from error


class PartnerCreateView(generics.CreateAPIView):
    serializer_class = PartnerCreateSerializer
    permission_classes = [IsAdministrator]

    @extend_schema(responses={201: EligiblePartnerSerializer})
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(EligiblePartnerSerializer(serializer.save()).data, status=status.HTTP_201_CREATED)
