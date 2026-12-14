import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from googleapiclient.errors import HttpError

from mail_import.providers.gmail import GmailAuthRequiredError
from mail_import.services.gmail_importer import import_gmail_jobs


logger = logging.getLogger(__name__)


def _resolve_redirect_target(request) -> str:
    next_url = request.POST.get("next", "").strip()
    if next_url and url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url

    return "jobs:list"


def _parse_import_scope(scope: str) -> tuple[str | None, bool]:
    cleaned = (scope or "all").strip()

    if cleaned == "all":
        return None, False

    if cleaned == "jobs":
        return None, True

    if cleaned.startswith("provider:"):
        provider_key = cleaned.removeprefix("provider:").strip()
        if provider_key:
            return provider_key, False

    raise ValueError("Ungültige Import-Quelle ausgewählt.")


@login_required
@require_POST
def run_gmail_import(request):
    """Löst den Gmail-Import aus der Web-UI für die gewählte Quelle aus."""

    target = _resolve_redirect_target(request)
    scope = request.POST.get("scope", "all")

    try:
        provider_key, jobs_only = _parse_import_scope(scope)
        summary = import_gmail_jobs(
            max_results=25,
            provider_key=provider_key,
            jobs_only=jobs_only,
            default_mailbox=getattr(settings, "GMAIL_DEFAULT_MAILBOX", ""),
            interactive=False,
        )
    except GmailAuthRequiredError as error:
        messages.error(request, str(error))
        return redirect(target)
    except FileNotFoundError:
        messages.error(
            request,
            "Gmail-OAuth-Zugangsdaten wurden nicht gefunden. Bitte prüfe die lokale .secrets-Konfiguration.",
        )
        return redirect(target)
    except ValueError as error:
        messages.error(request, str(error))
        return redirect(target)
    except (HttpError, OSError):
        logger.exception("Gmail-Import über Web-UI wegen API-/Netzwerkfehler fehlgeschlagen.")
        messages.error(
            request,
            "Der Gmail-Import konnte nicht durchgeführt werden. Bitte prüfe die Gmail-Verbindung und versuche es erneut.",
        )
        return redirect(target)
    except Exception:
        logger.exception("Unerwarteter Fehler beim Gmail-Import über Web-UI.")
        messages.error(
            request,
            "Beim Gmail-Import ist ein unerwarteter Fehler aufgetreten.",
        )
        return redirect(target)

    messages.success(
        request,
        (
            f"Gmail-Import abgeschlossen: {summary.created_jobs} neue Stellen importiert, "
            f"{summary.skipped_duplicates} Duplikate übersprungen "
            f"({summary.processed_messages} Mails geprüft)."
        ),
    )

    if summary.failed_messages:
        messages.warning(
            request,
            f"{summary.failed_messages} E-Mail(s) konnten nicht verarbeitet werden.",
        )

    return redirect(target)
