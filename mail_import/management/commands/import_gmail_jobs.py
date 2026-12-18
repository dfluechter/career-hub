from django.core.management.base import BaseCommand, CommandError
from googleapiclient.errors import HttpError

from mail_import.providers.gmail import GmailAuthRequiredError
from mail_import.services.gmail_importer import import_gmail_jobs


class Command(BaseCommand):
    help = (
        "Importiert Stellenangebote aus Gmail-Labels "
        "(CareerHub/Jobs und aktive Gmail-geroutete Newsletter-Anbieter)."
    )

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--max-results",
            type=int,
            default=25,
            help="Maximale Anzahl abzurufender Nachrichten pro Route (Standard: 25).",
        )
        parser.add_argument(
            "--provider",
            type=str,
            default=None,
            help="Nur einen bestimmten aktiven Newsletter-Anbieter importieren (z. B. xing, linkedin, stepstone, indeed).",
        )
        parser.add_argument(
            "--jobs-only",
            action="store_true",
            help="Ausschließlich die Route CareerHub/Jobs importieren.",
        )
        parser.add_argument(
            "--mailbox",
            type=str,
            default="",
            help="Optionaler Fallback für source_mailbox, falls keine Adresse im Header steht.",
        )
        parser.add_argument(
            "--non-interactive",
            action="store_true",
            help=(
                "Verhindert den Browser-OAuth-Flow (z. B. für Windows Task Scheduler). "
                "Bricht bei fehlendem oder abgelaufenem Token mit Exit-Code != 0 ab."
            ),
        )

    def handle(self, *args, **options) -> None:
        max_results: int = options["max_results"]
        provider_key: str | None = options["provider"]
        jobs_only: bool = options["jobs_only"]
        mailbox: str = options["mailbox"]
        non_interactive: bool = options["non_interactive"]

        if max_results <= 0:
            raise CommandError("--max-results muss größer als 0 sein.")

        try:
            summary = import_gmail_jobs(
                max_results=max_results,
                provider_key=provider_key,
                jobs_only=jobs_only,
                default_mailbox=mailbox,
                interactive=not non_interactive,
            )
        except (ValueError, FileNotFoundError, GmailAuthRequiredError, HttpError, OSError) as error:
            raise CommandError(str(error)) from error

        self.stdout.write(
            self.style.SUCCESS(
                "Gmail-Import abgeschlossen: "
                f"{summary.processed_messages} Mails verarbeitet, "
                f"{summary.extracted_jobs} Stellen erkannt, "
                f"{summary.created_jobs} neu erstellt, "
                f"{summary.skipped_duplicates} Duplikate übersprungen, "
                f"{summary.failed_messages} fehlerhafte Mails."
            )
        )

        if summary.failed_messages:
            for note in summary.errors:
                self.stderr.write(self.style.WARNING(f"Warnung: {note}"))
