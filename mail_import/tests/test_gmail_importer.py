from email.message import EmailMessage
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from jobs.models import JobOffer
from mail_import.providers.gmail import GmailAuthRequiredError
from mail_import.services.gmail_importer import (
    GmailImportSummary,
    import_gmail_jobs,
)


class FakeGmailProvider:
    def __init__(self, *, messages_by_query: dict[str, dict[str, bytes]]) -> None:
        self.messages_by_query = messages_by_query
        self.queries_seen: list[tuple[str, int]] = []

    def iter_message_ids(self, *, query: str = "", max_results: int = 25):
        self.queries_seen.append((query, max_results))
        ids = list(self.messages_by_query.get(query, {}).keys())
        return iter(ids[:max_results])

    def get_raw_message(self, message_id: str) -> bytes:
        for mapping in self.messages_by_query.values():
            if message_id in mapping:
                return mapping[message_id]
        raise KeyError(message_id)


def _make_linkedin_mail() -> bytes:
    msg = EmailMessage()
    msg["Subject"] = "Wg: Latchform stellt ein: Software Test Engineer"
    msg["From"] = "dominik@web.de"
    msg["To"] = "dominik@googlemail.com"
    msg["Message-ID"] = "<li-1@web.de>"
    msg["Date"] = "Thu, 03 Dec 2026 11:09:00 +0100"
    msg.set_content(
        '<html><body><a href="https://www.linkedin.com/comm/jobs/view/4496281588/">Software Test Engineer</a><p>Latchform · Köln</p></body></html>',
        subtype="html",
    )
    return msg.as_bytes()


def _make_xing_mail() -> bytes:
    msg = EmailMessage()
    msg["Subject"] = "XING Empfehlungen"
    msg["From"] = "jobs@mail.xing.com"
    msg["Delivered-To"] = "dominik@googlemail.com"
    msg["Message-ID"] = "<xing-1@mail.xing.com>"
    msg["Date"] = "Fri, 04 Dec 2026 07:30:00 +0100"
    msg.set_content(
        '<html><body><a href="https://www.xing.com/jobs/lippstadt-python-dev-100?utm_source=nl">Python Developer</a><p>Acme GmbH · Lippstadt</p></body></html>',
        subtype="html",
    )
    return msg.as_bytes()


def _make_broken_mail() -> bytes:
    msg = EmailMessage()
    msg["Subject"] = "Kaputte Mail ohne Date"
    msg["From"] = "jobs@example.com"
    msg["To"] = "dominik@googlemail.com"
    msg["Message-ID"] = "<broken-1@example.com>"
    msg.set_content("Ohne Date-Header")
    return msg.as_bytes()


class GmailImporterServiceTests(TestCase):
    def test_imports_jobs_across_routes_and_skips_duplicates_on_rerun(self):
        fake = FakeGmailProvider(
            messages_by_query={
                "label:CareerHub/Jobs": {"m-li": _make_linkedin_mail()},
                "label:CareerHub/Newsletter/XING from:jobs@mail.xing.com": {
                    "m-xing": _make_xing_mail(),
                },
            }
        )

        first = import_gmail_jobs(provider_client=fake, max_results=25)
        self.assertEqual(first.processed_messages, 2)
        self.assertEqual(first.extracted_jobs, 2)
        self.assertEqual(first.created_jobs, 2)
        self.assertEqual(first.skipped_duplicates, 0)
        self.assertEqual(first.failed_messages, 0)
        self.assertEqual(JobOffer.objects.count(), 2)

        second = import_gmail_jobs(provider_client=fake, max_results=25)
        self.assertEqual(second.processed_messages, 2)
        self.assertEqual(second.extracted_jobs, 2)
        self.assertEqual(second.created_jobs, 0)
        self.assertEqual(second.skipped_duplicates, 2)
        self.assertEqual(second.failed_messages, 0)
        self.assertEqual(JobOffer.objects.count(), 2)

    def test_fault_tolerant_when_single_message_fails(self):
        fake = FakeGmailProvider(
            messages_by_query={
                "label:CareerHub/Jobs": {
                    "m-bad": _make_broken_mail(),
                    "m-good": _make_linkedin_mail(),
                },
                "label:CareerHub/Newsletter/XING from:jobs@mail.xing.com": {},
            }
        )

        summary = import_gmail_jobs(provider_client=fake)
        self.assertEqual(summary.processed_messages, 2)
        self.assertEqual(summary.extracted_jobs, 1)
        self.assertEqual(summary.created_jobs, 1)
        self.assertEqual(summary.failed_messages, 1)
        self.assertEqual(len(summary.errors), 1)
        self.assertEqual(JobOffer.objects.count(), 1)

    def test_rejects_non_positive_max_results(self):
        with self.assertRaises(ValueError):
            import_gmail_jobs(max_results=0)

    def test_imports_forwarded_stepstone_and_indeed_routes_idempotently(self):
        stepstone_msg = EmailMessage()
        stepstone_msg["Subject"] = "Wg: StepStone Jobs"
        stepstone_msg["From"] = "dominik@web.de"
        stepstone_msg["To"] = "dominik@googlemail.com"
        stepstone_msg["Message-ID"] = "<st-route-1@web.de>"
        stepstone_msg["Date"] = "Thu, 17 Dec 2026 09:00:00 +0100"
        stepstone_msg.set_content(
            '<html><body><a href="https://www.stepstone.de/job/55443322">Python Developer</a><p>Nord AG · Lippstadt</p></body></html>',
            subtype="html",
        )

        indeed_msg = EmailMessage()
        indeed_msg["Subject"] = "Wg: Indeed Jobs"
        indeed_msg["From"] = "dominik@web.de"
        indeed_msg["To"] = "dominik@googlemail.com"
        indeed_msg["Message-ID"] = "<ind-route-1@web.de>"
        indeed_msg["Date"] = "Thu, 17 Dec 2026 09:10:00 +0100"
        indeed_msg.set_content(
            '<html><body><a href="https://de.indeed.com/viewjob?jk=feedface123456">QA Engineer</a><p>Test GmbH · Paderborn</p></body></html>',
            subtype="html",
        )

        fake = FakeGmailProvider(
            messages_by_query={
                "label:CareerHub/Newsletter/StepStone": {"m-st": stepstone_msg.as_bytes()},
                "label:CareerHub/Newsletter/Indeed": {"m-ind": indeed_msg.as_bytes()},
            }
        )

        first = import_gmail_jobs(provider_client=fake)
        self.assertEqual(first.created_jobs, 2)
        self.assertEqual(first.skipped_duplicates, 0)
        self.assertEqual(first.failed_messages, 0)

        second = import_gmail_jobs(provider_client=fake)
        self.assertEqual(second.created_jobs, 0)
        self.assertEqual(second.skipped_duplicates, 2)


class ImportGmailJobsCommandTests(TestCase):
    def test_command_defaults_to_interactive_true(self):
        out = StringIO()
        with patch(
            "mail_import.management.commands.import_gmail_jobs.import_gmail_jobs",
            return_value=GmailImportSummary(processed_messages=1, extracted_jobs=1, created_jobs=1),
        ) as mock_import:
            call_command("import_gmail_jobs", stdout=out)

        _, kwargs = mock_import.call_args
        self.assertTrue(kwargs["interactive"])

    def test_non_interactive_flag_passes_interactive_false(self):
        out = StringIO()
        with patch(
            "mail_import.management.commands.import_gmail_jobs.import_gmail_jobs",
            return_value=GmailImportSummary(processed_messages=1, extracted_jobs=1, created_jobs=1),
        ) as mock_import:
            call_command(
                "import_gmail_jobs",
                "--non-interactive",
                "--provider",
                "stepstone",
                stdout=out,
            )

        _, kwargs = mock_import.call_args
        self.assertFalse(kwargs["interactive"])
        self.assertEqual(kwargs["provider_key"], "stepstone")

    def test_non_interactive_raises_command_error_on_auth_required(self):
        with patch(
            "mail_import.management.commands.import_gmail_jobs.import_gmail_jobs",
            side_effect=GmailAuthRequiredError("OAuth-Token abgelaufen."),
        ):
            with self.assertRaisesMessage(CommandError, "OAuth-Token abgelaufen."):
                call_command("import_gmail_jobs", "--non-interactive")
