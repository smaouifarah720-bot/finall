from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from banking.models import AccountOpening
from partners.models import Partner, PartnerAssignment

from .models import Interview


Status = Application.Status


class InterviewWorkflowTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.candidate = users.create_user(username="candidate")
        self.contact = users.create_user(username="contact")
        self.other_contact = users.create_user(username="another-contact")
        self.admin = users.create_user(username="admin", is_staff=True)
        group = Group.objects.create(name="partner")
        self.contact.groups.add(group)
        self.other_contact.groups.add(group)
        self.partner = Partner.objects.create(name="Atelier partenaire", contact_user=self.contact)
        Partner.objects.create(name="Autre société", contact_user=self.other_contact)
        self.application = Application.objects.create(
            profile_type=Application.ProfileType.OTHER, user=self.candidate, status=Status.PARTNER_ASSIGNMENT,
        )
        PartnerAssignment.objects.create(
            application=self.application, partner=self.partner, assigned_user=self.contact,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.contact)
        self.scheduled_at = timezone.now() + timedelta(days=1)

    def decide(self, decision):
        return self.client.post(
            f"/api/partner/applications/{self.application.pk}/decision/",
            {"decision": decision}, format="json",
        )

    def schedule(self, *, date=None, location="Salle 2"):
        return self.client.post(
            "/api/interviews/",
            {
                "application": self.application.pk,
                "scheduled_at": (date or self.scheduled_at).isoformat(),
                "location": location,
            },
            format="json",
        )

    def outcome(self, interview_id, outcome):
        return self.client.post(
            f"/api/interviews/{interview_id}/outcome/", {"outcome": outcome}, format="json"
        )

    def test_favorable_outcome_opens_exactly_one_account(self):
        listing = self.client.get("/api/partner/applications/").data["results"]
        self.assertEqual(listing[0]["application"], self.application.pk)
        self.assertEqual(self.schedule().status_code, 400)
        self.assertEqual(self.decide("accepted").data["application_status"], Status.PARTNER_ACCEPTED)
        scheduled = self.schedule()
        self.assertEqual(scheduled.status_code, 201)
        interview_id = scheduled.data["id"]
        self.assertEqual(scheduled.data["partner_name"], self.partner.name)
        self.assertEqual(self.schedule().status_code, 200)
        new_date = self.scheduled_at + timedelta(days=1)
        self.assertEqual(self.schedule(date=new_date, location="Salle 3").data["location"], "Salle 3")
        self.assertEqual(self.outcome(interview_id, "favorable").status_code, 400)

        Interview.objects.filter(pk=interview_id).update(scheduled_at=timezone.now() - timedelta(hours=1))
        self.assertEqual(self.outcome(interview_id, "favorable").status_code, 200)
        account = AccountOpening.objects.get(application=self.application)
        self.assertEqual(account.status, AccountOpening.Status.CREATED)
        self.assertIsNotNone(account.opened_at)
        self.assertEqual(self.outcome(interview_id, "favorable").status_code, 200)
        self.assertEqual(self.outcome(interview_id, "unfavorable").status_code, 400)
        self.assertEqual(AccountOpening.objects.filter(application=self.application).count(), 1)
        self.assertEqual(
            list(self.application.events.order_by("pk").values_list("new_status", flat=True)),
            [
                Status.PARTNER_REVIEW, Status.PARTNER_ACCEPTED, Status.INTERVIEW_SCHEDULED,
                Status.ACCEPTED, Status.ACCOUNT_CREATED,
            ],
        )
        self.client.force_authenticate(self.candidate)
        dossier = self.client.get("/api/applications/mine/").data
        self.assertEqual(dossier["account"]["account_reference"], account.account_reference)
        self.assertEqual(dossier["interview"]["location"], "Salle 3")
        self.assertNotIn("note", dossier["interview"])

    def test_unfavorable_outcome_keeps_account_closed(self):
        self.decide("accepted")
        interview_id = self.schedule().data["id"]
        Interview.objects.filter(pk=interview_id).update(scheduled_at=timezone.now() - timedelta(hours=1))
        self.assertEqual(self.outcome(interview_id, "unfavorable").status_code, 200)
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Status.REJECTED)
        self.assertFalse(AccountOpening.objects.filter(application=self.application).exists())

    def test_refusal_before_interview_is_final(self):
        self.assertEqual(self.decide("declined").data["application_status"], Status.PARTNER_DECLINED)
        self.assertEqual(self.decide("accepted").status_code, 400)
        self.assertEqual(self.schedule().status_code, 400)
        self.assertFalse(Interview.objects.filter(application=self.application).exists())

    def test_cross_partner_and_generic_mutations_are_blocked(self):
        self.client.force_authenticate(self.other_contact)
        self.assertEqual(self.decide("accepted").status_code, 404)
        self.assertEqual(self.schedule().status_code, 404)
        self.client.force_authenticate(self.contact)
        self.decide("accepted")
        self.assertEqual(self.schedule(date=timezone.now() - timedelta(minutes=1)).status_code, 400)
        interview_id = self.schedule().data["id"]
        self.client.force_authenticate(self.other_contact)
        self.assertEqual(self.outcome(interview_id, "favorable").status_code, 404)
        self.client.force_authenticate(self.admin)
        response = self.client.patch(
            f"/api/admin/applications/{self.application.pk}/",
            {"account_status": "created", "account_reference": "FAUX"}, format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(AccountOpening.objects.filter(application=self.application).exists())
