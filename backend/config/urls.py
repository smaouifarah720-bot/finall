from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from credit.views import StartupProjectView
from backoffice.stats import StatsOverviewView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/admin/", include("backoffice.urls")),
    path("api/bank/", include("banking.urls")),
    path("api/partner/", include("partners.application_urls")),
    path("api/partners/", include("partners.urls")),
    path("api/interviews/", include("interviews.urls")),
    path("api/notifications/", include("notifications.urls")),
    path("api/applications/", include("applications.urls")),
    path("api/startup-project/", StartupProjectView.as_view(), name="startup-project"),
    path("api/stats/overview/", StatsOverviewView.as_view(), name="stats-overview"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]
