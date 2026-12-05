from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.exceptions import ValidationError as APIValidationError
from rest_framework.views import APIView

from applications.models import Application
from applications.documents import private_document_response
from accounts.roles import IsBankOperator, Role, user_role
from banking.models import AccountOpening
from credit.models import OwnerAssessment
from interviews.models import Interview
from partners.models import PartnerAssignment
from workflow.services import transition_application
from .serializers import AdminApplicationSerializer


class ApplicationListView(generics.ListAPIView):
    queryset = Application.objects.select_related(
        "user", "cv_analysis", "owner_assessment", "partner_assignment__partner", "interview", "account_opening"
    ).prefetch_related("events")
    serializer_class = AdminApplicationSerializer
    permission_classes = [IsBankOperator]


class ApplicationDetailView(generics.RetrieveUpdateAPIView):
    queryset = Application.objects.select_related(
        "user", "cv_analysis", "owner_assessment", "partner_assignment__partner", "interview", "account_opening"
    ).prefetch_related("events")
    serializer_class = AdminApplicationSerializer
    permission_classes = [IsBankOperator]

    @transaction.atomic
    def perform_update(self, serializer):
        serializer.instance = Application.objects.select_for_update().get(pk=serializer.instance.pk)
        if user_role(self.request.user) == Role.BANK_AGENT:
            self.validate_bank_changes(serializer.instance, serializer.validated_data)
        self.reserve_workflow_actions(serializer.instance, serializer.validated_data)
        requested_status = serializer.validated_data.pop("status", None)
        application = serializer.save()
        if requested_status is not None:
            try:
                transition_application(
                    application,
                    status=requested_status,
                    actor=self.request.user,
                    note=application.decision_note,
                )
            except ValidationError as error:
                raise APIValidationError({"status": error.messages}) from error

    @staticmethod
    def reserve_workflow_actions(application, changes):
        status = changes.get("status", application.status)
        managed_statuses = {
            Application.Status.OWNER_ASSESSMENT, Application.Status.PARTNER_ASSIGNMENT,
            Application.Status.CREDIT_APPROVED, Application.Status.CREDIT_DECLINED,
            Application.Status.PARTNER_ACCEPTED, Application.Status.PARTNER_DECLINED,
            Application.Status.INTERVIEW_SCHEDULED, Application.Status.INTERVIEW_COMPLETE,
            Application.Status.ACCEPTED, Application.Status.REJECTED,
            Application.Status.ACCOUNT_OPENING, Application.Status.ACCOUNT_CREATED,
        }
        if status != application.status and status in managed_statuses:
            raise APIValidationError({"status": ["Utilisez la route dédiée à cette action."]})

        if "partner_name" in changes:
            assignment = getattr(application, "partner_assignment", None)
            current_name = assignment.partner.name if assignment and assignment.partner_id else ""
            if changes.pop("partner_name") != current_name:
                raise APIValidationError({"partner_name": ["Utilisez la route bancaire d’affectation."]})
        if "credit_decision" in changes:
            assessment = getattr(application, "owner_assessment", None)
            current_decision = assessment.decision if assessment else OwnerAssessment.Decision.PENDING
            if changes.pop("credit_decision") != current_decision:
                raise APIValidationError({"credit_decision": ["Utilisez la route bancaire de décision crédit."]})
        if hasattr(application, "startup_project"):
            assessment = application.owner_assessment
            for field, current in {"owner_score": assessment.score, "owner_rank": assessment.rank}.items():
                if field in changes and changes.pop(field) != current:
                    raise APIValidationError({field: ["Ce résultat est calculé à partir du dossier startup."]})

        assignment = getattr(application, "partner_assignment", None)
        interview = getattr(application, "interview", None)
        account = getattr(application, "account_opening", None)
        protected = {
            "partner_decision": assignment.decision if assignment else PartnerAssignment.Decision.PENDING,
            "interview_at": interview.scheduled_at if interview else None,
            "interview_status": interview.status if interview else Interview.Status.NOT_SCHEDULED,
            "account_status": account.status if account else AccountOpening.Status.NOT_STARTED,
            "account_reference": account.account_reference if account else "",
        }
        for field, current in protected.items():
            if field in changes and changes.pop(field) != current:
                raise APIValidationError({field: ["Ce champ est géré par le parcours du dossier."]})

    @staticmethod
    def validate_bank_changes(application, changes):
        allowed_fields = {"status", "resume_domain", "decision_note"}
        allowed_fields.add(
            "credit_decision" if application.profile_type == Application.ProfileType.OWNER else "partner_name"
        )
        forbidden = changes.keys() - allowed_fields
        if forbidden:
            raise APIValidationError({
                field: ["Ce champ ne relève pas de votre rôle pour ce dossier."] for field in sorted(forbidden)
            })
        status = changes.get("status", application.status)
        bank_statuses = {
            Application.Status.ANALYZED, Application.Status.BANK_PENDING,
            Application.Status.PARTNER_ASSIGNMENT, Application.Status.OWNER_ASSESSMENT,
            Application.Status.CREDIT_APPROVED, Application.Status.CREDIT_DECLINED,
        }
        if status != application.status and status not in bank_statuses:
            raise APIValidationError({"status": ["Cette action est hors du périmètre bancaire."]})


class ApplicationDocumentView(APIView):
    permission_classes = [IsBankOperator]

    @extend_schema(
        parameters=[OpenApiParameter("document_type", str, OpenApiParameter.PATH, enum=["cv", "photo"])],
        responses={(200, "application/octet-stream"): OpenApiTypes.BINARY},
    )
    def get(self, request, pk, document_type):
        application = get_object_or_404(Application, pk=pk)
        return private_document_response(application, document_type)
