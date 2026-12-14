from email.message import EmailMessage

from django.test import TestCase

from jobs.models import JobOffer
from mail_import.services.gmail_importer import import_gmail_jobs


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
