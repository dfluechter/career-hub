from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from certificates.models import Certificate, CertificateCategory
from documents.models import Document, DocumentType
from jobs.models import (
    JobCategory,
    JobOffer,
    JobStatus,
)

from .models import (
    Application,
    ApplicationStatus,
)


def make_job(
    *,
    title: str = "Python Developer",
    company: str = "Test Company",
    location: str = "Lippstadt",
    category: str = JobCategory.SOFTWARE_DEVELOPER,
    status: str = JobStatus.NEW,
    message_id: str = "job-msg-1",
) -> JobOffer:
    return JobOffer.objects.create(
        title=title,
        company=company,
        location=location,
        category=category,
        status=status,
        source="test",
        source_mailbox="test@example.com",
        source_message_id=message_id,
        received_at=timezone.now(),
    )


def make_document(
    *,
    title: str,
    document_type: str,
    active: bool = True,
) -> Document:
    return Document.objects.create(
        title=title,
        document_type=document_type,
        file="documents/2026/12/sample.docx",
        active=active,
    )


def make_certificate(
    *,
    title: str,
    issuer: str = "Test Academy",
    category: str = CertificateCategory.SOFTWARE_DEVELOPMENT,
    active: bool = True,
    issued_at: date | None = None,
    expires_at: date | None = None,
) -> Certificate:
    return Certificate.objects.create(
        title=title,
        issuer=issuer,
        category=category,
        file="certificates/2026/12/sample.pdf",
        issued_at=issued_at,
        expires_at=expires_at,
        active=active,
    )


class ApplicationModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.job = make_job(
            message_id="application-model-test",
        )

    def test_application_can_be_created(self):
        application = Application.objects.create(
            job=self.job,
        )

        self.assertEqual(
            application.status,
            ApplicationStatus.PREPARING,
        )

        self.assertEqual(
            application.job,
            self.job,
        )

    def test_application_certificates_and_inactive_attachments_remain_valid(self):
        cv = make_document(
            title="Alter Lebenslauf",
            document_type=DocumentType.CV,
            active=False,
        )
        cover_letter = make_document(
            title="Altes Anschreiben",
            document_type=DocumentType.COVER_LETTER,
            active=False,
        )
        certificate = make_certificate(
            title="Archiviertes Zertifikat",
            active=False,
        )

        application = Application.objects.create(
            job=self.job,
            cv=cv,
            cover_letter=cover_letter,
        )
        application.certificates.add(certificate)

        application.full_clean()

        self.assertEqual(
            list(application.certificates.all()),
            [certificate],
        )


class ApplicationCreateViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="testuser",
            password="testpassword",
        )

        cls.job = make_job(
            title="Software Tester",
            category=JobCategory.SOFTWARE_TESTER,
            message_id="application-view-test",
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_create_application_redirects_to_edit(self):
        response = self.client.post(
            reverse(
                "applications:create",
                args=[self.job.pk],
            )
        )

        application = Application.objects.get(job=self.job)

        self.assertRedirects(
            response,
            reverse(
                "applications:update",
                args=[application.pk],
            ),
        )

        self.job.refresh_from_db()

        self.assertEqual(
            self.job.status,
            JobStatus.PREPARING,
        )

    def test_application_is_not_duplicated(self):
        application = Application.objects.create(
            job=self.job,
        )

        response = self.client.post(
            reverse(
                "applications:create",
                args=[self.job.pk],
            )
        )

        self.assertRedirects(
            response,
            reverse(
                "applications:update",
                args=[application.pk],
            ),
        )

        self.assertEqual(
            Application.objects.filter(
                job=self.job,
            ).count(),
            1,
        )

    def test_create_requires_login(self):
        self.client.logout()

        response = self.client.post(
            reverse(
                "applications:create",
                args=[self.job.pk],
            )
        )

        self.assertEqual(
            response.status_code,
            302,
        )
        self.assertIn(
            reverse("login"),
            response.url,
        )


class ApplicationUpdateViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="edituser",
            password="testpassword",
        )

    def setUp(self):
        self.client.force_login(self.user)
        self.job = make_job(
            title="Backend Engineer",
            company="Acme GmbH",
            location="Paderborn",
            status=JobStatus.PREPARING,
            message_id="application-update-job",
        )
        self.application = Application.objects.create(
            job=self.job,
        )

    def test_update_requires_login(self):
        self.client.logout()
        url = reverse("applications:update", args=[self.application.pk])

        get_response = self.client.get(url)
        post_response = self.client.post(url, {"status": ApplicationStatus.READY})

        self.assertEqual(get_response.status_code, 302)
        self.assertIn(reverse("login"), get_response.url)
        self.assertEqual(post_response.status_code, 302)
        self.assertIn(reverse("login"), post_response.url)

    def test_update_get_shows_only_active_unassigned_options_and_groups_certificates(self):
        active_cv = make_document(
            title="Aktiver CV",
            document_type=DocumentType.CV,
            active=True,
        )
        inactive_cv = make_document(
            title="Inaktiver CV",
            document_type=DocumentType.CV,
            active=False,
        )
        active_cl = make_document(
            title="Aktives Anschreiben",
            document_type=DocumentType.COVER_LETTER,
            active=True,
        )
        inactive_cl = make_document(
            title="Inaktives Anschreiben",
            document_type=DocumentType.COVER_LETTER,
            active=False,
        )
        dev_cert = make_certificate(
            title="Django Pro",
            issuer="JetBrains",
            category=CertificateCategory.SOFTWARE_DEVELOPMENT,
            active=True,
        )
        expired_cert = make_certificate(
            title="Legacy Cloud",
            issuer="Cloud Corp",
            category=CertificateCategory.CLOUD_DEVOPS,
            active=True,
            expires_at=timezone.localdate() - timedelta(days=5),
        )
        inactive_cert = make_certificate(
            title="Verstecktes Zertifikat",
            category=CertificateCategory.AI,
            active=False,
        )

        response = self.client.get(
            reverse("applications:update", args=[self.application.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, active_cv.title)
        self.assertNotContains(response, inactive_cv.title)
        self.assertContains(response, active_cl.title)
        self.assertNotContains(response, inactive_cl.title)
        self.assertContains(response, dev_cert.title)
        self.assertContains(response, expired_cert.title)
        self.assertContains(response, "Abgelaufen")
        self.assertNotContains(response, inactive_cert.title)

        grouped = response.context["grouped_certificates"]
        self.assertEqual(
            [group["category_value"] for group in grouped],
            [
                CertificateCategory.SOFTWARE_DEVELOPMENT,
                CertificateCategory.CLOUD_DEVOPS,
            ],
        )

    def test_update_preserves_currently_assigned_inactive_attachments(self):
        inactive_cv = make_document(
            title="Historischer CV",
            document_type=DocumentType.CV,
            active=False,
        )
        inactive_cl = make_document(
            title="Historisches Anschreiben",
            document_type=DocumentType.COVER_LETTER,
            active=False,
        )
        inactive_cert = make_certificate(
            title="Historisches Zertifikat",
            category=CertificateCategory.SOFTWARE_TESTING,
            active=False,
        )

        self.application.cv = inactive_cv
        self.application.cover_letter = inactive_cl
        self.application.save()
        self.application.certificates.add(inactive_cert)

        url = reverse("applications:update", args=[self.application.pk])
        get_response = self.client.get(url)

        self.assertContains(get_response, "Historischer CV (inaktiv)")
        self.assertContains(get_response, "Historisches Anschreiben (inaktiv)")
        self.assertContains(get_response, "Historisches Zertifikat")
        self.assertContains(get_response, "Inaktiv")

        post_response = self.client.post(
            url,
            {
                "status": ApplicationStatus.INTERVIEW,
                "cv": inactive_cv.pk,
                "cover_letter": inactive_cl.pk,
                "certificates": [inactive_cert.pk],
                "submitted_at": "",
                "notes": "Einladung zum Erstgespräch erhalten.",
            },
        )

        self.assertRedirects(post_response, reverse("applications:list"))

        self.application.refresh_from_db()
        self.assertEqual(self.application.status, ApplicationStatus.INTERVIEW)
        self.assertEqual(self.application.cv, inactive_cv)
        self.assertEqual(self.application.cover_letter, inactive_cl)
        self.assertEqual(
            list(self.application.certificates.all()),
            [inactive_cert],
        )
        self.assertEqual(
            self.application.notes,
            "Einladung zum Erstgespräch erhalten.",
        )

    def test_update_saves_fields_and_manual_submitted_at_without_changing_job_status(self):
        cv = make_document(title="CV 2026", document_type=DocumentType.CV)
        cl = make_document(title="Anschreiben 2026", document_type=DocumentType.COVER_LETTER)
        cert_a = make_certificate(
            title="ISTQB Foundation",
            category=CertificateCategory.SOFTWARE_TESTING,
        )
        cert_b = make_certificate(
            title="AWS Practitioner",
            category=CertificateCategory.CLOUD_DEVOPS,
        )

        response = self.client.post(
            reverse("applications:update", args=[self.application.pk]),
            {
                "status": ApplicationStatus.SUBMITTED,
                "cv": cv.pk,
                "cover_letter": cl.pk,
                "certificates": [cert_a.pk, cert_b.pk],
                "submitted_at": "2026-12-15T14:30",
                "notes": "Per Karriereportal eingereicht.",
            },
        )

        self.assertRedirects(response, reverse("applications:list"))

        self.application.refresh_from_db()
        self.job.refresh_from_db()

        self.assertEqual(self.application.status, ApplicationStatus.SUBMITTED)
        self.assertEqual(self.application.cv, cv)
        self.assertEqual(self.application.cover_letter, cl)
        self.assertCountEqual(
            list(self.application.certificates.all()),
            [cert_a, cert_b],
        )
        self.assertEqual(self.application.notes, "Per Karriereportal eingereicht.")

        expected_dt = datetime(
            2026,
            12,
            15,
            14,
            30,
            tzinfo=ZoneInfo("Europe/Berlin"),
        )
        self.assertEqual(self.application.submitted_at, expected_dt)

        # ADR-007: JobOffer.status bleibt unverändert
        self.assertEqual(self.job.status, JobStatus.PREPARING)

    def test_update_auto_sets_submitted_at_when_status_is_submitted_and_blank(self):
        before = timezone.now()

        response = self.client.post(
            reverse("applications:update", args=[self.application.pk]),
            {
                "status": ApplicationStatus.SUBMITTED,
                "cv": "",
                "cover_letter": "",
                "submitted_at": "",
                "notes": "",
            },
        )

        after = timezone.now()

        self.assertRedirects(response, reverse("applications:list"))

        self.application.refresh_from_db()
        self.assertIsNotNone(self.application.submitted_at)
        self.assertGreaterEqual(self.application.submitted_at, before)
        self.assertLessEqual(self.application.submitted_at, after)

    def test_update_preserves_existing_submitted_at_on_later_status_change(self):
        original_submitted_at = datetime(
            2026,
            12,
            10,
            9,
            15,
            tzinfo=ZoneInfo("Europe/Berlin"),
        )
        self.application.status = ApplicationStatus.SUBMITTED
        self.application.submitted_at = original_submitted_at
        self.application.save()

        response = self.client.post(
            reverse("applications:update", args=[self.application.pk]),
            {
                "status": ApplicationStatus.INTERVIEW,
                "cv": "",
                "cover_letter": "",
                "submitted_at": "2026-12-10T09:15",
                "notes": "Technisches Gespräch vereinbart.",
            },
        )

        self.assertRedirects(response, reverse("applications:list"))
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, ApplicationStatus.INTERVIEW)
        self.assertEqual(self.application.submitted_at, original_submitted_at)

    def test_update_respects_safe_next_url_and_blocks_external_redirect(self):
        job_detail_url = reverse("jobs:detail", args=[self.job.pk])
        edit_url = reverse("applications:update", args=[self.application.pk])

        get_response = self.client.get(f"{edit_url}?next={job_detail_url}")
        self.assertContains(get_response, "Zurück zum Stellenangebot")

        post_response = self.client.post(
            edit_url,
            {
                "status": ApplicationStatus.READY,
                "next": job_detail_url,
            },
        )
        self.assertRedirects(post_response, job_detail_url)

        unsafe_response = self.client.post(
            edit_url,
            {
                "status": ApplicationStatus.READY,
                "next": "https://evil.example/phish",
            },
        )
        self.assertRedirects(unsafe_response, reverse("applications:list"))

    def test_update_invalid_post_preserves_selected_certificates(self):
        cert = make_certificate(
            title="Python Expert",
            category=CertificateCategory.SOFTWARE_DEVELOPMENT,
        )

        response = self.client.post(
            reverse("applications:update", args=[self.application.pk]),
            {
                "status": ApplicationStatus.READY,
                "certificates": [str(cert.pk)],
                "submitted_at": "kein-datum",
            },
        )

        self.assertEqual(response.status_code, 200)
        grouped = response.context["grouped_certificates"]
        self.assertTrue(grouped[0]["items"][0]["is_selected"])

    def test_job_detail_contains_application_edit_link_with_next(self):
        job_detail_url = reverse("jobs:detail", args=[self.job.pk])
        edit_url = reverse("applications:update", args=[self.application.pk])

        response = self.client.get(job_detail_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bewerbung bearbeiten")
        self.assertContains(response, f"{edit_url}?next=")


class ApplicationListViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="listuser",
            password="testpassword",
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_list_requires_login(self):
        self.client.logout()

        response = self.client.get(reverse("applications:list"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_list_displays_certificates_pdf_links_notes_and_actions(self):
        job = make_job(
            title="QA Engineer",
            company="Quality AG",
            location="Bielefeld",
            message_id="list-display-job",
        )
        cert = make_certificate(
            title="ISTQB CTFL",
            category=CertificateCategory.SOFTWARE_TESTING,
        )
        application = Application.objects.create(
            job=job,
            status=ApplicationStatus.SUBMITTED,
            notes="Kontaktperson: Frau Muster. Rückmeldung bis Freitag.",
        )
        application.certificates.add(cert)

        response = self.client.get(reverse("applications:list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ISTQB CTFL")
        self.assertContains(
            response,
            reverse("certificates:download", args=[cert.pk]),
        )
        self.assertContains(
            response,
            "Kontaktperson: Frau Muster.",
        )
        self.assertContains(
            response,
            reverse("applications:update", args=[application.pk]),
        )
        self.assertContains(
            response,
            reverse("applications:delete", args=[application.pk]),
        )

    def test_list_filters_by_query_and_status_and_ignores_invalid_status(self):
        job_a = make_job(
            title="Python Developer",
            company="Alpha GmbH",
            location="Lippstadt",
            message_id="filter-job-a",
        )
        job_b = make_job(
            title="Data Analyst",
            company="Beta AG",
            location="Dortmund",
            message_id="filter-job-b",
        )
        app_a = Application.objects.create(
            job=job_a,
            status=ApplicationStatus.SUBMITTED,
            notes="Direktkontakt über Empfehlung",
        )
        app_b = Application.objects.create(
            job=job_b,
            status=ApplicationStatus.INTERVIEW,
            notes="Vorstellungsgespräch am Montag",
        )

        list_url = reverse("applications:list")

        by_status = self.client.get(list_url, {"status": ApplicationStatus.INTERVIEW})
        self.assertEqual(list(by_status.context["applications"]), [app_b])

        by_notes = self.client.get(list_url, {"q": "Empfehlung"})
        self.assertEqual(list(by_notes.context["applications"]), [app_a])

        by_invalid_status = self.client.get(list_url, {"status": "ungueltig"})
        self.assertEqual(by_invalid_status.status_code, 200)
        self.assertEqual(by_invalid_status.context["application_count"], 2)

        no_match = self.client.get(list_url, {"q": "NichtVorhandenXYZ"})
        self.assertEqual(no_match.context["application_count"], 0)
        self.assertContains(no_match, "Filter zurücksetzen")


class ApplicationDeleteViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="deleteuser",
            password="testpassword",
        )

    def setUp(self):
        self.client.force_login(self.user)
        self.job = make_job(
            title="Support Specialist",
            status=JobStatus.PREPARING,
            message_id="delete-app-job",
        )
        self.application = Application.objects.create(job=self.job)

    def test_delete_requires_login(self):
        self.client.logout()

        response = self.client.post(
            reverse("applications:delete", args=[self.application.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)
        self.assertTrue(Application.objects.filter(pk=self.application.pk).exists())

    def test_delete_requires_post(self):
        response = self.client.get(
            reverse("applications:delete", args=[self.application.pk])
        )

        self.assertEqual(response.status_code, 405)
        self.assertTrue(Application.objects.filter(pk=self.application.pk).exists())

    def test_delete_removes_application_without_changing_job_status(self):
        response = self.client.post(
            reverse("applications:delete", args=[self.application.pk])
        )

        self.assertRedirects(response, reverse("applications:list"))
        self.assertFalse(Application.objects.filter(pk=self.application.pk).exists())

        self.job.refresh_from_db()
        self.assertEqual(self.job.status, JobStatus.PREPARING)
