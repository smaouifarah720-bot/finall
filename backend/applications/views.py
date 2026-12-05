from django.db import transaction
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import generics, permissions, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.generics import get_object_or_404
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from accounts.roles import IsCandidate
from accounts.services import session_tokens

from .documents import private_document_response
from .models import Application
from .serializers import (
    ApplicationCreateSerializer, CandidateEventSerializer, MyApplicationSerializer, SubmissionReceiptSerializer,
)


class ApplicationPagination(PageNumberPagination):
    page_size = 20


def candidate_applications(user):
    return Application.objects.filter(user=user)


def candidate_application_details(user):
    return candidate_applications(user).select_related(
        "cv_analysis", "startup_project", "owner_assessment", "interview__partner", "account_opening"
    )


@extend_schema_view(post=extend_schema(
    request=ApplicationCreateSerializer,
    responses={201: SubmissionReceiptSerializer},
    description="Dépôt multipart. Fournir e-mail et mot de passe pour un nouveau compte.",
))
class ApplicationListCreateView(generics.ListCreateAPIView):
    pagination_class = ApplicationPagination
    parser_classes = [MultiPartParser]

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.AllowAny()]
        return [IsCandidate()]

    def get_queryset(self):
        return candidate_application_details(self.request.user)

    def get_serializer_class(self):
        if self.request.method == "POST":
            return ApplicationCreateSerializer
        return MyApplicationSerializer

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        if request.user.is_authenticated and not IsCandidate().has_permission(request, self):
            raise PermissionDenied(IsCandidate.message)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        application = serializer.save()
        tokens = {} if request.user.is_authenticated else session_tokens(application.user)
        return Response(
            {**serializer.data, **tokens},
            status=status.HTTP_201_CREATED,
        )


class MyApplicationView(generics.RetrieveAPIView):
    serializer_class = MyApplicationSerializer
    permission_classes = [IsCandidate]

    def get_object(self):
        application = candidate_application_details(self.request.user).first()
        if application is None:
            raise NotFound("Aucun dossier trouvé pour ce compte.")
        return application


class ApplicationTimelineView(generics.ListAPIView):
    serializer_class = CandidateEventSerializer
    permission_classes = [IsCandidate]
    pagination_class = ApplicationPagination

    def get_queryset(self):
        application = get_object_or_404(candidate_applications(self.request.user), pk=self.kwargs["pk"])
        return application.events.order_by("created_at", "pk")


class CandidateDocumentView(APIView):
    permission_classes = [IsCandidate]

    @extend_schema(
        parameters=[OpenApiParameter("document_type", str, OpenApiParameter.PATH, enum=["cv", "photo"])],
        responses={(200, "application/octet-stream"): OpenApiTypes.BINARY},
    )
    def get(self, request, pk, document_type):
        application = get_object_or_404(candidate_applications(request.user), pk=pk)
        return private_document_response(application, document_type)
