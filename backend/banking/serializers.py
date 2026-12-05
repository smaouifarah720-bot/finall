from rest_framework import serializers

from applications.models import Application
from applications.services.classification import DOMAIN_KEYWORDS
from backoffice.serializers import AdminApplicationSerializer
from credit.serializers import StartupProjectSerializer
from partners.models import Partner


class BankApplicationSerializer(serializers.ModelSerializer):
    cv_score = serializers.IntegerField(source="cv_analysis.score", read_only=True, default=None)
    partner_name = serializers.CharField(source="partner_assignment.partner.name", read_only=True, default=None)

    class Meta:
        model = Application
        fields = [
            "id", "reference", "first_name", "last_name", "profile_type", "status",
            "resume_domain", "cv_score", "partner_name", "created_at",
        ]


class BankApplicationDetailSerializer(AdminApplicationSerializer):
    startup_project = StartupProjectSerializer(read_only=True)

    class Meta(AdminApplicationSerializer.Meta):
        fields = [*AdminApplicationSerializer.Meta.fields, "startup_project"]


class ApplicationFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Application.Status.choices, required=False)
    domain = serializers.CharField(max_length=80, required=False)
    partner = serializers.CharField(max_length=160, required=False)
    score = serializers.IntegerField(min_value=0, max_value=100, required=False)
    min_score = serializers.IntegerField(min_value=0, max_value=100, required=False)
    max_score = serializers.IntegerField(min_value=0, max_value=100, required=False)

    def validate(self, attrs):
        if attrs.get("min_score", 0) > attrs.get("max_score", 100):
            raise serializers.ValidationError({"max_score": "Le maximum doit être supérieur ou égal au minimum."})
        return attrs


class ApplicationValidationSerializer(serializers.Serializer):
    domain = serializers.ChoiceField(choices=[*DOMAIN_KEYWORDS, "Autre"], required=False)


class ApplicationAssignmentSerializer(serializers.Serializer):
    partner_id = serializers.IntegerField(min_value=1, required=False)


class EligiblePartnerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Partner
        fields = ["id", "name", "domain", "domains"]
