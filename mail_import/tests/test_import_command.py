from io import StringIO
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase

from mail_import.services.gmail_importer import GmailImportSummary


class ImportGmailJobsCommandTests(SimpleTestCase):
    def test_command_runs_with_defaults_and_outputs_summary(self):
        stdout = StringIO()
        stderr = StringIO()

        with patch(
            "mail_import.management.commands.import_gmail_jobs.import_gmail_jobs",
            return_value=GmailImportSummary(
                processed_messages=3,
                extracted_jobs=5,
                created_jobs=4,
                skipped_duplicates=1,
                failed_messages=0,
            ),
        ) as mock_import:
            call_command("import_gmail_jobs", stdout=stdout, stderr=stderr)

        mock_import.assert_called_once()
        _, kwargs = mock_import.call_args
        self.assertEqual(kwargs["max_results"], 25)
        self.assertIsNone(kwargs["provider_key"])
        self.assertFalse(kwargs["jobs_only"])
        self.assertTrue(kwargs["interactive"])
        self.assertIn("4 neu erstellt", stdout.getvalue())
        self.assertEqual(stderr.getvalue(), "")

    def test_command_passes_options_and_prints_warnings_for_failed_messages(self):
        stdout = StringIO()
        stderr = StringIO()

        with patch(
            "mail_import.management.commands.import_gmail_jobs.import_gmail_jobs",
            return_value=GmailImportSummary(
                processed_messages=2,
                extracted_jobs=1,
                created_jobs=1,
                skipped_duplicates=0,
                failed_messages=1,
                errors=("[xing:abc] Keine Stellenangebote im Newsletter erkannt.",),
            ),
        ) as mock_import:
            call_command(
                "import_gmail_jobs",
                "--max-results",
                "10",
                "--provider",
                "xing",
                "--mailbox",
                "fallback@example.com",
                stdout=stdout,
                stderr=stderr,
            )

        _, kwargs = mock_import.call_args
        self.assertEqual(kwargs["max_results"], 10)
        self.assertEqual(kwargs["provider_key"], "xing")
        self.assertEqual(kwargs["default_mailbox"], "fallback@example.com")
        self.assertIn("1 fehlerhafte Mails", stdout.getvalue())
        self.assertIn("Warnung:", stderr.getvalue())

    def test_command_rejects_invalid_max_results(self):
        with self.assertRaises(CommandError):
            call_command("import_gmail_jobs", "--max-results", "0")

    def test_command_propagates_value_error_as_command_error(self):
        with patch(
            "mail_import.management.commands.import_gmail_jobs.import_gmail_jobs",
            side_effect=ValueError("Kombination ungültig"),
        ):
            with self.assertRaisesMessage(CommandError, "Kombination ungültig"):
                call_command("import_gmail_jobs", "--provider", "xing", "--jobs-only")

    def test_command_propagates_missing_credentials_as_command_error(self):
        with patch(
            "mail_import.management.commands.import_gmail_jobs.import_gmail_jobs",
            side_effect=FileNotFoundError("credentials missing"),
        ):
            with self.assertRaisesMessage(CommandError, "credentials missing"):
                call_command("import_gmail_jobs")
