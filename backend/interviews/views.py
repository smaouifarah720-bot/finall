from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.response import Response

from partners.permissions import IsPartnerUser
from partners.services import assigned_to

from .models import Interview
from .serializers import InterviewOutcomeSerializer, InterviewScheduleSerializer, InterviewSerializer
from .services import record_interview_outcome, schedule_interview


class InterviewScheduleView(generics.GenericAPIView):
    serializer_class = InterviewScheduleSerializer
    permission_classes = [IsPartnerUser]

    @extend_schema(responses={200: InterviewSerializer, 201: InterviewSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        interview, first_schedule = schedule_interview(actor=request.user, **serializer.validated_data)
        return Response(
            InterviewSerializer(interview).data,
            status=status.HTTP_201_CREATED if first_schedule else status.HTTP_200_OK,
        )


class InterviewOutcomeView(generics.GenericAPIView):
    serializer_class = InterviewOutcomeSerializer
    permission_classes = [IsPartnerUser]

    def get_queryset(self):
        return Interview.objects.filter(
            application_id__in=assigned_to(self.request.user).values("application_id")
        )

    @extend_schema(responses=InterviewSerializer)
    def post(self, request, pk):
        interview = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        interview = record_interview_outcome(interview=interview, actor=request.user, **serializer.validated_data)
        return Response(InterviewSerializer(interview).data)
