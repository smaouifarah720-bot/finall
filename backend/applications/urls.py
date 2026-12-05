from django.urls import path

from .views import ApplicationListCreateView, ApplicationTimelineView, CandidateDocumentView, MyApplicationView

urlpatterns = [
    path("mine/", MyApplicationView.as_view(), name="my-application"),
    path("", ApplicationListCreateView.as_view(), name="application-create"),
    path("<int:pk>/timeline/", ApplicationTimelineView.as_view(), name="application-timeline"),
    path("<int:pk>/documents/<str:document_type>/", CandidateDocumentView.as_view(), name="candidate-document"),
]
