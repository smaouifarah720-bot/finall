from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from banking.models import AccountOpening


class StatsOverviewTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        users = get_user_model().objects
        self.admin = users.create_user(username="admin", is_staff=True)
        self.agent = users.create_user(username="bank")
        self.agent.groups.add(Group.objects.create(name="bank_agent"))

    def test_admin_receives_aggregates_without_candidate_data(self):
        opened = Application.objects.create(
            first_name="Donnée privée", profile_type=Application.ProfileType.OWNER,
            resume_domain="Finance", status=Application.Status.ACCOUNT_CREATED,
        )
        AccountOpening.objects.create(
            application=opened, status=AccountOpening.Status.CREATED, account_reference="NORIA-DEMO-STATS",
        )
        old = Application.objects.create(
            profile_type=Application.ProfileType.OTHER, resume_domain="Informatique",
        )
        Application.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=30))
        self.client.force_authenticate(self.admin)
        response = self.client.get("/api/stats/overview/")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(
            [payload[key] for key in ("total", "owners", "employment", "accounts_opened")],
            [2, 1, 1, 1],
        )
        self.assertEqual(len(payload["daily_submissions"]), 14)
        self.assertEqual(payload["daily_submissions"][-1], {"date": timezone.localdate().isoformat(), "count": 1})
        self.assertEqual(sum(day["count"] for day in payload["daily_submissions"]), 1)
        self.assertEqual({row["resume_domain"] for row in payload["by_domain"]}, {"Finance", "Informatique"})
        self.assertNotContains(response, "Donnée privée")
        self.assertNotContains(response, "NORIA-DEMO-STATS")

    def test_stats_require_administrator(self):
        self.assertEqual(self.client.get("/api/stats/overview/").status_code, 401)
        self.client.force_authenticate(self.agent)
        self.assertEqual(self.client.get("/api/stats/overview/").status_code, 403)

    def test_admin_can_create_assignable_partner_with_login(self):
        url = "/api/admin/partners/"
        payload = {
            "name": "Société Exemple", "domains": ["Finance", "Commerce"],
            "email": "contact@example.test", "password": "N!7qR4zP",
        }
        self.client.force_authenticate(self.agent)
        self.assertEqual(self.client.post(url, payload, format="json").status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.post(url, {**payload, "password": "N!7qR4z"}, format="json").status_code, 400)
        result = self.client.post(url, payload, format="json")
        self.assertEqual(result.status_code, 201)
        self.assertNotIn("password", result.data)
        self.assertEqual(self.client.post(url, payload, format="json").status_code, 400)
        self.client.force_authenticate(self.agent)
        self.assertEqual(self.client.get("/api/bank/partners/").data["results"][0]["id"], result.data["id"])
        self.client.force_authenticate(None)
        login = self.client.post("/api/auth/login/", {"email": payload["email"], "password": payload["password"]})
        self.assertEqual(login.data["role"], "partner")
