from rest_framework import serializers

from applications.serializers import CandidateCVAnalysisSerializer
from interviews.serializers import InterviewSerializer

from .models import PartnerAssignment


class PartnerAssignmentSerializer(serializers.ModelSerializer):
    application = serializers.IntegerField(source="application_id", read_only=True)
    interview = InterviewSerializer(source="application.interview", read_only=True)
    note = serializers.CharField(max_length=4_000, required=False, allow_blank=True)
    cv_analysis = CandidateCVAnalysisSerializer(source="application.cv_analysis", read_only=True)
    cv_available = serializers.SerializerMethodField()
    reference = serializers.UUIDField(source="application.reference", read_only=True)
    first_name = serializers.CharField(source="application.first_name", read_only=True)
    last_name = serializers.CharField(source="application.last_name", read_only=True)
    profile_type = serializers.CharField(source="application.profile_type", read_only=True)
    domain = serializers.CharField(source="application.resume_domain", read_only=True)
    application_status = serializers.CharField(source="application.status", read_only=True)
    partner_name = serializers.CharField(source="partner.name", read_only=True)

    class Meta:
        model = PartnerAssignment
        fields = [
            "id",
            "application",
            "interview",
            "cv_analysis",
            "cv_available",
            "reference",
            "first_name",
            "last_name",
            "profile_type",
            "domain",
            "application_status",
            "partner_name",
            "decision",
            "assigned_at",
            "note",
        ]
        read_only_fields = ["id", "assigned_at"]

    def get_cv_available(self, assignment) -> bool:
        return bool(assignment.application.cv)


class PartnerDecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=PartnerAssignment.Decision.choices)
    note = serializers.CharField(max_length=4_000, required=False, allow_blank=True)
