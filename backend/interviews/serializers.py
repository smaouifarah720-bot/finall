from rest_framework import serializers

from .models import Interview


class InterviewSerializer(serializers.ModelSerializer):
    application = serializers.IntegerField(source="application_id", read_only=True)
    partner_name = serializers.CharField(source="partner.name", read_only=True, default=None)

    class Meta:
        model = Interview
        fields = ["id", "application", "scheduled_at", "partner_name", "location", "status"]
        read_only_fields = fields


class InterviewScheduleSerializer(serializers.Serializer):
    application = serializers.IntegerField(source="application_id", min_value=1)
    scheduled_at = serializers.DateTimeField()
    location = serializers.CharField(max_length=240)


class InterviewOutcomeSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=[Interview.Status.FAVORABLE, Interview.Status.UNFAVORABLE])
    note = serializers.CharField(max_length=4_000, allow_blank=True, default="")
