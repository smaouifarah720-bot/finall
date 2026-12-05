from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from applications.documents import private_document_response
from applications.views import ApplicationPagination
from .permissions import IsPartnerUser
from .serializers import PartnerAssignmentSerializer, PartnerDecisionSerializer
from .services import assigned_to, record_partner_decision


class PartnerAssignmentListView(generics.ListAPIView):
    serializer_class = PartnerAssignmentSerializer
    permission_classes = [IsPartnerUser]

    def get_queryset(self):
        return assigned_to(self.request.user).select_related(
            "application__interview__partner", "application__cv_analysis", "partner",
        ).order_by("-assigned_at", "-pk")


class PartnerAssignmentDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = PartnerAssignmentSerializer
    permission_classes = [IsPartnerUser]
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        return assigned_to(self.request.user).select_related(
            "application__interview__partner", "application__cv_analysis", "partner",
        )

    def perform_update(self, serializer):
        serializer.instance = record_partner_decision(
            application_id=serializer.instance.application_id,
            actor=self.request.user,
            **serializer.validated_data,
        )


class PartnerApplicationListView(PartnerAssignmentListView):
    pagination_class = ApplicationPagination


class PartnerApplicationDetailView(generics.RetrieveAPIView):
    serializer_class = PartnerAssignmentSerializer
    permission_classes = [IsPartnerUser]
    lookup_field = "application_id"
    lookup_url_kwarg = "pk"

    def get_queryset(self):
        return assigned_to(self.request.user).select_related(
            "application__interview__partner", "application__cv_analysis", "partner",
        )


class PartnerApplicationCVView(APIView):
    permission_classes = [IsPartnerUser]

    @extend_schema(responses={(200, "application/octet-stream"): OpenApiTypes.BINARY})
    def get(self, request, pk):
        assignment = generics.get_object_or_404(
            assigned_to(request.user).select_related("application"), application_id=pk,
        )
        return private_document_response(assignment.application, "cv")


class PartnerApplicationDecisionView(generics.GenericAPIView):
    serializer_class = PartnerDecisionSerializer
    permission_classes = [IsPartnerUser]

    @extend_schema(responses=PartnerAssignmentSerializer)
    def post(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment = record_partner_decision(
            application_id=pk, actor=request.user, **serializer.validated_data,
        )
        return Response(PartnerAssignmentSerializer(assignment).data)
