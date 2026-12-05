from django.urls import path

from .views import PartnerAssignmentDetailView, PartnerAssignmentListView

urlpatterns = [
    path("assignments/", PartnerAssignmentListView.as_view(), name="assignment-list"),
    path("assignments/<int:pk>/", PartnerAssignmentDetailView.as_view(), name="assignment-detail"),
]