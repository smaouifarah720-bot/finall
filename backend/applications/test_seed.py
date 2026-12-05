from io import StringIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.roles import Role, user_role
from banking.models import AccountOpening
from notifications.models import ApplicationNotification
from partners.models import Partner

from .models import Application, CVAnalysis


class DemoSeedTests(TestCase):
    def test_create_accounts_documents_and_repeat_without_duplicates(self):
        password = "Verger!Depistage6782!"
        users = get_user_model().objects
        existing_contact = users.create_user(username="existing-contact")
        existing = Partner.objects.create(name="Société existante", contact_user=existing_contact, domain="Finance")
        with (
            TemporaryDirectory() as directory,
            override_settings(MEDIA_ROOT=directory),
            patch.dict(os.environ, {"NORIA_DEMO_PASSWORD": password}),
        ):
            first = StringIO()
            call_command("seed_demo", stdout=first)
            self.assertNotIn(password, first.getvalue())
            self.assertEqual(users.filter(email__endswith="@noria.test").count(), 15)
            self.assertTrue(users.get(email="admin@noria.test").is_superuser)
            self.assertEqual(user_role(users.get(email="banque@noria.test")), Role.BANK_AGENT)
            self.assertEqual(Partner.objects.exclude(pk=existing.pk).count(), 3)
            self.assertFalse(existing.assignments.exists())
            self.assertEqual(Application.objects.count(), 10)
            self.assertEqual(CVAnalysis.objects.count(), 10)
            self.assertEqual(AccountOpening.objects.filter(status=AccountOpening.Status.CREATED).count(), 2)
            self.assertFalse(ApplicationNotification.objects.filter(channel=ApplicationNotification.Channel.EMAIL).exists())
            files_before = {path.relative_to(directory) for path in Path(directory).rglob("*") if path.is_file()}
            self.assertEqual(len(files_before), 20)

            job = Application.objects.get(user__email="candidat03@noria.test")
            self.assertEqual(job.status, Application.Status.INTERVIEW_SCHEDULED)
            self.assertLess(job.interview.scheduled_at, timezone.now())
            statuses = dict(Application.objects.values_list("pk", "status"))
            events_before = sum(application.events.count() for application in Application.objects.all())
            second = StringIO()
            call_command("seed_demo", stdout=second)
            self.assertIn("0 nouveau", second.getvalue())
            self.assertEqual(dict(Application.objects.values_list("pk", "status")), statuses)
            self.assertEqual(sum(application.events.count() for application in Application.objects.all()), events_before)
            self.assertEqual(files_before, {path.relative_to(directory) for path in Path(directory).rglob("*") if path.is_file()})

    def test_requires_password_from_environment(self):
        with patch.dict(os.environ, {"NORIA_DEMO_PASSWORD": ""}):
            with self.assertRaisesMessage(CommandError, "Définissez NORIA_DEMO_PASSWORD"):
                call_command("seed_demo")
        self.assertFalse(get_user_model().objects.exists())

    def test_existing_account_is_never_promoted_by_seed(self):
        email = "admin@noria.test"
        user = get_user_model().objects.create_user(username=email, email=email)
        with patch.dict(os.environ, {"NORIA_DEMO_PASSWORD": "Verger!Depistage6782!"}):
            with self.assertRaisesMessage(CommandError, "un rôle ou un accès différent"):
                call_command("seed_demo")
        user.refresh_from_db()
        self.assertFalse(user.is_staff)
        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertFalse(Application.objects.exists())
