from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from applications.models import Application


class AuthenticationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.registration = {
            "email": "new-candidate@example.com",
            "password": "Pivoine!Verger831!",
            "first_name": "Noor",
            "last_name": "Test",
            "role": "admin",
            "is_staff": True,
        }

    def test_registration_cannot_grant_privileged_role(self):
        result = self.client.post("/api/auth/register/", self.registration, format="json")
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.data["role"], "user")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {result.data['access']}")
        me = self.client.get("/api/auth/me/")
        self.assertEqual(me.data["email"], self.registration["email"])
        self.assertEqual(me.data["role"], "user")
        self.assertEqual(self.client.get("/api/admin/applications/").status_code, 403)
        duplicate = self.client.post("/api/auth/register/", self.registration, format="json")
        self.assertEqual(duplicate.status_code, 400)

    def test_refresh_rotates_and_logout_revokes_refresh(self):
        result = self.client.post("/api/auth/register/", self.registration, format="json")
        refresh = {"refresh": result.data["refresh"]}
        tokens = self.client.post("/api/auth/refresh/", refresh, format="json")
        self.assertEqual(tokens.status_code, 200)
        self.assertNotEqual(tokens.data["refresh"], refresh["refresh"])
        self.assertEqual(self.client.post("/api/auth/refresh/", refresh).status_code, 401)
        rotated = {"refresh": tokens.data["refresh"]}
        self.assertEqual(self.client.post("/api/auth/logout/", rotated).status_code, 200)
        self.assertEqual(self.client.post("/api/auth/refresh/", rotated).status_code, 401)

    def test_refresh_token_is_not_an_access_token(self):
        result = self.client.post("/api/auth/register/", self.registration, format="json")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {result.data['refresh']}")
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def test_bank_permission_is_limited_and_resolved_again_after_group_change(self):
        user = get_user_model().objects.create_user(username="operator")
        group = Group.objects.create(name="bank_agent")
        user.groups.add(group)
        application = Application.objects.create(
            profile_type=Application.ProfileType.OTHER, status=Application.Status.ANALYZED
        )
        token = RefreshToken.for_user(user).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(self.client.get("/api/auth/me/").data["role"], "bank_agent")
        self.assertEqual(self.client.get("/api/admin/applications/").status_code, 200)
        self.assertEqual(self.client.get("/api/partners/assignments/").status_code, 403)
        self.assertEqual(self.client.get("/api/applications/mine/").status_code, 403)
        endpoint = f"/api/admin/applications/{application.pk}/"
        self.assertEqual(
            self.client.patch(endpoint, {"account_status": "created"}, format="json").status_code, 400
        )
        self.assertEqual(
            self.client.patch(endpoint, {"status": "bank_pending"}, format="json").status_code, 200
        )
        user.groups.remove(group)
        self.assertEqual(self.client.get("/api/admin/applications/").status_code, 403)
