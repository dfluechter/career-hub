from datetime import datetime
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from applications.models import Application

from .models import JobCategory, JobOffer, JobStatus

class JobListViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="testuser",
            password="testpassword",
        )

        cls.developer_job = JobOffer.objects.create(
            title="Python Developer",
            company="Test Company",
            location="Lippstadt",
            category=JobCategory.SOFTWARE_DEVELOPER,
            source="test",
            source_mailbox="test@example.com",
            source_message_id="test-dev-001",
            received_at=timezone.now(),
        )

        cls.data_job = JobOffer.objects.create(
            title="Data Analyst",
            company="Data Company",
            location="Paderborn",
            category=JobCategory.DATA_ANALYST,
            source="test",
            source_mailbox="second@example.com",
            source_message_id="test-data-001",
            received_at=timezone.now(),

        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_job_list_requires_login(self):
        self.client.logout()

        response = self.client.get(
            reverse("jobs:list")
        )

        self.assertEqual(response.status_code, 302)

    def test_job_detail_displays_job(self):
        response = self.client.get(
            reverse(
                "jobs:detail",
                args=[self.developer_job.pk],
            )
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            response.context["job"],
            self.developer_job,
        )

        self.assertContains(
            response,
            "Python Developer",
        )

    def test_job_detail_returns_404(self):
        response = self.client.get(
            reverse(
                "jobs:detail",
                args=[999999],
            )
        )

        self.assertEqual(
            response.status_code,
            404,
        )

    def test_category_filter(self):
        response = self.client.get(
            reverse("jobs:list"),
            {
                "category":
                    JobCategory.DATA_ANALYST
            },
        )

        self.assertContains(
            response,
            "Data Analyst",
        )

        self.assertNotContains(
            response,
            "Python Developer",
        )

    def test_search_filter(self):
        response = self.client.get(
            reverse("jobs:list"),
            {"q": "Lippstadt"},
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        jobs = list(
            response.context["page_obj"].object_list
        )

        self.assertIn(
            self.developer_job,
            jobs,
        )

        self.assertNotIn(
            self.data_job,
            jobs,
        )

    def test_status_filter(self):
        self.developer_job.status = JobStatus.SAVED
        self.developer_job.save(update_fields=["status"])

        response = self.client.get(
            reverse("jobs:list"),
            {"status": JobStatus.SAVED},
        )

        self.assertEqual(response.status_code, 200)

        jobs = list(
            response.context["page_obj"].object_list
        )

        self.assertIn(self.developer_job, jobs)
        self.assertNotIn(self.data_job, jobs)

    def test_mailbox_filter(self):
        response = self.client.get(
            reverse("jobs:list"),
            {"mailbox": "test@example.com"},
        )

        self.assertEqual(response.status_code, 200)

        jobs = list(
            response.context["page_obj"].object_list
        )

        self.assertIn(self.developer_job, jobs)
        self.assertNotIn(self.data_job, jobs)

    def test_combined_filters(self):
        response = self.client.get(
            reverse("jobs:list"),
            {
                "q": "Lippstadt",
                "category": JobCategory.SOFTWARE_DEVELOPER,
                "status": JobStatus.NEW,
                "mailbox": "test@example.com",
            },
        )

        self.assertEqual(response.status_code, 200)

        jobs = list(
            response.context["page_obj"].object_list
        )

        self.assertEqual(
            jobs,
            [self.developer_job],
        )

    def test_invalid_category_is_ignored(self):
        response = self.client.get(
            reverse("jobs:list"),
            {"category": "invalid-category"},
        )

        self.assertEqual(response.status_code, 200)

        jobs = list(
            response.context["page_obj"].object_list
        )

        self.assertIn(self.developer_job, jobs)
        self.assertIn(self.data_job, jobs)

    def test_job_detail_requires_login(self):
        self.client.logout()

        response = self.client.get(
            reverse(
                "jobs:detail",
                args=[self.developer_job.pk],
            )
        )

        self.assertEqual(
            response.status_code,
            302,
        )

    def test_status_can_be_updated(self):
        response = self.client.post(
            reverse(
                "jobs:status-update",
                args=[self.developer_job.pk],
            ),
            {
                "status": JobStatus.SAVED,
            },
        )

        self.assertEqual(
            response.status_code,
            302,
        )

        self.developer_job.refresh_from_db()

        self.assertEqual(
            self.developer_job.status,
            JobStatus.SAVED,
        )

    def test_invalid_status_is_rejected(self):
        original_status = self.developer_job.status

        response = self.client.post(
            reverse(
                "jobs:status-update",
                args=[self.developer_job.pk],
            ),
            {
                "status": "invalid-status",
            },
        )

        self.assertEqual(
            response.status_code,
            400,
        )

        self.developer_job.refresh_from_db()

        self.assertEqual(
            self.developer_job.status,
            original_status,
        )

    def test_status_update_rejects_get(self):
        response = self.client.get(
            reverse(
                "jobs:status-update",
                args=[self.developer_job.pk],
            )
        )

        self.assertEqual(
            response.status_code,
            405,
        )


class JobOfferCrudAndArchiveTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="cruduser",
            password="testpassword",
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_create_requires_login(self):
        self.client.logout()
        url = reverse("jobs:create")

        get_response = self.client.get(url)
        post_response = self.client.post(url, {"title": "DevOps Engineer"})

        self.assertEqual(get_response.status_code, 302)
        self.assertIn(reverse("login"), get_response.url)
        self.assertEqual(post_response.status_code, 302)
        self.assertIn(reverse("login"), post_response.url)

    def test_create_get_prefills_manual_source_and_received_at(self):
        response = self.client.get(reverse("jobs:create"))

        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertEqual(form.initial["source"], "manual")
        self.assertTrue(form.initial["received_at"])

    def test_create_manual_job_generates_manual_uuid_and_empty_mailbox(self):
        response = self.client.post(
            reverse("jobs:create"),
            {
                "title": "Senior QA Automation Engineer",
                "company": "Muster Tech GmbH",
                "location": "Lippstadt (Hybrid)",
                "category": JobCategory.SOFTWARE_TESTER,
                "status": JobStatus.SAVED,
                "job_url": "https://example.com/jobs/qa-123",
                "source": "Karriereseite",
                "received_at": "2026-12-16T10:45",
            },
        )

        job = JobOffer.objects.get(title="Senior QA Automation Engineer")
        self.assertRedirects(
            response,
            reverse("jobs:detail", args=[job.pk]),
        )
        self.assertTrue(job.source_message_id.startswith("manual:"))
        self.assertEqual(job.source_mailbox, "")
        self.assertEqual(job.source, "Karriereseite")
        self.assertEqual(job.category, JobCategory.SOFTWARE_TESTER)
        self.assertEqual(job.status, JobStatus.SAVED)
        self.assertEqual(
            job.received_at,
            datetime(2026, 12, 16, 10, 45, tzinfo=ZoneInfo("Europe/Berlin")),
        )

        list_response = self.client.get(reverse("jobs:list"))
        self.assertEqual(list(list_response.context["mailboxes"]), [])

    def test_update_requires_login(self):
        job = JobOffer.objects.create(
            title="Test Job",
            source="linkedin",
            source_mailbox="user@web.de",
            source_message_id="linkedin:123",
            received_at=timezone.now(),
        )
        self.client.logout()

        response = self.client.get(reverse("jobs:update", args=[job.pk]))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_update_imported_job_preserves_mailbox_and_source_message_id(self):
        job = JobOffer.objects.create(
            title="Unordentlicher Titel",
            company="Alt GmbH",
            location="Unbekannt",
            category=JobCategory.OTHER,
            status=JobStatus.NEW,
            source="linkedin",
            source_mailbox="dominik@web.de",
            source_message_id="linkedin:987654321",
            job_url="https://www.linkedin.com/jobs/view/987654321/",
            received_at=timezone.now(),
        )

        response = self.client.post(
            reverse("jobs:update", args=[job.pk]),
            {
                "title": "Python Backend Developer",
                "company": "Neu GmbH",
                "location": "Paderborn",
                "category": JobCategory.SOFTWARE_DEVELOPER,
                "status": JobStatus.SAVED,
                "job_url": "https://www.linkedin.com/jobs/view/987654321/",
                "source": "linkedin",
                "received_at": "2026-12-17T08:30",
            },
        )

        self.assertRedirects(
            response,
            reverse("jobs:detail", args=[job.pk]),
        )

        job.refresh_from_db()
        self.assertEqual(job.title, "Python Backend Developer")
        self.assertEqual(job.company, "Neu GmbH")
        self.assertEqual(job.location, "Paderborn")
        self.assertEqual(job.category, JobCategory.SOFTWARE_DEVELOPER)
        self.assertEqual(job.status, JobStatus.SAVED)
        self.assertEqual(job.source_mailbox, "dominik@web.de")
        self.assertEqual(job.source_message_id, "linkedin:987654321")

    def test_archived_jobs_hidden_by_default_and_visible_with_status_filter(self):
        active_job = JobOffer.objects.create(
            title="Aktive Stelle",
            status=JobStatus.NEW,
            source="manual",
            source_mailbox="",
            source_message_id="manual:active-1",
            received_at=timezone.now(),
        )
        archived_job = JobOffer.objects.create(
            title="Archivierte Stelle",
            status=JobStatus.ARCHIVED,
            source="manual",
            source_mailbox="",
            source_message_id="manual:archived-1",
            received_at=timezone.now(),
        )

        default_response = self.client.get(reverse("jobs:list"))
        default_jobs = list(default_response.context["page_obj"].object_list)
        self.assertIn(active_job, default_jobs)
        self.assertNotIn(archived_job, default_jobs)

        archived_response = self.client.get(
            reverse("jobs:list"),
            {"status": JobStatus.ARCHIVED},
        )
        archived_jobs = list(archived_response.context["page_obj"].object_list)
        self.assertEqual(archived_jobs, [archived_job])

    def test_toggle_archive_requires_login_and_post(self):
        job = JobOffer.objects.create(
            title="Archiv Test",
            source="manual",
            source_mailbox="",
            source_message_id="manual:archive-auth",
            received_at=timezone.now(),
        )
        url = reverse("jobs:toggle-archive", args=[job.pk])

        get_response = self.client.get(url)
        self.assertEqual(get_response.status_code, 405)

        self.client.logout()
        anon_response = self.client.post(url)
        self.assertEqual(anon_response.status_code, 302)
        self.assertIn(reverse("login"), anon_response.url)

    def test_toggle_archive_archives_and_restores_without_and_with_application(self):
        job_without_app = JobOffer.objects.create(
            title="Ohne Bewerbung",
            status=JobStatus.SAVED,
            source="manual",
            source_mailbox="",
            source_message_id="manual:archive-no-app",
            received_at=timezone.now(),
        )
        url_no_app = reverse("jobs:toggle-archive", args=[job_without_app.pk])

        archive_response = self.client.post(url_no_app)
        self.assertRedirects(
            archive_response,
            reverse("jobs:detail", args=[job_without_app.pk]),
        )
        job_without_app.refresh_from_db()
        self.assertEqual(job_without_app.status, JobStatus.ARCHIVED)

        restore_response = self.client.post(url_no_app)
        self.assertRedirects(
            restore_response,
            reverse("jobs:detail", args=[job_without_app.pk]),
        )
        job_without_app.refresh_from_db()
        self.assertEqual(job_without_app.status, JobStatus.NEW)

        job_with_app = JobOffer.objects.create(
            title="Mit Bewerbung",
            status=JobStatus.ARCHIVED,
            source="manual",
            source_mailbox="",
            source_message_id="manual:archive-with-app",
            received_at=timezone.now(),
        )
        Application.objects.create(job=job_with_app)

        self.client.post(
            reverse("jobs:toggle-archive", args=[job_with_app.pk])
        )
        job_with_app.refresh_from_db()
        self.assertEqual(job_with_app.status, JobStatus.PREPARING)

    def test_detail_renders_edit_and_archive_actions_for_manual_job(self):
        job = JobOffer.objects.create(
            title="Direktkontakt Entwickler",
            source="manual",
            source_mailbox="",
            source_message_id="manual:detail-ui-test",
            received_at=timezone.now(),
        )

        response = self.client.get(reverse("jobs:detail", args=[job.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("jobs:update", args=[job.pk]))
        self.assertContains(
            response,
            reverse("jobs:toggle-archive", args=[job.pk]),
        )
        self.assertContains(response, "Stelle archivieren")