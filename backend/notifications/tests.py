from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.db import transaction
from django.test import TestCase
from rest_framework.test import APIClient

from applications.models import Application
from workflow.services import record_submission, transition_application

from .models import ApplicationNotification
from .services import deliver_email


Status = Application.Status
Channel = ApplicationNotification.Channel
Delivery = ApplicationNotification.DeliveryStatus


class NotificationTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.candidate = users.create_user(username="candidate", email="candidate@example.com")
        self.other_candidate = users.create_user(username="other", email="other@example.com")
        self.application = Application.objects.create(
            user=self.candidate, profile_type=Application.ProfileType.OTHER,
        )
        self.client = APIClient()

    def test_transition_creates_one_per_channel_and_dispatches_after_commit(self):
        with patch("notifications.services.executor.submit") as enqueue:
            with self.captureOnCommitCallbacks(execute=True):
                transition_application(self.application, status=Status.ANALYZED, note="Note banque confidentielle")
                transition_application(self.application, status=Status.ANALYZED)
                enqueue.assert_not_called()
            enqueue.assert_called_once()

        inbox = self.application.notifications.get(channel=Channel.IN_APP)
        email = self.application.notifications.get(channel=Channel.EMAIL)
        self.assertEqual(inbox.event_id, email.event_id)
        self.assertEqual(inbox.recipient, self.candidate)
        self.assertEqual(inbox.event_key, Status.ANALYZED)
        self.assertEqual(inbox.delivery_status, Delivery.SENT)
        self.assertEqual(email.delivery_status, Delivery.QUEUED)
        self.assertTrue(deliver_email(email.pk))
        self.assertFalse(deliver_email(email.pk))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.candidate.email])
        self.assertNotIn("confidentielle", inbox.message)
        self.assertNotIn("confidentielle", mail.outbox[0].body)
        email.refresh_from_db()
        self.assertEqual(email.delivery_status, Delivery.SENT)
        self.assertIsNotNone(email.sent_at)

    def test_rollback_discards_notification_rows_and_email_callback(self):
        with patch("notifications.services.executor.submit") as enqueue:
            with self.captureOnCommitCallbacks(execute=True):
                with self.assertRaises(RuntimeError), transaction.atomic():
                    transition_application(self.application, status=Status.ANALYZED)
                    raise RuntimeError("Rollback forced by the test")
            enqueue.assert_not_called()
        self.assertFalse(self.application.notifications.exists())
        self.assertFalse(self.application.events.exists())
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Status.SUBMITTED)

    def test_delivery_failure_remains_retryable(self):
        record_submission(self.application)
        email = self.application.notifications.get(channel=Channel.EMAIL)
        with patch("notifications.services.send_mail", side_effect=OSError):
            self.assertFalse(deliver_email(email.pk))
        email.refresh_from_db()
        self.assertEqual(email.delivery_status, Delivery.FAILED)
        self.assertIsNone(email.sent_at)
        self.assertTrue(deliver_email(email.pk))
        self.assertEqual(len(mail.outbox), 1)

    def test_candidate_can_only_read_own_in_app_notifications(self):
        record_submission(self.application)
        transition_application(self.application, status=Status.ANALYZED)
        another = Application.objects.create(
            user=self.other_candidate, profile_type=Application.ProfileType.OWNER,
        )
        record_submission(another)
        other_notification = another.notifications.get(channel=Channel.IN_APP)
        private_email = self.application.notifications.filter(channel=Channel.EMAIL).first()

        self.client.force_authenticate(self.candidate)
        response = self.client.get("/api/notifications/")
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(response.data["unread_count"], 2)
        self.assertEqual(response.data["results"][0]["event_key"], Status.ANALYZED)
        self.assertEqual(self.client.patch(f"/api/notifications/{other_notification.pk}/read/").status_code, 404)
        self.assertEqual(self.client.patch(f"/api/notifications/{private_email.pk}/read/").status_code, 404)
        first_id = response.data["results"][0]["id"]
        result = self.client.patch(f"/api/notifications/{first_id}/read/")
        self.assertEqual(result.status_code, 200)
        self.assertTrue(result.data["read"])
        repeated = self.client.patch(f"/api/notifications/{first_id}/read/")
        self.assertEqual(repeated.data["read_at"], result.data["read_at"])
        self.assertEqual(self.client.get("/api/notifications/?unread=true").data["count"], 1)
        self.assertEqual(self.client.get("/api/notifications/?unread=false").data["unread_count"], 1)
        self.assertEqual(self.client.get("/api/notifications/?unread=bad").status_code, 400)
