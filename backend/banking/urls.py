from django.urls import path

from .views import (
    BankApplicationAssignView,
    BankApplicationDetailView,
    BankApplicationListView,
    BankApplicationValidateView,
    BankCreditDecisionView,
    BankPartnerListView,
    OwnerRankingView,
)


urlpatterns = [
    path("applications/", BankApplicationListView.as_view(), name="bank-application-list"),
    path("applications/<int:pk>/", BankApplicationDetailView.as_view(), name="bank-application-detail"),
    path("applications/<int:pk>/validate/", BankApplicationValidateView.as_view(), name="bank-application-validate"),
    path("applications/<int:pk>/assign/", BankApplicationAssignView.as_view(), name="bank-application-assign"),
    path("applications/<int:pk>/credit-decision/", BankCreditDecisionView.as_view(), name="bank-credit-decision"),
    path("owners/ranking/", OwnerRankingView.as_view(), name="bank-owner-ranking"),
    path("partners/", BankPartnerListView.as_view(), name="bank-partners"),
]
