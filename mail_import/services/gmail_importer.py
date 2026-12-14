import logging
from dataclasses import dataclass

from django.conf import settings

from mail_import.providers.config import MailType, build_gmail_routes
from mail_import.providers.gmail import GmailProvider

from .importer import import_parsed_job
from .parser import parse_jobs_from_email_bytes


logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class GmailImportSummary:
    processed_messages: int = 0
    extracted_jobs: int = 0
    created_jobs: int = 0
    skipped_duplicates: int = 0
    failed_messages: int = 0
    errors: tuple[str, ...] = ()


def build_default_gmail_provider(*, interactive: bool = True) -> GmailProvider:
    """Erstellt den Standard-GmailProvider auf Basis der Django-Settings."""

    return GmailProvider(
        credentials_path=settings.GMAIL_CREDENTIALS_PATH,
        token_path=settings.GMAIL_TOKEN_PATH,
        interactive=interactive,
    )


def import_gmail_jobs(
    *,
    provider_client: GmailProvider | None = None,
    max_results: int = 25,
    provider_key: str | None = None,
    jobs_only: bool = False,
    default_mailbox: str = "",
    interactive: bool = True,
) -> GmailImportSummary:
    """Ruft Gmail-Nachrichten pro Route ab, parst Stellen und importiert duplikatsicher."""

    if max_results <= 0:
        raise ValueError("max_results muss größer als 0 sein.")

    routes = build_gmail_routes(
        provider_key=provider_key,
        jobs_only=jobs_only,
    )

    client = (
        provider_client
        if provider_client is not None
        else build_default_gmail_provider(interactive=interactive)
    )

    fallback_mailbox = (
        default_mailbox.strip()
        or getattr(settings, "GMAIL_DEFAULT_MAILBOX", "").strip()
    )

    processed_messages = 0
    extracted_jobs = 0
    created_jobs = 0
    skipped_duplicates = 0
    failed_messages = 0
    errors: list[str] = []

    for route in routes:
        message_ids = list(
            client.iter_message_ids(
                query=route.gmail_query,
                max_results=max_results,
            )
        )

        allow_generic_fallback = route.mail_type == MailType.JOB

        for message_id in message_ids:
            processed_messages += 1

            try:
                raw_message = client.get_raw_message(message_id)
                parsed_jobs = parse_jobs_from_email_bytes(
                    raw_message,
                    mailbox=fallback_mailbox,
                    default_source=route.default_source,
                    parser_hint=route.parser,
                    allow_generic_fallback=allow_generic_fallback,
                )

                for parsed_job in parsed_jobs:
                    extracted_jobs += 1
                    result = import_parsed_job(parsed_job)
                    if result.created:
                        created_jobs += 1
                    else:
                        skipped_duplicates += 1

            except Exception as error:
                failed_messages += 1
                error_note = f"[{route.key}:{message_id}] {error}"
                errors.append(error_note)
                logger.warning("Fehler beim Import der Gmail-Nachricht %s: %s", message_id, error)

    return GmailImportSummary(
        processed_messages=processed_messages,
        extracted_jobs=extracted_jobs,
        created_jobs=created_jobs,
        skipped_duplicates=skipped_duplicates,
        failed_messages=failed_messages,
        errors=tuple(errors),
    )
