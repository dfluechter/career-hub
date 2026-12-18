from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from mail_import.providers.gmail import GmailAuthRequiredError
from mail_import.services.gmail_importer import GmailImportSummary


class GmailImportViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="testuser",
            password="testpassword",
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_job_list_renders_import_form_with_scope_select(self):
        response = self.client.get(reverse("jobs:list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("mail_import:run-gmail"))
        self.assertContains(response, 'name="scope"')
        self.assertContains(response, "provider:xing")
        self.assertContains(response, "provider:linkedin")
        self.assertContains(response, "provider:stepstone")
        self.assertContains(response, "provider:indeed")
        self.assertContains(response, "Gmail-Import starten")

    def test_run_gmail_requires_login(self):
        self.client.logout()
        response = self.client.post(reverse("mail_import:run-gmail"))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_run_gmail_rejects_get(self):
        response = self.client.get(reverse("mail_import:run-gmail"))
        self.assertEqual(response.status_code, 405)

    def test_run_gmail_all_scope_redirects_and_sets_success_message(self):
        with patch(
            "mail_import.views.import_gmail_jobs",
            return_value=GmailImportSummary(
                processed_messages=4,
                extracted_jobs=6,
                created_jobs=5,
                skipped_duplicates=1,
                failed_messages=0,
            ),
        ) as mock_import:
            response = self.client.post(
                reverse("mail_import:run-gmail"),
                {"scope": "all"},
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("jobs:list"))
        _, kwargs = mock_import.call_args
        self.assertFalse(kwargs["interactive"])
        self.assertIsNone(kwargs["provider_key"])
        self.assertFalse(kwargs["jobs_only"])
        self.assertEqual(kwargs["max_results"], 25)

        msgs = [m.message for m in get_messages(response.wsgi_request)]
        self.assertTrue(any("5 neue Stellen importiert" in m for m in msgs))

    def test_run_gmail_supports_jobs_and_provider_scopes(self):
        with patch(
            "mail_import.views.import_gmail_jobs",
            return_value=GmailImportSummary(),
        ) as mock_import:
            self.client.post(
                reverse("mail_import:run-gmail"),
                {"scope": "jobs", "next": "/jobs/?status=new"},
            )
            _, jobs_kwargs = mock_import.call_args
            self.assertTrue(jobs_kwargs["jobs_only"])
            self.assertIsNone(jobs_kwargs["provider_key"])

            response = self.client.post(
                reverse("mail_import:run-gmail"),
                {"scope": "provider:xing", "next": "/jobs/?category=software_tester"},
            )
            _, xing_kwargs = mock_import.call_args
            self.assertFalse(xing_kwargs["jobs_only"])
            self.assertEqual(xing_kwargs["provider_key"], "xing")
            self.assertEqual(response.url, "/jobs/?category=software_tester")

    def test_run_gmail_blocks_external_next_redirect(self):
        with patch(
            "mail_import.views.import_gmail_jobs",
            return_value=GmailImportSummary(),
        ):
            response = self.client.post(
                reverse("mail_import:run-gmail"),
                {"scope": "all", "next": "https://evil.example/phish"},
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("jobs:list"))

    def test_run_gmail_rejects_invalid_scope_without_running_import(self):
        with patch("mail_import.views.import_gmail_jobs") as mock_import:
            response = self.client.post(
                reverse("mail_import:run-gmail"),
                {"scope": "invalid-scope"},
            )

        mock_import.assert_not_called()
        self.assertEqual(response.status_code, 302)
        msgs = [m.message for m in get_messages(response.wsgi_request)]
        self.assertTrue(any("Ungültige Import-Quelle" in m for m in msgs))

    def test_run_gmail_adds_warning_when_failed_messages_present(self):
        with patch(
            "mail_import.views.import_gmail_jobs",
            return_value=GmailImportSummary(
                processed_messages=2,
                extracted_jobs=1,
                created_jobs=1,
                skipped_duplicates=0,
                failed_messages=1,
            ),
        ):
            response = self.client.post(reverse("mail_import:run-gmail"), {"scope": "all"})

        msgs = list(get_messages(response.wsgi_request))
        self.assertEqual(len(msgs), 2)
        self.assertIn("1 E-Mail(s) konnten nicht verarbeitet werden", msgs[1].message)

    def test_run_gmail_handles_auth_required_and_missing_credentials_gracefully(self):
        with patch(
            "mail_import.views.import_gmail_jobs",
            side_effect=GmailAuthRequiredError("Token fehlt, bitte CLI starten."),
        ):
            response = self.client.post(reverse("mail_import:run-gmail"), {"scope": "all"})

        self.assertEqual(response.status_code, 302)
        msgs = [m.message for m in get_messages(response.wsgi_request)]
        self.assertTrue(any("Token fehlt" in m for m in msgs))

        with patch(
            "mail_import.views.import_gmail_jobs",
            side_effect=FileNotFoundError("missing"),
        ):
            response2 = self.client.post(reverse("mail_import:run-gmail"), {"scope": "all"})

        self.assertEqual(response2.status_code, 302)
        msgs2 = [m.message for m in get_messages(response2.wsgi_request)]
        self.assertTrue(any(".secrets-Konfiguration" in m for m in msgs2))
