from dataclasses import dataclass
from enum import StrEnum


JOBS_GMAIL_LABEL = "CareerHub/Jobs"
JOBS_GMAIL_QUERY = f"label:{JOBS_GMAIL_LABEL}"


class MailProvider(StrEnum):
    GMAIL = "gmail"
    WEBDE = "webde"


class MailType(StrEnum):
    JOB = "job"
    NEWSLETTER = "newsletter"


@dataclass(
    frozen=True,
    slots=True,
)
class GmailRoute:
    key: str
    mail_type: MailType
    gmail_label: str
    gmail_query: str
    parser: str | None = None
    default_source: str = "email"


@dataclass(
    frozen=True,
    slots=True,
)
class NewsletterProvider:
    key: str
    name: str
    sender: str
    mail_provider: MailProvider
    gmail_label: str
    parser: str | None = None
    active: bool = True

    @property
    def gmail_query(self) -> str:
        if self.mail_provider == MailProvider.WEBDE:
            return f"label:{self.gmail_label}"

        return (
            f"label:{self.gmail_label} "
            f"from:{self.sender}"
        )


NEWSLETTER_PROVIDERS: dict[
    str,
    NewsletterProvider,
] = {
    "xing": NewsletterProvider(
        key="xing",
        name="XING",
        sender="jobs@mail.xing.com",
        mail_provider=MailProvider.GMAIL,
        gmail_label="CareerHub/Newsletter/XING",
        parser="xing",
    ),
    "linkedin": NewsletterProvider(
        key="linkedin",
        name="LinkedIn",
        sender="jobalerts-noreply@linkedin.com",
        mail_provider=MailProvider.WEBDE,
        gmail_label="CareerHub/Newsletter/LinkedIn",
        parser="linkedin",
    ),
    "stepstone": NewsletterProvider(
        key="stepstone",
        name="StepStone",
        sender="info@email.stepstone.de",
        mail_provider=MailProvider.WEBDE,
        gmail_label="CareerHub/Newsletter/StepStone",
        parser="stepstone",
    ),
    "indeed": NewsletterProvider(
        key="indeed",
        name="Indeed",
        sender="no-reply@indeed.com",
        mail_provider=MailProvider.WEBDE,
        gmail_label="CareerHub/Newsletter/Indeed",
        parser="indeed",
    ),

    # Erst ergänzen, wenn Absender und Provider
    # anhand einer echten Mail bestätigt wurden.

    # "jobware": NewsletterProvider(
    #     key="jobware",
    #     name="Jobware",
    #     sender="BESTAETIGTER_ABSENDER",
    #     mail_provider=MailProvider.WEBDE,
    #     gmail_label="CareerHub/Newsletter/Jobware",
    #     parser="jobware",
    # ),
}


def get_newsletter_provider(
    key: str,
) -> NewsletterProvider:
    normalized_key = key.strip().casefold()

    try:
        provider = NEWSLETTER_PROVIDERS[
            normalized_key
        ]

    except KeyError as error:
        raise ValueError(
            f"Unbekannter Newsletter-Anbieter: {key}"
        ) from error

    if not provider.active:
        raise ValueError(
            f"Newsletter-Anbieter ist deaktiviert: {key}"
        )

    return provider


def get_active_newsletter_providers(
) -> tuple[NewsletterProvider, ...]:
    return tuple(
        provider
        for provider in NEWSLETTER_PROVIDERS.values()
        if provider.active
    )


def get_newsletter_providers_for_mail_provider(
    mail_provider: MailProvider,
) -> tuple[NewsletterProvider, ...]:
    return tuple(
        provider
        for provider in NEWSLETTER_PROVIDERS.values()
        if (
            provider.active
            and provider.mail_provider == mail_provider
        )
    )


def get_gmail_routed_newsletter_providers(
) -> tuple[NewsletterProvider, ...]:
    """Liefert alle aktiven Newsletter-Anbieter, die über ein Gmail-Label abgerufen werden."""

    return tuple(
        provider
        for provider in NEWSLETTER_PROVIDERS.values()
        if provider.active and provider.gmail_label.strip()
    )


def get_jobs_gmail_route() -> GmailRoute:
    """Liefert die Standard-Gmail-Route für manuell freigegebene Stellen."""

    return GmailRoute(
        key="jobs",
        mail_type=MailType.JOB,
        gmail_label=JOBS_GMAIL_LABEL,
        gmail_query=JOBS_GMAIL_QUERY,
        parser=None,
        default_source="email",
    )


def _route_from_newsletter_provider(
    provider: NewsletterProvider,
) -> GmailRoute:
    if not provider.gmail_label.strip():
        raise ValueError(
            f"Newsletter-Anbieter besitzt kein Gmail-Label: {provider.key}"
        )

    return GmailRoute(
        key=provider.key,
        mail_type=MailType.NEWSLETTER,
        gmail_label=provider.gmail_label,
        gmail_query=provider.gmail_query,
        parser=provider.parser,
        default_source=provider.key,
    )


def build_gmail_routes(
    *,
    provider_key: str | None = None,
    jobs_only: bool = False,
) -> tuple[GmailRoute, ...]:
    """Erstellt die aktiven Gmail-Import-Routen je nach Filteroption."""

    normalized_provider = (
        provider_key.strip()
        if provider_key is not None
        else ""
    )

    if normalized_provider and jobs_only:
        raise ValueError(
            "Die Optionen --provider und --jobs-only dürfen nicht kombiniert werden."
        )

    if normalized_provider:
        provider = get_newsletter_provider(normalized_provider)
        return (_route_from_newsletter_provider(provider),)

    if jobs_only:
        return (get_jobs_gmail_route(),)

    newsletter_routes = tuple(
        _route_from_newsletter_provider(provider)
        for provider in get_gmail_routed_newsletter_providers()
    )

    return (get_jobs_gmail_route(), *newsletter_routes)
