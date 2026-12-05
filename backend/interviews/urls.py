from django.urls import path

from .views import InterviewOutcomeView, InterviewScheduleView


urlpatterns = [
    path("", InterviewScheduleView.as_view(), name="interview-schedule"),
    path("<int:pk>/outcome/", InterviewOutcomeView.as_view(), name="interview-outcome"),
]
