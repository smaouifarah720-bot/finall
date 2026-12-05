from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from rest_framework.test import APIClient

from applications.models import Application, CVAnalysis
from credit.models import OwnerAssessment
from partners.models import Partner, PartnerAssignment


Status = Application.Status
Profile = Application.ProfileType


class BankWorkflowTests(TestCase):
    def setUp(self):
        self.agent = self.make_user("bank", "bank_agent")
        self.candidate = self.make_user("candidate")
        self.alternative = self.make_partner("Alternative", "Commerce")
        self.inactive = self.make_partner("Inactive", "Finance", active=False)
        self.match = self.make_partner("Finance", "Commerce", domains=["Finance"])
        self.client = APIClient()
        self.client.force_authenticate(self.agent)

    def make_user(self, username, role=None):
        user = get_user_model().objects.create_user(username=username)
        if role:
            user.groups.add(Group.objects.get_or_create(name=role)[0])
        return user

    def make_partner(self, name, domain, *, active=True, domains=None):
        return Partner.objects.create(
            name=name, domain=domain, domains=domains or [], is_active=active,
            contact_user=self.make_user(f"contact-{name}", "partner"),
        )

    def make_application(self, profile=Profile.OTHER, domain="Finance", status=Status.ANALYZED, user=None):
        return Application.objects.create(
            user=user or self.candidate, profile_type=profile, resume_domain=domain, status=status
        )

    def bank_action(self, application, action, data=None):
        self.client.force_authenticate(self.agent)
        return self.client.post(
            f"/api/bank/applications/{application.pk}/{action}/", data or {}, format="json"
        )

    def submit_project(self, application, description="Atelier de transformation de produits locaux"):
        self.client.force_authenticate(self.candidate)
        return self.client.post(
            "/api/startup-project/",
            {
                "application": application.pk, "name": "Atelier", "sector": "Commerce",
                "description": description, "requested_amount": "10000.00",
            },
            format="json",
        )

    def test_validation_auto_assigns_and_agent_can_override_before_decision(self):
        application = self.make_application()
        validation = self.bank_action(application, "validate")
        self.assertEqual(validation.status_code, 200)
        self.assertEqual(validation.data["status"], Status.PARTNER_ASSIGNMENT)
        self.assertEqual(validation.data["partner_name"], self.match.name)
        listing = self.client.get("/api/bank/applications/", {"partner": self.match.name[:3].lower()})
        self.assertEqual([row["id"] for row in listing.data["results"]], [application.pk])
        empty = self.client.get("/api/bank/applications/", {"partner": self.alternative.name})
        self.assertEqual(empty.data["count"], 0)
        self.assertEqual(
            list(application.events.order_by("pk").values_list("new_status", flat=True)),
            [Status.BANK_PENDING, Status.PARTNER_ASSIGNMENT],
        )
        self.assertEqual(
            self.bank_action(application, "assign", {"partner_id": self.inactive.pk}).status_code, 400
        )
        replacement = self.bank_action(application, "assign", {"partner_id": self.alternative.pk})
        self.assertEqual(replacement.data["partner_name"], self.alternative.name)
        assignment = PartnerAssignment.objects.get(application=application)
        self.assertEqual(assignment.assigned_user_id, self.alternative.contact_user_id)
        replay = self.bank_action(application, "validate")
        self.assertEqual(replay.data["partner_name"], self.alternative.name)
        self.assertEqual(application.events.count(), 2)

        assignment.decision = PartnerAssignment.Decision.ACCEPTED
        assignment.save(update_fields=["decision"])
        self.assertEqual(
            self.bank_action(application, "assign", {"partner_id": self.match.pk}).status_code, 400
        )

    def test_review_requires_domain_and_missing_match_stays_pending(self):
        application = self.make_application(status=Status.REVIEW)
        self.assertEqual(self.bank_action(application, "validate").status_code, 400)
        self.assertEqual(self.bank_action(application, "assign", {"partner_id": self.match.pk}).status_code, 400)
        response = self.bank_action(application, "validate", {"domain": "Santé"})
        self.assertEqual(response.data["status"], Status.BANK_PENDING)
        self.assertEqual(response.data["resume_domain"], "Santé")
        self.assertFalse(PartnerAssignment.objects.filter(application=application).exists())
        self.assertEqual(self.bank_action(application, "assign").status_code, 400)

    def test_owner_ranking_and_credit_decision_are_consistent(self):
        short = self.make_application(profile=Profile.OWNER)
        detailed = self.make_application(profile=Profile.OWNER)
        first = self.submit_project(short)
        second = self.submit_project(detailed, "Transformation et distribution de produits locaux " * 10)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertGreater(second.data["score"], first.data["score"])
        self.assertEqual(self.submit_project(short).status_code, 400)
        self.client.force_authenticate(self.agent)
        listing = self.client.get("/api/bank/owners/ranking/").data["results"]
        self.assertEqual([(row["application"], row["rank"]) for row in listing], [(detailed.pk, 1), (short.pk, 2)])

        forbidden = self.client.patch(
            f"/api/admin/applications/{detailed.pk}/",
            {"status": Status.CREDIT_APPROVED, "credit_decision": "approved"}, format="json",
        )
        self.assertEqual(forbidden.status_code, 400)
        response = self.bank_action(detailed, "credit-decision", {"decision": "approved", "note": "Décision test"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], Status.ACCOUNT_CREATED)
        self.assertEqual(response.data["credit_decision"], OwnerAssessment.Decision.APPROVED)
        self.assertEqual(response.data["startup_project"]["id"], second.data["id"])
        self.assertEqual(self.bank_action(detailed, "credit-decision", {"decision": "approved"}).status_code, 200)
        self.assertEqual(self.bank_action(detailed, "credit-decision", {"decision": "declined"}).status_code, 400)
        self.assertEqual(response.data["account_reference"], f"NORIA-DEMO-{detailed.reference.hex.upper()}")
        self.assertIsNotNone(response.data["account_opened_at"])
        self.assertEqual(
            list(detailed.events.order_by("pk").values_list("new_status", flat=True)),
            [Status.OWNER_ASSESSMENT, Status.CREDIT_APPROVED, Status.ACCOUNT_CREATED],
        )
        refused = self.bank_action(short, "credit-decision", {"decision": "declined"})
        self.assertEqual(refused.data["status"], Status.CREDIT_DECLINED)
        self.assertEqual(refused.data["account_reference"], "")

    def test_project_scope_and_application_filters(self):
        foreign = self.make_application(profile=Profile.OWNER, user=self.make_user("other"))
        self.assertEqual(self.submit_project(foreign).status_code, 404)
        employment = self.make_application()
        self.assertEqual(self.submit_project(employment).status_code, 400)
        self.assertEqual(self.client.get("/api/bank/applications/").status_code, 403)
        CVAnalysis.objects.create(application=employment, domain="Finance", score=65)
        self.client.force_authenticate(self.agent)
        filters = {"status": Status.ANALYZED, "domain": "finance", "min_score": 60, "max_score": 70}
        response = self.client.get("/api/bank/applications/", filters)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data["results"]], [employment.pk])
        self.assertEqual(self.client.get("/api/bank/applications/", {"min_score": 101}).status_code, 400)
