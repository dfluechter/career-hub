from datetime import datetime, timezone

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from applications.models import Application
from certificates.models import Certificate, CertificateCategory
from documents.models import Document, DocumentType
from jobs.models import JobCategory, JobOffer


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

