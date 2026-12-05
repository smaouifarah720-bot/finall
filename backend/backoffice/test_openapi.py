from django.contrib.staticfiles import finders
from django.test import SimpleTestCase
from rest_framework.test import APIClient


class OpenAPITests(SimpleTestCase):
    def test_schema_covers_the_demo_contract(self):
        response = APIClient().get("/api/schema/", HTTP_ACCEPT="application/vnd.oai.openapi+json")
        self.assertEqual(response.status_code, 200)
        schema = response.json()
        paths = schema["paths"]
        for path in (
            "/api/auth/register/", "/api/auth/login/", "/api/auth/refresh/", "/api/auth/me/",
            "/api/applications/", "/api/applications/{id}/timeline/", "/api/startup-project/",
            "/api/bank/applications/", "/api/bank/applications/{id}/assign/",
            "/api/bank/applications/{id}/credit-decision/", "/api/bank/owners/ranking/",
            "/api/partner/applications/", "/api/partner/applications/{id}/decision/",
            "/api/interviews/", "/api/notifications/", "/api/notifications/{id}/read/",
            "/api/stats/overview/",
        ):
            self.assertIn(path, paths)
        self.assertIn("multipart/form-data", paths["/api/applications/"]["post"]["requestBody"]["content"])
        self.assertEqual(paths["/api/stats/overview/"]["get"]["security"], [{"jwtAuth": []}])
        self.assertEqual(schema["components"]["securitySchemes"]["jwtAuth"]["scheme"], "bearer")
        self.assertIn("unread_count", schema["components"]["schemas"]["PaginatedNotificationList"]["properties"])

    def test_swagger_uses_packaged_assets(self):
        response = APIClient().get("/api/docs/")
        self.assertContains(response, "drf_spectacular_sidecar/swagger-ui-dist/swagger-ui-bundle.js")
        self.assertTrue(finders.find("drf_spectacular_sidecar/swagger-ui-dist/swagger-ui-bundle.js"))
