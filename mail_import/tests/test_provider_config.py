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
        providers = (
            get_active_newsletter_providers()
        )

        self.assertTrue(
            any(
                provider.key == "xing"
                for provider in providers
            )
        )

    def test_only_active_providers_are_returned(self):
        providers = (
            get_active_newsletter_providers()
        )

        self.assertTrue(
            all(
                provider.active
                for provider in providers
            )
        )

    def test_filter_providers_by_gmail(self):
        providers = (
            get_newsletter_providers_for_mail_provider(
                MailProvider.GMAIL,
            )
        )

        self.assertTrue(
            any(
                provider.key == "xing"
                for provider in providers
            )
        )

        self.assertTrue(
            all(
                provider.mail_provider
                == MailProvider.GMAIL
                for provider in providers
            )
        )

    def test_filter_providers_by_webde(self):
        providers = (
            get_newsletter_providers_for_mail_provider(
                MailProvider.WEBDE,
            )
        )

        self.assertTrue(
            all(
                provider.mail_provider
                == MailProvider.WEBDE
                for provider in providers
            )
        )

    def test_newsletter_provider_is_immutable(self):
        provider = get_newsletter_provider(
            "xing",
        )

        with self.assertRaises(
            AttributeError,
        ):
            provider.name = "Changed"

    def test_custom_provider_builds_query(self):
        provider = NewsletterProvider(
            key="example",
            name="Example",
            sender="jobs@example.com",
            mail_provider=MailProvider.WEBDE,
            gmail_label=(
                "CareerHub/Newsletter/Example"
            ),
            parser="example",
        )

        self.assertEqual(
            provider.gmail_query,
            (
                "label:CareerHub/Newsletter/Example "
                "from:jobs@example.com"
            ),
        )

    def test_disabled_provider_is_rejected(self):
        disabled_provider = NewsletterProvider(
            key="disabled",
            name="Disabled",
            sender="jobs@disabled.example",
            mail_provider=MailProvider.GMAIL,
            gmail_label=(
                "CareerHub/Newsletter/Disabled"
            ),
            parser="disabled",
            active=False,
        )

        with patch.dict(
            NEWSLETTER_PROVIDERS,
            {
                "disabled": disabled_provider,
            },
            clear=False,
        ):
            with self.assertRaisesMessage(
                ValueError,
                (
                    "Newsletter-Anbieter ist "
                    "deaktiviert: disabled"
                ),
            ):
                get_newsletter_provider(
                    "disabled",
                )

    def test_disabled_provider_is_not_returned_as_active(self):
        disabled_provider = NewsletterProvider(
            key="disabled",
            name="Disabled",
            sender="jobs@disabled.example",
            mail_provider=MailProvider.GMAIL,
            gmail_label=(
                "CareerHub/Newsletter/Disabled"
            ),
            parser="disabled",
            active=False,
        )

        with patch.dict(
            NEWSLETTER_PROVIDERS,
            {
                "disabled": disabled_provider,
            },
            clear=False,
        ):
            providers = (
                get_active_newsletter_providers()
            )

            provider_keys = {
                provider.key
                for provider in providers
            }

            self.assertNotIn(
                "disabled",
                provider_keys,
            )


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

    def test_build_gmail_routes_default_includes_jobs_and_xing(self):
        routes = build_gmail_routes()

        self.assertEqual([route.key for route in routes], ["jobs", "xing"])
        self.assertEqual(routes[0].mail_type, MailType.JOB)
        self.assertEqual(routes[1].mail_type, MailType.NEWSLETTER)
        self.assertEqual(routes[1].parser, "xing")
        self.assertEqual(routes[1].default_source, "xing")

    def test_build_gmail_routes_jobs_only(self):
        routes = build_gmail_routes(jobs_only=True)

        self.assertEqual(len(routes), 1)
        self.assertEqual(routes[0].key, "jobs")

    def test_build_gmail_routes_for_specific_provider(self):
        routes = build_gmail_routes(provider_key="XING")

        self.assertEqual(len(routes), 1)
        self.assertEqual(routes[0].key, "xing")
        self.assertEqual(routes[0].mail_type, MailType.NEWSLETTER)

    def test_build_gmail_routes_rejects_provider_and_jobs_only(self):
        with self.assertRaisesMessage(
            ValueError,
            "Die Optionen --provider und --jobs-only dürfen nicht kombiniert werden.",
        ):
            build_gmail_routes(provider_key="xing", jobs_only=True)

    def test_build_gmail_routes_rejects_non_gmail_provider(self):
        webde_provider = NewsletterProvider(
            key="jobware",
            name="Jobware",
            sender="jobs@jobware.de",
            mail_provider=MailProvider.WEBDE,
            gmail_label="CareerHub/Newsletter/Jobware",
            parser="jobware",
            active=True,
        )

        with patch.dict(
            NEWSLETTER_PROVIDERS,
            {"jobware": webde_provider},
            clear=False,
        ):
            with self.assertRaisesMessage(
                ValueError,
                "Newsletter-Anbieter nutzt nicht Gmail: jobware",
            ):
                build_gmail_routes(provider_key="jobware")

    def test_disabled_provider_is_not_returned_for_mail_provider(self):
        disabled_provider = NewsletterProvider(
            key="disabled",
            name="Disabled",
            sender="jobs@disabled.example",
            mail_provider=MailProvider.GMAIL,
            gmail_label=(
                "CareerHub/Newsletter/Disabled"
            ),
            parser="disabled",
            active=False,
        )

        with patch.dict(
            NEWSLETTER_PROVIDERS,
            {
                "disabled": disabled_provider,
            },
            clear=False,
        ):
            providers = (
                get_newsletter_providers_for_mail_provider(
                    MailProvider.GMAIL,
                )
            )

            provider_keys = {
                provider.key
                for provider in providers
            }

            self.assertNotIn(
                "disabled",
                provider_keys,
            )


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

    def test_build_gmail_routes_default_includes_jobs_and_xing(self):
        routes = build_gmail_routes()

        self.assertEqual([route.key for route in routes], ["jobs", "xing"])
        self.assertEqual(routes[0].mail_type, MailType.JOB)
        self.assertEqual(routes[1].mail_type, MailType.NEWSLETTER)
        self.assertEqual(routes[1].parser, "xing")
        self.assertEqual(routes[1].default_source, "xing")

    def test_build_gmail_routes_jobs_only(self):
        routes = build_gmail_routes(jobs_only=True)

        self.assertEqual(len(routes), 1)
        self.assertEqual(routes[0].key, "jobs")

    def test_build_gmail_routes_for_specific_provider(self):
        routes = build_gmail_routes(provider_key="XING")

        self.assertEqual(len(routes), 1)
        self.assertEqual(routes[0].key, "xing")
        self.assertEqual(routes[0].mail_type, MailType.NEWSLETTER)

    def test_build_gmail_routes_rejects_provider_and_jobs_only(self):
        with self.assertRaisesMessage(
            ValueError,
            "Die Optionen --provider und --jobs-only dürfen nicht kombiniert werden.",
        ):
            build_gmail_routes(provider_key="xing", jobs_only=True)

    def test_build_gmail_routes_rejects_non_gmail_provider(self):
        webde_provider = NewsletterProvider(
            key="jobware",
            name="Jobware",
            sender="jobs@jobware.de",
            mail_provider=MailProvider.WEBDE,
            gmail_label="CareerHub/Newsletter/Jobware",
            parser="jobware",
            active=True,
        )

        with patch.dict(
            NEWSLETTER_PROVIDERS,
            {"jobware": webde_provider},
            clear=False,
        ):
            with self.assertRaisesMessage(
                ValueError,
                "Newsletter-Anbieter nutzt nicht Gmail: jobware",
            ):
                build_gmail_routes(provider_key="jobware")