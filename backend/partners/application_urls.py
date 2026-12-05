from django.urls import path

from .views import (
    PartnerApplicationCVView, PartnerApplicationDecisionView, PartnerApplicationDetailView,
    PartnerApplicationListView,
)


urlpatterns = [
    path("applications/", PartnerApplicationListView.as_view(), name="partner-applications"),
    path("applications/<int:pk>/", PartnerApplicationDetailView.as_view(), name="partner-application-detail"),
    path("applications/<int:pk>/decision/", PartnerApplicationDecisionView.as_view(), name="partner-decision"),
    path("applications/<int:pk>/documents/cv/", PartnerApplicationCVView.as_view(), name="partner-application-cv"),
]
