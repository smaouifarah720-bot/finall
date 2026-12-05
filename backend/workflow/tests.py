from django.core.exceptions import ValidationError
from django.test import TestCase

from applications.models import Application
from workflow.services import transition_application


Status = Application.Status
Profile = Application.ProfileType


class WorkflowTests(TestCase):
    def make_application(self, profile):
        return Application.objects.create(profile_type=profile)

    def advance(self, application, *statuses):
        for status in statuses:
            transition_application(application, status=status)
        self.assertEqual(application.events.count(), len(statuses))
        self.assertEqual(application.events.latest("pk").new_status, statuses[-1])
        application.refresh_from_db()
        self.assertEqual(application.status, statuses[-1])

    def test_employment_path(self):
        self.advance(
            self.make_application(Profile.OTHER), Status.ANALYZED, Status.BANK_PENDING,
            Status.PARTNER_ASSIGNMENT, Status.PARTNER_REVIEW, Status.PARTNER_ACCEPTED,
            Status.INTERVIEW_SCHEDULED, Status.ACCEPTED, Status.ACCOUNT_CREATED,
        )

    def test_credit_path(self):
        self.advance(
            self.make_application(Profile.OWNER), Status.ANALYZED, Status.OWNER_ASSESSMENT,
            Status.CREDIT_APPROVED, Status.ACCOUNT_CREATED,
        )

    def test_credit_refusal_is_final(self):
        application = self.make_application(Profile.OWNER)
        self.advance(application, Status.ANALYZED, Status.OWNER_ASSESSMENT, Status.CREDIT_DECLINED)
        with self.assertRaises(ValidationError):
            transition_application(application, status=Status.ACCOUNT_CREATED)
        self.assertEqual(application.events.count(), 3)

    def test_invalid_profile_and_skipped_step(self):
        application = self.make_application(Profile.OTHER)
        with self.assertRaises(ValidationError):
            transition_application(application, status=Status.PARTNER_REVIEW)
        self.advance(application, Status.ANALYZED)
        with self.assertRaises(ValidationError):
            transition_application(application, status=Status.OWNER_ASSESSMENT)
        self.assertEqual(application.events.count(), 1)

    def test_retry_with_stale_instance_does_not_duplicate_history(self):
        application = self.make_application(Profile.OTHER)
        stale = Application.objects.get(pk=application.pk)
        self.advance(application, Status.ANALYZED)
        transition_application(stale, status=Status.ANALYZED)
        self.assertEqual(stale.status, Status.ANALYZED)
        self.assertEqual(stale.events.count(), 1)
