from django.urls import path
from partners.provisioning import PartnerCreateView

from .views import ApplicationDetailView, ApplicationDocumentView, ApplicationListView

urlpatterns = [
    path("partners/", PartnerCreateView.as_view(), name="admin-partner-create"),
    path("applications/", ApplicationListView.as_view(), name="application-list"),
    path("applications/<int:pk>/", ApplicationDetailView.as_view(), name="application-detail"),
    path("applications/<int:pk>/documents/<str:document_type>/", ApplicationDocumentView.as_view(), name="application-document"),
]
