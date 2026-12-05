from django.db.models import F, Window
from django.db.models.functions import RowNumber
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics
from rest_framework.response import Response

from accounts.roles import IsBankOperator
from applications.models import Application
from applications.views import ApplicationPagination
from credit.models import OwnerAssessment
from credit.serializers import CreditDecisionSerializer, OwnerRankingSerializer
from credit.services import decide_credit

from .serializers import (
    ApplicationAssignmentSerializer,
    ApplicationFilterSerializer,
    ApplicationValidationSerializer,
    BankApplicationDetailSerializer,
    BankApplicationSerializer,
    EligiblePartnerSerializer,
)
from .services import assign_application, eligible_partners, validate_application


def bank_detail_queryset():
    return Application.objects.select_related(
        "user", "cv_analysis", "owner_assessment", "startup_project",
        "partner_assignment__partner", "interview", "account_opening",
    ).prefetch_related("events")


@extend_schema_view(get=extend_schema(parameters=[ApplicationFilterSerializer]))
class BankApplicationListView(generics.ListAPIView):
    permission_classes = [IsBankOperator]
    serializer_class = BankApplicationSerializer
    pagination_class = ApplicationPagination

    def get_queryset(self):
        params = ApplicationFilterSerializer(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        fields = {
            "status": "status", "domain": "resume_domain__iexact", "score": "cv_analysis__score",
            "partner": "partner_assignment__partner__name__icontains",
            "min_score": "cv_analysis__score__gte", "max_score": "cv_analysis__score__lte",
        }
        return Application.objects.select_related("cv_analysis", "partner_assignment__partner").filter(
            **{fields[key]: value for key, value in params.validated_data.items()}
        ).order_by("-created_at", "-pk")


class BankApplicationDetailView(generics.RetrieveAPIView):
    permission_classes = [IsBankOperator]
    serializer_class = BankApplicationDetailSerializer

    def get_queryset(self):
        return bank_detail_queryset()


class BankApplicationActionView(generics.GenericAPIView):
    permission_classes = [IsBankOperator]
    handler = None

    @extend_schema(responses=BankApplicationDetailSerializer)
    def post(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.handler(application_id=pk, actor=request.user, **serializer.validated_data)
        detail = bank_detail_queryset().get(pk=pk)
        return Response(BankApplicationDetailSerializer(detail).data)


class BankApplicationValidateView(BankApplicationActionView):
    serializer_class = ApplicationValidationSerializer
    handler = staticmethod(validate_application)


class BankApplicationAssignView(BankApplicationActionView):
    serializer_class = ApplicationAssignmentSerializer
    handler = staticmethod(assign_application)


class BankCreditDecisionView(BankApplicationActionView):
    serializer_class = CreditDecisionSerializer
    handler = staticmethod(decide_credit)


class OwnerRankingView(generics.ListAPIView):
    permission_classes = [IsBankOperator]
    serializer_class = OwnerRankingSerializer
    pagination_class = ApplicationPagination

    def get_queryset(self):
        ordering = [F("score").desc(), F("application_id").asc()]
        return OwnerAssessment.objects.select_related("application__startup_project").filter(
            application__profile_type=Application.ProfileType.OWNER,
            application__startup_project__isnull=False,
            score__isnull=False,
        ).annotate(computed_rank=Window(expression=RowNumber(), order_by=ordering)).order_by(*ordering)


class BankPartnerListView(generics.ListAPIView):
    permission_classes = [IsBankOperator]
    serializer_class = EligiblePartnerSerializer
    pagination_class = ApplicationPagination

    def get_queryset(self):
        return eligible_partners()
