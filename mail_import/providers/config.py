from dataclasses import dataclass
from enum import StrEnum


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

    # Erst ergänzen, wenn Absender und Provider
    # anhand einer echten Mail bestätigt wurden.

    # "linkedin": NewsletterProvider(
    #     key="linkedin",
    #     name="LinkedIn",
    #     sender="BESTAETIGTER_ABSENDER",
    #     mail_provider=MailProvider.GMAIL,
    #     gmail_label="CareerHub/Newsletter/LinkedIn",
    #     parser="linkedin",
    # ),

    # "jobware": NewsletterProvider(
    #     key="jobware",
    #     name="Jobware",
    #     sender="BESTAETIGTER_ABSENDER",
    #     mail_provider=MailProvider.WEBDE,
    #     gmail_label="CareerHub/Newsletter/Jobware",
    #     parser="jobware",
    # ),

    # "indeed": NewsletterProvider(
    #     key="indeed",
    #     name="Indeed",
    #     sender="BESTAETIGTER_ABSENDER",
    #     mail_provider=MailProvider.GMAIL,
    #     gmail_label="CareerHub/Newsletter/Indeed",
    #     parser="indeed",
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