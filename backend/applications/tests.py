from io import BytesIO
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, TransactionTestCase, override_settings
from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.test import APIClient

from workflow.models import ApplicationEvent
from config.background import executor
from notifications.models import ApplicationNotification

from .models import Application
from .services.analysis import analyze_application
from .services.classification import classify_text, extract_resume_text

TEST_PASSWORD = "Soleil!Diplome2026!"


class ApplicationSubmissionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.media_dir = tempfile.TemporaryDirectory()
        self.settings_override = override_settings(MEDIA_ROOT=self.media_dir.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.addCleanup(self.media_dir.cleanup)
        self.client = APIClient()

    def make_photo(self):
        image_buffer = BytesIO()
        Image.new("RGB", (12, 12), color="green").save(image_buffer, format="JPEG")
        return SimpleUploadedFile(
            "photo.jpg", image_buffer.getvalue(), content_type="image/jpeg"
        )

    def submit(self, cv_content, cv_name="cv.txt"):
        content = cv_content.encode() if isinstance(cv_content, str) else cv_content
        with (
            patch("applications.serializers.enqueue_cv_analysis", side_effect=analyze_application),
            patch("notifications.services.executor.submit"),
            self.captureOnCommitCallbacks(execute=True),
        ):
            return self.client.post(
                "/api/applications/",
                {
                    "email": "candidate@example.com",
                    "password": TEST_PASSWORD,
                    "first_name": "Test",
                    "last_name": "Candidate",
                    "cin": "ab12345",
                    "consent": True,
                    "profile_type": Application.ProfileType.OWNER,
                    "cv": SimpleUploadedFile(cv_name, content, content_type="application/octet-stream"),
                    "photo": self.make_photo(),
                },
                format="multipart",
            )

    def test_submit_classifies_cv_and_does_not_return_identity_fields(self):
        response = self.submit("Finance audit comptabilite")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], Application.Status.SUBMITTED)
        self.assertNotIn("cin", response.data)
        self.assertNotIn("first_name", response.data)
        self.assertNotIn("last_name", response.data)
        self.assertNotIn("email", response.data)
        self.assertNotIn("password", response.data)
        self.assertIn("access", response.data)
        application = Application.objects.get()
        self.assertEqual(application.status, Application.Status.ANALYZED)
        self.assertEqual(application.resume_domain, "Finance")
        self.assertEqual(application.cv_analysis.skills, ["audit", "comptabilite", "finance"])
        self.assertEqual(application.cv_analysis.extracted_text, "Finance audit comptabilite")
        self.assertGreater(application.cv_analysis.score, 0)
        self.assertIsNotNone(application.consent_at)
        self.assertEqual(application.user.email, "candidate@example.com")

    def test_uncertain_classification_is_flagged_for_review(self):
        response = self.submit("Experience professionnelle variee")

        self.assertEqual(response.status_code, 201)
        application = Application.objects.get()
        self.assertEqual(application.resume_domain, "À vérifier")
        self.assertEqual(application.status, Application.Status.REVIEW)
        self.assertEqual(application.cv_analysis.domain, "Autre")

    def test_pdf_extension_with_plain_text_is_rejected(self):
        response = self.submit("contenu", cv_name="cv.pdf")
        self.assertEqual(response.status_code, 400)
        self.assertIn("cv", response.data)
        self.assertEqual(Application.objects.count(), 0)

    def test_invalid_pdf_with_header_is_routed_to_review(self):
        response = self.submit(b"%PDF-1.7\nmissing document\n%%EOF", cv_name="cv.pdf")
        self.assertEqual(response.status_code, 201)
        application = Application.objects.get()
        self.assertEqual(application.status, Application.Status.REVIEW)
        self.assertEqual(application.cv_analysis.extracted_text, "")

    def test_unsupported_cv_extension_is_rejected(self):
        response = self.submit("contenu", cv_name="cv.exe")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Application.objects.count(), 0)

    def test_candidate_can_login_and_only_read_own_application(self):
        registration = self.submit("Finance audit comptabilite")
        self.assertEqual(registration.status_code, 201)

        login = self.client.post(
            "/api/auth/login/",
            {"email": "candidate@example.com", "password": TEST_PASSWORD},
            format="json",
        )

        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.data["role"], "user")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        response = self.client.get("/api/applications/mine/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["reference"], registration.data["reference"])
        self.assertNotIn("cin", response.data)
        self.assertNotIn("extracted_text", response.data["cv_analysis"])

    def test_candidate_can_list_and_download_only_own_data(self):
        submitted = self.submit("Finance audit comptabilite")
        own = Application.objects.get()
        other = Application.objects.create(
            user=get_user_model().objects.create_user(username="other"), profile_type="other"
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {submitted.data['access']}")
        listing = self.client.get("/api/applications/")
        self.assertEqual(listing.data["count"], 1)
        self.assertEqual(listing.data["results"][0]["id"], own.pk)
        timeline = self.client.get(f"/api/applications/{own.pk}/timeline/")
        entries = timeline.data["results"]
        self.assertEqual([entry["new_status"] for entry in entries], ["submitted", "analyzed"])
        self.assertNotIn("note", entries[0])
        file = self.client.get(f"/api/applications/{own.pk}/documents/cv/")
        self.assertEqual(file.status_code, 200)
        self.assertEqual(file["Cache-Control"], "private, no-store")
        self.assertEqual(b"".join(file.streaming_content), b"Finance audit comptabilite")
        file.close()
        self.assertEqual(self.client.get(f"/api/applications/{other.pk}/timeline/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/applications/{other.pk}/documents/cv/").status_code, 404)

    def test_running_analysis_twice_does_not_duplicate_events(self):
        self.submit("Comptabilité et audit")
        application = Application.objects.get()
        analyze_application(application.pk)
        self.assertEqual(application.events.count(), 2)

    def test_candidate_application_requires_authentication_for_status(self):
        response = self.client.get("/api/applications/mine/")

        self.assertEqual(response.status_code, 401)

    def test_registered_candidate_can_submit_without_creating_another_account(self):
        account = self.client.post(
            "/api/auth/register/",
            {
                "email": "candidate@example.com",
                "password": TEST_PASSWORD,
                "first_name": "Test",
                "last_name": "Candidate",
            },
            format="json",
        )
        self.assertEqual(account.status_code, 201)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {account.data['access']}")

        def submit():
            return self.client.post(
                "/api/applications/",
                {
                    "first_name": "Test",
                    "last_name": "Candidate",
                    "cin": "ab12345",
                    "consent": True,
                    "profile_type": Application.ProfileType.OWNER,
                    "cv": SimpleUploadedFile("cv.txt", b"Finance audit comptabilite"),
                    "photo": self.make_photo(),
                },
                format="multipart",
            )

        self.assertEqual(submit().status_code, 201)
        self.assertEqual(submit().status_code, 400)
        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertEqual(Application.objects.count(), 1)

    def test_staff_login_returns_admin_role_and_can_download_cv(self):
        registration = self.submit("Finance audit comptabilite")
        staff_user = get_user_model().objects.create_user(
            username="staff",
            email="staff@example.com",
            password=TEST_PASSWORD,
            is_staff=True,
        )
        login = self.client.post(
            "/api/auth/login/",
            {"email": "staff@example.com", "password": TEST_PASSWORD},
            format="json",
        )

        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.data["role"], "admin")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        response = self.client.get(
            f"/api/admin/applications/{Application.objects.get().id}/documents/cv/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        response.close()

    def test_candidate_cannot_download_private_documents(self):
        registration = self.submit("Finance audit comptabilite")
        application = Application.objects.get()
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {registration.data['access']}"
        )

        response = self.client.get(
            f"/api/admin/applications/{application.id}/documents/cv/"
        )

        self.assertEqual(response.status_code, 403)

    def test_candidate_cannot_access_admin_application_list(self):
        registration = self.submit("Finance audit comptabilite")
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {registration.data['access']}"
        )

        response = self.client.get("/api/admin/applications/")

        self.assertEqual(response.status_code, 403)

    def test_staff_can_edit_workflow_and_status_change_is_logged(self):
        registration = self.submit("Experience professionnelle variee")
        staff_user = get_user_model().objects.create_user(
            username="operations",
            email="operations@example.com",
            password=TEST_PASSWORD,
            is_staff=True,
        )
        token = RefreshToken.for_user(staff_user).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        listing = self.client.get("/api/admin/applications/")
        response = self.client.patch(
            f"/api/admin/applications/{Application.objects.get().id}/",
            {
                "status": Application.Status.ANALYZED,
                "owner_score": 72,
                "decision_note": "Projet transmis pour évaluation.",
            },
            format="json",
        )

        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data[0]["cin"], "AB12345")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["owner_score"], 72)
        self.assertEqual(ApplicationEvent.objects.count(), 3)
        self.assertEqual(response.data["events"][0]["new_status"], Application.Status.ANALYZED)
        self.assertEqual(registration.data["reference"], response.data["reference"])

        invalid = self.client.patch(
            f"/api/admin/applications/{Application.objects.get().id}/",
            {"status": Application.Status.PARTNER_REVIEW, "owner_score": 99},
            format="json",
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(Application.objects.get().owner_assessment.score, 72)
        self.assertEqual(ApplicationEvent.objects.count(), 3)


class ResumeClassificationTests(SimpleTestCase):
    def test_weighted_terms_are_accent_insensitive_and_repetition_does_not_inflate_score(self):
        text = "Développement Python et logiciel"
        baseline = classify_text(text)
        self.assertEqual(baseline.domain, "Informatique")
        self.assertEqual(baseline, classify_text(f"{text} {'Python ' * 200}"))

    def test_tied_domains_are_flagged_for_review(self):
        result = classify_text("finance audit python logiciel")
        self.assertTrue(result.needs_review)
        self.assertEqual(result.domain, "Autre")

    def test_extracts_text_from_pdf_stream(self):
        writer = PdfWriter()
        page = writer.add_blank_page(width=260, height=150)
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})
        })
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 14 Tf 24 100 Td (Finance audit comptabilite) Tj ET")
        page[NameObject("/Contents")] = stream
        buffer = BytesIO()
        writer.write(buffer)
        buffer.seek(0)
        text = extract_resume_text(buffer, "demo.pdf")
        self.assertIn("Finance audit comptabilite", text)
        self.assertEqual(classify_text(text).domain, "Finance")


class BackgroundAnalysisTests(TransactionTestCase):
    def test_cv_is_analyzed_on_background_thread_after_submission(self):
        cache.clear()
        with tempfile.TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            client = APIClient()
            photo = BytesIO()
            Image.new("RGB", (12, 12)).save(photo, format="PNG")
            result = client.post(
                "/api/applications/",
                {
                    "email": "queued@example.com",
                    "password": TEST_PASSWORD,
                    "first_name": "Test",
                    "last_name": "Candidate",
                    "cin": "AB12345",
                    "consent": True,
                    "profile_type": Application.ProfileType.OTHER,
                    "cv": SimpleUploadedFile("sample.txt", b"Python logiciel developpement"),
                    "photo": SimpleUploadedFile("photo.png", photo.getvalue()),
                },
                format="multipart",
            )
            self.assertEqual(result.status_code, 201)
            self.assertEqual(result.data["status"], Application.Status.SUBMITTED)
            # The executor has one worker, so this barrier runs after the queued job.
            executor.submit(lambda: None).result(timeout=10)
            executor.submit(lambda: None).result(timeout=10)
            application = Application.objects.get(pk=result.data["id"])
            self.assertEqual(application.status, Application.Status.ANALYZED)
            self.assertEqual(application.cv_analysis.domain, "Informatique")
            self.assertEqual(application.notifications.filter(channel="email", delivery_status="sent").count(), 2)
