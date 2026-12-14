from dataclasses import dataclass

from django.db import IntegrityError, transaction

from jobs.models import JobOffer, JobStatus

from .parser import (
    MAX_COMPANY_LENGTH,
    MAX_JOB_URL_LENGTH,
    MAX_LOCATION_LENGTH,
    MAX_MESSAGE_ID_LENGTH,
    MAX_SOURCE_LENGTH,
    MAX_TITLE_LENGTH,
    ParsedJobEmail,
    parse_email_bytes,
)


@dataclass(frozen=True, slots=True)
class ImportResult:
    job: JobOffer
    created: bool


def normalize_message_id(
    message_id: str,
) -> str:
    """
    Normalisiert die Message-ID für die Duplikaterkennung.

    Führende und abschließende Leerzeichen werden entfernt.
    Die Groß-/Kleinschreibung wird vereinheitlicht.
    """

    normalized = message_id.strip().casefold()

    if not normalized:
        raise ValueError(
            "Die Message-ID darf nicht leer sein."
        )

    if len(normalized) > MAX_MESSAGE_ID_LENGTH:
        raise ValueError(
            "Die Message-ID überschreitet 255 Zeichen."
        )

    return normalized


@transaction.atomic
def import_parsed_job(
    parsed: ParsedJobEmail,
    *,
    source: str | None = None,
) -> ImportResult:
    source_message_id = normalize_message_id(
        parsed.message_id,
    )

    effective_source = (
        source if source is not None else parsed.source
    ).strip()[:MAX_SOURCE_LENGTH]

    safe_url = parsed.job_url.strip()
    if len(safe_url) > MAX_JOB_URL_LENGTH:
        safe_url = ""

    defaults = {
        "title": parsed.title[:MAX_TITLE_LENGTH],
        "company": parsed.company[:MAX_COMPANY_LENGTH],
        "location": parsed.location[:MAX_LOCATION_LENGTH],
        "category": parsed.category,
        "status": JobStatus.NEW,
        "source": effective_source,
        "source_mailbox": parsed.mailbox,
        "job_url": safe_url,
        "received_at": parsed.received_at,
    }

    try:
        with transaction.atomic():
            job, created = JobOffer.objects.get_or_create(
                source_message_id=source_message_id,
                defaults=defaults,
            )

    except IntegrityError:
        job = JobOffer.objects.get(
            source_message_id=source_message_id,
        )

        created = False

    return ImportResult(
        job=job,
        created=created,
    )


def import_email_bytes(
    raw_message: bytes,
    *,
    mailbox: str,
    source: str | None = None,
) -> ImportResult:
    """
    Kombiniert Parser und Datenbankimport.
    """

    parsed = parse_email_bytes(
        raw_message,
        mailbox=mailbox,
    )

    return import_parsed_job(
        parsed,
        source=source,
    )