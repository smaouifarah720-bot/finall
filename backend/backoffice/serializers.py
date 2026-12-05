from pathlib import Path

from rest_framework import serializers

from applications.models import Application
from applications.serializers import CandidateCVAnalysisSerializer
from banking.models import AccountOpening
from credit.models import OwnerAssessment
from interviews.models import Interview
from partners.models import PartnerAssignment
from workflow.models import ApplicationEvent


class ApplicationEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApplicationEvent
        fields = ["previous_status", "new_status", "note", "created_at"]
        read_only_fields = fields


class AdminApplicationSerializer(serializers.ModelSerializer):
    email = serializers.SerializerMethodField()
    cv_name = serializers.SerializerMethodField()
    photo_name = serializers.SerializerMethodField()
    owner_score = serializers.IntegerField(required=False, allow_null=True, min_value=0, max_value=100)
    owner_rank = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    credit_decision = serializers.ChoiceField(choices=OwnerAssessment.Decision.choices, required=False)
    partner_name = serializers.CharField(required=False, allow_blank=True, max_length=160)
    partner_decision = serializers.ChoiceField(choices=PartnerAssignment.Decision.choices, required=False)
    interview_at = serializers.DateTimeField(required=False, allow_null=True)
    interview_status = serializers.ChoiceField(choices=Interview.Status.choices, required=False)
    account_status = serializers.ChoiceField(choices=AccountOpening.Status.choices, required=False)
    account_reference = serializers.CharField(required=False, allow_blank=True, max_length=80)
    account_opened_at = serializers.DateTimeField(source="account_opening.opened_at", read_only=True, default=None)
    interview_location = serializers.CharField(source="interview.location", read_only=True, default="")
    events = ApplicationEventSerializer(many=True, read_only=True)
    cv_analysis = CandidateCVAnalysisSerializer(read_only=True)

    class Meta:
        model = Application
        fields = [
            "id", "reference", "first_name", "last_name", "cin", "email",
            "profile_type", "status", "resume_domain", "classification_confidence",
            "cv_name", "photo_name", "cv_analysis", "owner_score", "owner_rank", "credit_decision",
            "partner_name", "partner_decision", "interview_at", "interview_status", "interview_location",
            "account_status", "account_reference", "account_opened_at", "decision_note", "events", "created_at",
        ]
        read_only_fields = [
            "id", "reference", "first_name", "last_name", "cin", "email",
            "profile_type", "classification_confidence", "cv_name", "photo_name",
            "events", "created_at",
        ]

    def get_email(self, application) -> str:
        return application.user.email if application.user_id else ""

    def get_cv_name(self, application) -> str:
        return Path(application.cv.name).name if application.cv else ""

    def get_photo_name(self, application) -> str:
        return Path(application.photo.name).name if application.photo else ""

    def to_representation(self, application):
        result = super().to_representation(application)
        assessment = getattr(application, "owner_assessment", None)
        assignment = getattr(application, "partner_assignment", None)
        interview = getattr(application, "interview", None)
        account = getattr(application, "account_opening", None)
        result.update({
            "owner_score": assessment.score if assessment else None,
            "owner_rank": assessment.rank if assessment else None,
            "credit_decision": assessment.decision if assessment else OwnerAssessment.Decision.PENDING,
            "partner_name": assignment.partner.name if assignment and assignment.partner_id else "",
            "partner_decision": assignment.decision if assignment else PartnerAssignment.Decision.PENDING,
            "interview_at": interview.scheduled_at if interview else None,
            "interview_status": interview.status if interview else Interview.Status.NOT_SCHEDULED,
            "account_status": account.status if account else AccountOpening.Status.NOT_STARTED,
            "account_reference": account.account_reference if account else "",
        })
        return result

    def update(self, instance, validated_data):
        owner_values = {
            key.removeprefix("owner_"): validated_data.pop(key)
            for key in ("owner_score", "owner_rank")
            if key in validated_data
        }
        application = super().update(instance, validated_data)
        if owner_values:
            OwnerAssessment.objects.update_or_create(application=application, defaults=owner_values)
        application.refresh_from_db()
        return application
