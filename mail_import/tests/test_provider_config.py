from unittest.mock import patch

from django.test import SimpleTestCase

from mail_import.providers.config import (
    JOBS_GMAIL_LABEL,
    JOBS_GMAIL_QUERY,
    GmailRoute,
    MailProvider,
    MailType,
    NEWSLETTER_PROVIDERS,
    NewsletterProvider,
    build_gmail_routes,
    get_active_newsletter_providers,
    get_gmail_routed_newsletter_providers,
    get_jobs_gmail_route,
    get_newsletter_provider,
    get_newsletter_providers_for_mail_provider,
)


class NewsletterProviderTests(SimpleTestCase):
    def test_mail_provider_values(self):
        self.assertEqual(
            MailProvider.GMAIL.value,
            "gmail",
        )

        self.assertEqual(
            MailProvider.WEBDE.value,
            "webde",
        )

    def test_mail_type_values(self):
        self.assertEqual(
            MailType.JOB.value,
            "job",
        )

        self.assertEqual(
            MailType.NEWSLETTER.value,
            "newsletter",
        )

    def test_xing_provider_exists(self):
        provider = get_newsletter_provider(
            "xing",
        )

        self.assertEqual(
            provider.key,
            "xing",
        )

        self.assertEqual(
            provider.name,
            "XING",
        )

        self.assertEqual(
            provider.sender,
            "jobs@mail.xing.com",
        )

    def test_xing_uses_gmail_provider(self):
        provider = get_newsletter_provider(
            "xing",
        )

        self.assertEqual(
            provider.mail_provider,
            MailProvider.GMAIL,
        )

    def test_xing_uses_expected_gmail_label(self):
        provider = get_newsletter_provider(
            "xing",
        )

        self.assertEqual(
            provider.gmail_label,
            "CareerHub/Newsletter/XING",
        )

    def test_xing_uses_xing_parser(self):
        provider = get_newsletter_provider(
            "xing",
        )

        self.assertEqual(
            provider.parser,
            "xing",
        )

    def test_xing_gmail_query(self):
        provider = get_newsletter_provider(
            "xing",
        )

        self.assertEqual(
            provider.gmail_query,
            (
                "label:CareerHub/Newsletter/XING "
                "from:jobs@mail.xing.com"
            ),
        )

    def test_webde_forwarded_providers_build_label_only_queries(self):
        expected = {
            "linkedin": (
                "LinkedIn",
                "jobalerts-noreply@linkedin.com",
                "CareerHub/Newsletter/LinkedIn",
                "linkedin",
            ),
            "stepstone": (
                "StepStone",
                "info@email.stepstone.de",
                "CareerHub/Newsletter/StepStone",
                "stepstone",
            ),
            "indeed": (
                "Indeed",
                "no-reply@indeed.com",
                "CareerHub/Newsletter/Indeed",
                "indeed",
            ),
        }

        for key, (name, sender, label, parser) in expected.items():
            provider = get_newsletter_provider(key)
            self.assertEqual(provider.name, name)
            self.assertEqual(provider.sender, sender)
            self.assertEqual(provider.mail_provider, MailProvider.WEBDE)
            self.assertEqual(provider.gmail_label, label)
            self.assertEqual(provider.parser, parser)
            self.assertEqual(provider.gmail_query, f"label:{label}")

    def test_provider_lookup_is_case_insensitive(self):
        provider = get_newsletter_provider(
            "XING",
        )

        self.assertEqual(
            provider.key,
            "xing",
        )

    def test_provider_lookup_strips_whitespace(self):
        provider = get_newsletter_provider(
            "  xing  ",
        )

        self.assertEqual(
            provider.key,
            "xing",
        )

    def test_unknown_provider_is_rejected(self):
        with self.assertRaisesMessage(
            ValueError,
            "Unbekannter Newsletter-Anbieter: unknown",
        ):
            get_newsletter_provider(
                "unknown",
            )

    def test_active_provider_is_returned(self):
        providers = get_active_newsletter_providers()

        self.assertEqual(
            [provider.key for provider in providers],
            ["xing", "linkedin", "stepstone", "indeed"],
        )

    def test_only_active_providers_are_returned(self):
        providers = get_active_newsletter_providers()

        self.assertTrue(
            all(
                provider.active
                for provider in providers
            )
        )

    def test_filter_providers_by_gmail(self):
        providers = get_newsletter_providers_for_mail_provider(
            MailProvider.GMAIL,
        )

        self.assertEqual(
            [provider.key for provider in providers],
            ["xing"],
        )

    def test_filter_providers_by_webde(self):
        providers = get_newsletter_providers_for_mail_provider(
            MailProvider.WEBDE,
        )

        self.assertEqual(
            [provider.key for provider in providers],
            ["linkedin", "stepstone", "indeed"],
        )

    def test_gmail_routed_newsletter_providers_include_gmail_and_forwarded_webde(self):
        providers = get_gmail_routed_newsletter_providers()

        self.assertEqual(
            [provider.key for provider in providers],
            ["xing", "linkedin", "stepstone", "indeed"],
        )

    def test_newsletter_provider_is_immutable(self):
        provider = get_newsletter_provider(
            "xing",
        )

        with self.assertRaises(
            AttributeError,
        ):
            provider.name = "Changed"

    def test_custom_gmail_provider_builds_label_and_sender_query(self):
        provider = NewsletterProvider(
            key="example",
            name="Example",
            sender="jobs@example.com",
            mail_provider=MailProvider.GMAIL,
            gmail_label="CareerHub/Newsletter/Example",
            parser="example",
        )

        self.assertEqual(
            provider.gmail_query,
            "label:CareerHub/Newsletter/Example from:jobs@example.com",
        )

    def test_custom_webde_provider_builds_label_only_query(self):
        provider = NewsletterProvider(
            key="example",
            name="Example",
            sender="jobs@example.com",
            mail_provider=MailProvider.WEBDE,
            gmail_label="CareerHub/Newsletter/Example",
            parser="example",
        )

        self.assertEqual(
            provider.gmail_query,
            "label:CareerHub/Newsletter/Example",
        )

    def test_disabled_provider_is_rejected(self):
        disabled_provider = NewsletterProvider(
            key="disabled",
            name="Disabled",
            sender="jobs@disabled.example",
            mail_provider=MailProvider.GMAIL,
            gmail_label="CareerHub/Newsletter/Disabled",
            parser="disabled",
            active=False,
        )

        with patch.dict(
            NEWSLETTER_PROVIDERS,
            {"disabled": disabled_provider},
            clear=False,
        ):
            with self.assertRaisesMessage(
                ValueError,
                "Newsletter-Anbieter ist deaktiviert: disabled",
            ):
                get_newsletter_provider("disabled")

    def test_disabled_provider_is_not_returned_as_active(self):
        disabled_provider = NewsletterProvider(
            key="disabled",
            name="Disabled",
            sender="jobs@disabled.example",
            mail_provider=MailProvider.GMAIL,
            gmail_label="CareerHub/Newsletter/Disabled",
            parser="disabled",
            active=False,
        )

        with patch.dict(
            NEWSLETTER_PROVIDERS,
            {"disabled": disabled_provider},
            clear=False,
        ):
            providers = get_active_newsletter_providers()
            provider_keys = {provider.key for provider in providers}
            self.assertNotIn("disabled", provider_keys)


class GmailRoutingTests(SimpleTestCase):
    def test_get_jobs_gmail_route(self):
        route = get_jobs_gmail_route()

        self.assertIsInstance(route, GmailRoute)
        self.assertEqual(route.key, "jobs")
        self.assertEqual(route.mail_type, MailType.JOB)
        self.assertEqual(route.gmail_label, JOBS_GMAIL_LABEL)
        self.assertEqual(route.gmail_query, JOBS_GMAIL_QUERY)
        self.assertIsNone(route.parser)
        self.assertEqual(route.default_source, "email")

    def test_build_gmail_routes_default_includes_jobs_and_all_routed_providers(self):
        routes = build_gmail_routes()

        self.assertEqual(
            [route.key for route in routes],
            ["jobs", "xing", "linkedin", "stepstone", "indeed"],
        )
        self.assertEqual(routes[0].mail_type, MailType.JOB)
        self.assertEqual(
            routes[1].gmail_query,
            "label:CareerHub/Newsletter/XING from:jobs@mail.xing.com",
        )
        self.assertEqual(
            routes[2].gmail_query,
            "label:CareerHub/Newsletter/LinkedIn",
        )
        self.assertEqual(
            routes[3].gmail_query,
            "label:CareerHub/Newsletter/StepStone",
        )
        self.assertEqual(
            routes[4].gmail_query,
            "label:CareerHub/Newsletter/Indeed",
        )

    def test_build_gmail_routes_jobs_only(self):
        routes = build_gmail_routes(jobs_only=True)

        self.assertEqual(len(routes), 1)
        self.assertEqual(routes[0].key, "jobs")

    def test_build_gmail_routes_for_specific_provider(self):
        for key in ("XING", "linkedin", "stepstone", "indeed"):
            routes = build_gmail_routes(provider_key=key)
            self.assertEqual(len(routes), 1)
            self.assertEqual(routes[0].key, key.casefold())
            self.assertEqual(routes[0].mail_type, MailType.NEWSLETTER)

    def test_build_gmail_routes_rejects_provider_and_jobs_only(self):
        with self.assertRaisesMessage(
            ValueError,
            "Die Optionen --provider und --jobs-only dürfen nicht kombiniert werden.",
        ):
            build_gmail_routes(provider_key="xing", jobs_only=True)

    def test_build_gmail_routes_rejects_provider_without_gmail_label(self):
        unlabeled_provider = NewsletterProvider(
            key="nolabel",
            name="NoLabel",
            sender="jobs@nolabel.example",
            mail_provider=MailProvider.WEBDE,
            gmail_label="",
            parser="nolabel",
            active=True,
        )

        with patch.dict(
            NEWSLETTER_PROVIDERS,
            {"nolabel": unlabeled_provider},
            clear=False,
        ):
            with self.assertRaisesMessage(
                ValueError,
                "Newsletter-Anbieter besitzt kein Gmail-Label: nolabel",
            ):
                build_gmail_routes(provider_key="nolabel")

    def test_disabled_provider_is_not_returned_for_mail_provider(self):
        disabled_provider = NewsletterProvider(
            key="disabled",
            name="Disabled",
            sender="jobs@disabled.example",
            mail_provider=MailProvider.GMAIL,
            gmail_label="CareerHub/Newsletter/Disabled",
            parser="disabled",
            active=False,
        )

        with patch.dict(
            NEWSLETTER_PROVIDERS,
            {"disabled": disabled_provider},
            clear=False,
        ):
            providers = get_newsletter_providers_for_mail_provider(
                MailProvider.GMAIL,
            )
            provider_keys = {provider.key for provider in providers}
            self.assertNotIn("disabled", provider_keys)
