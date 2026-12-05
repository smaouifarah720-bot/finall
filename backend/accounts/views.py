from django.db import IntegrityError, transaction
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .roles import user_role
from .serializers import EmailLoginSerializer, MeSerializer, RegistrationSerializer, SessionSerializer
from .services import create_candidate_account, session_tokens


class LoginView(generics.GenericAPIView):
    serializer_class = EmailLoginSerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    @extend_schema(responses=SessionSerializer)
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        return Response(session_tokens(user))


class RegisterView(generics.GenericAPIView):
    serializer_class = RegistrationSerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    @extend_schema(responses={201: SessionSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                user = create_candidate_account(**serializer.validated_data)
                tokens = session_tokens(user)
        except IntegrityError as error:
            raise ValidationError({"email": ["Cette adresse e-mail est déjà utilisée."]}) from error
        return Response(tokens, status=status.HTTP_201_CREATED)


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses=MeSerializer)
    def get(self, request):
        user = request.user
        return Response({
            "id": user.pk,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "role": user_role(user),
        })
