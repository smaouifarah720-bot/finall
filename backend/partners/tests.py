from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from applications.models import Application
from workflow.models import ApplicationEvent

from .models import Partner, PartnerAssignment


class PartnerDashboardTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.partner_user = user_model.objects.create_user(
            username="partner@example.com",
            email="partner@example.com",
            password="Soleil!Diplome2026!",
        )
        partner_group, _ = Group.objects.get_or_create(name="partner")
        self.partner_user.groups.add(partner_group)
        self.partner = Partner.objects.create(
            name="Partenaire Démo", contact_user=self.partner_user
        )
        candidate = user_model.objects.create_user(
            username="candidate@example.com",
            email="candidate@example.com",
            password="Soleil!Diplome2026!",
        )
        self.application = Application.objects.create(
            user=candidate,
            first_name="Candidate",
            last_name="Démo",
            cin="AB12345",
            profile_type=Application.ProfileType.OTHER,
            status=Application.Status.PARTNER_ASSIGNMENT,
            cv="applications/cv/demo.txt",
            photo="applications/photos/demo.jpg",
            resume_domain="Informatique",
        )
        self.assignment = PartnerAssignment.objects.create(
            application=self.application,
            partner=self.partner,
            assigned_user=self.partner_user,
        )
        self.client = APIClient()

    def test_partner_sees_only_assigned_minimal_candidate_fields(self):
        self.client.force_authenticate(self.partner_user)

        response = self.client.get("/api/partners/assignments/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["reference"], str(self.application.reference))
        self.assertNotIn("cin", response.data[0])
        self.assertNotIn("photo", response.data[0])

    def test_partner_can_return_a_structured_decision(self):
        self.client.force_authenticate(self.partner_user)

        response = self.client.patch(
            f"/api/partners/assignments/{self.assignment.pk}/",
            {"decision": PartnerAssignment.Decision.ACCEPTED, "note": "Entretien à planifier."},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["decision"], PartnerAssignment.Decision.ACCEPTED)
        self.assertEqual(response.data["application_status"], Application.Status.PARTNER_ACCEPTED)
        self.assertEqual(response.data["note"], "Entretien à planifier.")
        self.assertEqual(ApplicationEvent.objects.count(), 2)
        invalid = self.client.patch(
            f"/api/partners/assignments/{self.assignment.pk}/",
            {"decision": PartnerAssignment.Decision.DECLINED, "note": "Décision invalide."},
            format="json",
        )
        self.assertEqual(invalid.status_code, 400)
        self.assignment.refresh_from_db()
        self.assertEqual(self.assignment.decision, PartnerAssignment.Decision.ACCEPTED)
        self.assertEqual(ApplicationEvent.objects.count(), 2)

    def test_candidate_cannot_open_partner_dashboard(self):
        self.client.force_authenticate(self.application.user)

        response = self.client.get("/api/partners/assignments/")

        self.assertEqual(response.status_code, 403)

    def test_another_partner_cannot_read_or_update_the_assignment(self):
        other_contact = get_user_model().objects.create_user(username="other-partner")
        other_contact.groups.add(Group.objects.get(name="partner"))
        Partner.objects.create(name="Autre société", contact_user=other_contact)
        self.client.force_authenticate(other_contact)

        self.assertEqual(self.client.get("/api/partners/assignments/").data, [])
        response = self.client.patch(
            f"/api/partners/assignments/{self.assignment.pk}/",
            {"decision": PartnerAssignment.Decision.ACCEPTED},
            format="json",
        )
        self.assertEqual(response.status_code, 404)

    def test_partner_can_read_and_download_only_the_assigned_cv(self):
        application = self.application
        endpoint = f"/api/partner/applications/{application.pk}/"
        with TemporaryDirectory() as directory, override_settings(MEDIA_ROOT=directory):
            application.cv.save("candidat-fictif.txt", ContentFile(b"Profil fictif"))
            self.client.force_authenticate(self.partner_user)
            detail = self.client.get(endpoint)
            self.assertEqual(detail.status_code, 200)
            self.assertTrue(detail.data["cv_available"])
            self.assertNotIn("cin", detail.data)
            self.assertNotIn("photo", detail.data)
            file = self.client.get(f"{endpoint}documents/cv/")
            self.assertEqual(file.status_code, 200)
            self.assertEqual(file["Cache-Control"], "private, no-store")
            self.assertEqual(b"".join(file.streaming_content), b"Profil fictif")
            file.close()
            self.assertEqual(self.client.get(f"{endpoint}documents/photo/").status_code, 404)

            self.partner.is_active = False
            self.partner.save(update_fields=["is_active"])
            self.assertEqual(self.client.get(endpoint).status_code, 404)
            self.assertEqual(self.client.get(f"{endpoint}documents/cv/").status_code, 404)
