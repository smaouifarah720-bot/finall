from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework_simplejwt.tokens import RefreshToken

from .roles import user_role


def validate_candidate_password(password, *, email, first_name, last_name):
    user = get_user_model()(
        username=email,
        first_name=first_name,
        last_name=last_name,
    )
    validate_password(password, user=user)


def create_candidate_account(*, email, password, first_name, last_name):
    return get_user_model().objects.create_user(
        username=email,
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
    )


def session_tokens(user):
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh), "role": user_role(user)}
