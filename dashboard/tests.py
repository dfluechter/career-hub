from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from applications.models import Application
from certificates.models import Certificate, CertificateCategory
from config.settings import (
    parse_allowed_hosts,
    parse_bool,
    resolve_secret_key,
)
from documents.models import Document, DocumentType
from jobs.models import JobCategory, JobOffer, JobStatus


User = get_user_model()


class DashboardViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="dominik",
            password="secure-password-123",
        )

    def test_dashboard_requires_login(self):
        response = self.client.get(
            reverse("dashboard:index"),
        )

        self.assertEqual(
            response.status_code,
            302,
        )

    def test_dashboard_counts_all_entities_including_certificates(self):
        self.client.force_login(self.user)

        job = JobOffer.objects.create(
            title="Software Test Engineer",
            company="Latchform",
            location="Köln (Remote)",
            category=JobCategory.SOFTWARE_TESTER,
            source="linkedin",
            source_mailbox="dominik.fluechter@web.de",
            source_message_id="linkedin:4496281588",
            job_url="https://www.linkedin.com/jobs/view/4496281588/",
            received_at=datetime(
                2026,
                12,
                3,
                11,
                9,
                tzinfo=timezone.utc,
            ),
        )

        Application.objects.create(
            job=job,
        )

        Document.objects.create(
            title="Lebenslauf Tester",
            document_type=DocumentType.CV,
            file=SimpleUploadedFile(
                "cv.docx",
                b"dummy-docx",
                content_type=(
                    "application/vnd.openxmlformats-"
                    "officedocument.wordprocessingml.document"
                ),
            ),
            active=True,
        )

        Certificate.objects.create(
            title="ISTQB Certified Tester",
            issuer="GASQ",
            category=CertificateCategory.SOFTWARE_TESTING,
            file=SimpleUploadedFile(
                "istqb.pdf",
                b"%PDF-1.4 dummy",
                content_type="application/pdf",
            ),
            active=True,
        )

        response = self.client.get(
            reverse("dashboard:index"),
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            response.context["job_count"],
            1,
        )

        self.assertEqual(
            response.context["application_count"],
            1,
        )

        self.assertEqual(
            response.context["document_count"],
            1,
        )

        self.assertEqual(
            response.context["certificate_count"],
            1,
        )

        self.assertContains(
            response,
            reverse("certificates:list"),
        )

    def test_dashboard_excludes_archived_jobs(self):
        self.client.force_login(self.user)

        active_job = JobOffer.objects.create(
            title="Aktive Python Stelle",
            category=JobCategory.SOFTWARE_DEVELOPER,
            status=JobStatus.NEW,
            source="manual",
            source_mailbox="",
            source_message_id="manual:dashboard-active",
            received_at=datetime(
                2026,
                12,
                10,
                9,
                0,
                tzinfo=timezone.utc,
            ),
        )
        archived_job = JobOffer.objects.create(
            title="Archivierte Python Stelle",
            category=JobCategory.SOFTWARE_DEVELOPER,
            status=JobStatus.ARCHIVED,
            source="manual",
            source_mailbox="",
            source_message_id="manual:dashboard-archived",
            received_at=datetime(
                2026,
                12,
                11,
                9,
                0,
                tzinfo=timezone.utc,
            ),
        )

        response = self.client.get(reverse("dashboard:index"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["job_count"], 1)
        latest_jobs = list(response.context["latest_jobs"])
        self.assertEqual(latest_jobs, [active_job])
        self.assertNotIn(archived_job, latest_jobs)


class ProjectSettingsTests(SimpleTestCase):
    def test_german_localization_and_timezone_are_configured(self):
        self.assertEqual(settings.LANGUAGE_CODE, "de-de")
        self.assertEqual(settings.TIME_ZONE, "Europe/Berlin")

    def test_parse_bool_variants(self):
        self.assertTrue(parse_bool("true"))
        self.assertTrue(parse_bool("1"))
        self.assertTrue(parse_bool("YES"))
        self.assertFalse(parse_bool("false"))
        self.assertFalse(parse_bool("0"))
        self.assertFalse(parse_bool(None, default=False))
        self.assertTrue(parse_bool("invalid", default=True))

    def test_parse_allowed_hosts(self):
        self.assertEqual(
            parse_allowed_hosts(None),
            ["127.0.0.1", "localhost"],
        )
        self.assertEqual(
            parse_allowed_hosts(" 127.0.0.1 , localhost "),
            ["127.0.0.1", "localhost"],
        )

    def test_resolve_secret_key_dev_fallback_and_strict_mode(self):
        self.assertEqual(
            resolve_secret_key("my-secret", debug=False),
            "my-secret",
        )
        self.assertTrue(
            resolve_secret_key("", debug=True).startswith("django-insecure-")
        )
        with self.assertRaises(ImproperlyConfigured):
            resolve_secret_key("", debug=False)

    def test_legacy_artifacts_are_removed(self):
        base_dir = Path(settings.BASE_DIR)
        self.assertFalse(
            (base_dir / "dashboard" / "templates" / "dashboard" / "landing.html").exists()
        )
        self.assertFalse((base_dir / "image.png").exists())
        self.assertFalse((base_dir / "db.sqlite3").exists())

