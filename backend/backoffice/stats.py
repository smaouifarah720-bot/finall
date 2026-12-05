from datetime import datetime, time, timedelta

from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.roles import IsAdministrator
from applications.models import Application
from banking.models import AccountOpening


class StatusCountSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Application.Status.choices)
    count = serializers.IntegerField(min_value=0)


class DomainCountSerializer(serializers.Serializer):
    resume_domain = serializers.CharField(allow_blank=True)
    count = serializers.IntegerField(min_value=0)


class DailyCountSerializer(serializers.Serializer):
    date = serializers.DateField()
    count = serializers.IntegerField(min_value=0)


class StatsOverviewSerializer(serializers.Serializer):
    total = serializers.IntegerField(min_value=0)
    owners = serializers.IntegerField(min_value=0)
    employment = serializers.IntegerField(min_value=0)
    accounts_opened = serializers.IntegerField(min_value=0)
    by_status = StatusCountSerializer(many=True)
    by_domain = DomainCountSerializer(many=True)
    daily_submissions = DailyCountSerializer(many=True)


class StatsOverviewView(APIView):
    permission_classes = [IsAdministrator]

    @extend_schema(responses=StatsOverviewSerializer, description="Indicateurs agrégés réservés aux administrateurs.")
    def get(self, request):
        applications = Application.objects.all()
        totals = applications.aggregate(
            total=Count("id"),
            owners=Count("id", filter=Q(profile_type=Application.ProfileType.OWNER)),
            employment=Count("id", filter=Q(profile_type=Application.ProfileType.OTHER)),
            accounts_opened=Count("id", filter=Q(account_opening__status=AccountOpening.Status.CREATED)),
        )
        statuses = applications.values("status").annotate(count=Count("id")).order_by("status")
        domains = applications.values("resume_domain").annotate(count=Count("id")).order_by(
            "-count", "resume_domain",
        )
        calendar_zone = timezone.get_current_timezone()
        today = timezone.localdate()
        first_day = today - timedelta(days=13)
        trend = applications.filter(
            created_at__gte=datetime.combine(first_day, time.min, tzinfo=calendar_zone),
            created_at__lt=datetime.combine(today + timedelta(days=1), time.min, tzinfo=calendar_zone),
        ).annotate(date=TruncDate("created_at", tzinfo=calendar_zone)).values("date").annotate(
            count=Count("id"),
        ).order_by("date")
        daily_counts = {row["date"]: row["count"] for row in trend}
        days = [first_day + timedelta(days=offset) for offset in range(14)]
        return Response({
            **totals,
            "by_status": list(statuses),
            "by_domain": list(domains),
            "daily_submissions": [{"date": day, "count": daily_counts.get(day, 0)} for day in days],
        })
