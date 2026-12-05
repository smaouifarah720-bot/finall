from rest_framework import serializers

from .models import OwnerAssessment, StartupProject


class StartupProjectSerializer(serializers.ModelSerializer):
    application = serializers.IntegerField(source="application_id", min_value=1)
    description = serializers.CharField(max_length=4_000)
    score = serializers.IntegerField(source="application.owner_assessment.score", read_only=True)

    class Meta:
        model = StartupProject
        fields = ["id", "application", "name", "sector", "description", "requested_amount", "score"]


class CreditDecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=[
        OwnerAssessment.Decision.APPROVED, OwnerAssessment.Decision.DECLINED,
    ])
    note = serializers.CharField(max_length=4000, allow_blank=True, default="")


class OwnerRankingSerializer(serializers.ModelSerializer):
    rank = serializers.IntegerField(source="computed_rank", read_only=True)
    application = serializers.IntegerField(source="application_id", read_only=True)
    project_name = serializers.CharField(source="application.startup_project.name", read_only=True)
    sector = serializers.CharField(source="application.startup_project.sector", read_only=True)
    requested_amount = serializers.DecimalField(
        source="application.startup_project.requested_amount",
        max_digits=14, decimal_places=2, read_only=True,
    )

    class Meta:
        model = OwnerAssessment
        fields = ["rank", "application", "project_name", "sector", "requested_amount", "score", "decision"]
