from email.message import EmailMessage

from django.test import SimpleTestCase

from jobs.models import JobCategory
from mail_import.services.parser import (
    detect_job_source,
    detect_source_mailbox,
    parse_email_bytes,
    parse_jobs_from_email_bytes,
)


def build_email(
    *,
    subject: str = "Stellenangebot: Python Developer",
    message_id: str = "<job-001@example.com>",
    body: str = (
        "Stellenbezeichnung: Python Developer\n"
        "Unternehmen: Beispiel GmbH\n"
        "Standort: Lippstadt\n"
        "Mehr Informationen: "
        "https://jobs.example.com/python-developer"
    ),
) -> bytes:
    """
    Erstellt eine kontrollierte Test-E-Mail.
    """

    message = EmailMessage()

    message["Subject"] = subject
    message["From"] = "jobs@example.com"
    message["To"] = "dominik@example.com"
    message["Date"] = (
        "Wed, 28 Oct 2026 08:00:00 +0100"
    )

    if message_id:
        message["Message-ID"] = message_id

    message.set_content(body)

    return message.as_bytes()


class MailParserTests(SimpleTestCase):
    def test_plain_text_email_is_parsed(self):
        parsed = parse_email_bytes(
            build_email(),
            mailbox="dominik@example.com",
        )

        self.assertEqual(
            parsed.message_id,
            "<job-001@example.com>",
        )

        self.assertEqual(
            parsed.mailbox,
            "dominik@example.com",
        )

        self.assertEqual(
            parsed.sender,
            "jobs@example.com",
        )

        self.assertEqual(
            parsed.subject,
            "Stellenangebot: Python Developer",
        )

        self.assertEqual(
            parsed.title,
            "Python Developer",
        )

        self.assertEqual(
            parsed.company,
            "Beispiel GmbH",
        )

        self.assertEqual(
            parsed.location,
            "Lippstadt",
        )

        self.assertEqual(
            parsed.job_url,
            "https://jobs.example.com/python-developer",
        )

        self.assertEqual(
            parsed.category,
            JobCategory.SOFTWARE_DEVELOPER,
        )

        self.assertEqual(
            parsed.received_at.isoformat(),
            "2026-10-28T08:00:00+01:00",
        )

    def test_subject_is_used_as_title_fallback(self):
        parsed = parse_email_bytes(
            build_email(
                subject="Jobangebot: Django Developer",
                body=(
                    "Unternehmen: Beispiel GmbH\n"
                    "Standort: Lippstadt"
                ),
            ),
            mailbox="dominik@example.com",
        )

        self.assertEqual(
            parsed.title,
            "Django Developer",
        )

        self.assertEqual(
            parsed.company,
            "Beispiel GmbH",
        )

        self.assertEqual(
            parsed.location,
            "Lippstadt",
        )

        self.assertEqual(
            parsed.category,
            JobCategory.SOFTWARE_DEVELOPER,
        )

    def test_missing_message_id_is_rejected(self):
        raw_message = build_email(
            message_id="",
        )

        with self.assertRaisesMessage(
            ValueError,
            "Die E-Mail enthält keine Message-ID.",
        ):
            parse_email_bytes(
                raw_message,
                mailbox="dominik@example.com",
            )

    def test_html_email_is_parsed(self):
        message = EmailMessage()

        message["Subject"] = "Job: Data Analyst"
        message["From"] = "jobs@example.com"
        message["To"] = "dominik@example.com"
        message["Message-ID"] = (
            "<job-html@example.com>"
        )
        message["Date"] = (
            "Wed, 28 Oct 2026 08:00:00 +0100"
        )

        message.set_content(
            """
            <html>
                <body>
                    <p>Unternehmen: Data GmbH</p>
                    <p>Standort: Paderborn</p>
                    <p>
                        https://jobs.example.com/data
                    </p>
                </body>
            </html>
            """,
            subtype="html",
        )

        parsed = parse_email_bytes(
            message.as_bytes(),
            mailbox="dominik@example.com",
        )

        self.assertEqual(
            parsed.title,
            "Data Analyst",
        )

        self.assertEqual(
            parsed.company,
            "Data GmbH",
        )

        self.assertEqual(
            parsed.location,
            "Paderborn",
        )

        self.assertEqual(
            parsed.job_url,
            "https://jobs.example.com/data",
        )

        self.assertEqual(
            parsed.category,
            JobCategory.DATA_ANALYST,
        )

    def test_missing_subject_is_rejected(self):
        message = EmailMessage()

        message["From"] = "jobs@example.com"
        message["To"] = "dominik@example.com"
        message["Message-ID"] = (
            "<missing-subject@example.com>"
        )
        message["Date"] = (
            "Wed, 28 Oct 2026 08:00:00 +0100"
        )

        message.set_content(
            "Unternehmen: Beispiel GmbH"
        )

        with self.assertRaisesMessage(
            ValueError,
            "Die E-Mail enthält keinen Betreff.",
        ):
            parse_email_bytes(
                message.as_bytes(),
                mailbox="dominik@example.com",
            )

    def test_missing_date_is_rejected(self):
        message = EmailMessage()

        message["Subject"] = (
            "Stellenangebot: Python Developer"
        )
        message["From"] = "jobs@example.com"
        message["To"] = "dominik@example.com"
        message["Message-ID"] = (
            "<missing-date@example.com>"
        )

        message.set_content(
            "Unternehmen: Beispiel GmbH"
        )

        with self.assertRaisesMessage(
            ValueError,
            "Die E-Mail enthält keinen Date-Header.",
        ):
            parse_email_bytes(
                message.as_bytes(),
                mailbox="dominik@example.com",
            )


class MultiJobAndMetadataParserTests(SimpleTestCase):
    def test_detect_source_mailbox_prefers_webde_in_forwarding_block(self):
        message = EmailMessage()
        message["Subject"] = "Wg: Jobangebot"
        message["From"] = "dominik@web.de"
        message["Delivered-To"] = "dominik@googlemail.com"
        message["To"] = "dominik@googlemail.com"
        message["Message-ID"] = "<fwd-1@example.com>"
        message["Date"] = "Wed, 28 Oct 2026 08:00:00 +0100"

        self.assertEqual(
            detect_source_mailbox(message),
            "dominik@web.de",
        )

    def test_detect_source_mailbox_detects_webde_from_body_block(self):
        message = EmailMessage()
        message["From"] = "dominik@googlemail.com"
        message["Delivered-To"] = "dominik@googlemail.com"
        body = (
            "---------- Forwarded message ---------\n"
            "Von: LinkedIn <jobs-noreply@linkedin.com>\n"
            "An: dominik.fluechter@web.de\n"
        )

        self.assertEqual(
            detect_source_mailbox(message, body=body),
            "dominik.fluechter@web.de",
        )

    def test_detect_source_mailbox_falls_back_to_delivered_to_gmail(self):
        message = EmailMessage()
        message["From"] = "jobs@mail.xing.com"
        message["Delivered-To"] = "dominik.fluechter@googlemail.com"
        message["To"] = "other@example.com"

        self.assertEqual(
            detect_source_mailbox(message),
            "dominik.fluechter@googlemail.com",
        )

    def test_detect_job_source(self):
        msg = EmailMessage()
        self.assertEqual(
            detect_job_source(
                msg,
                html_body='<a href="https://www.linkedin.com/comm/jobs/view/12345/">Test</a>',
            ),
            "linkedin",
        )
        self.assertEqual(
            detect_job_source(
                msg,
                html_body='<a href="https://www.xing.com/jobs/python-dev-123">Test</a>',
            ),
            "xing",
        )
        self.assertEqual(detect_job_source(msg), "email")

    def test_forwarded_linkedin_digest_extracts_all_jobs(self):
        message = EmailMessage()
        message["Subject"] = "Wg:\u00a0Latchform stellt ein: Software Test Engineer"
        message["From"] = "dominik.fluechter@web.de"
        message["To"] = "dominik.fluechter@googlemail.com"
        message["Message-ID"] = "<linkedin-fwd-1@web.de>"
        message["Date"] = "Thu, 03 Dec 2026 11:09:00 +0100"
        message.set_content(
            """
            <html>
              <body>
                <div>
                  <a href="https://www.linkedin.com/comm/jobs/view/4496281588/?trk=abc">Software Test Engineer</a>
                  <p>Latchform · Köln (Remote)</p>
                  <a href="https://www.linkedin.com/comm/jobs/view/4496281588/?trk=cta">Job ansehen</a>
                </div>
                <div>
                  <a href="https://de.linkedin.com/jobs/view/5511223344/?refId=xyz">Testmanager (m/w/d)</a>
                  <p>Muster AG · Düsseldorf</p>
                </div>
              </body>
            </html>
            """,
            subtype="html",
        )

        jobs = parse_jobs_from_email_bytes(
            message.as_bytes(),
            allow_generic_fallback=True,
        )

        self.assertEqual(len(jobs), 2)
        self.assertEqual(jobs[0].source, "linkedin")
        self.assertEqual(jobs[0].mailbox, "dominik.fluechter@web.de")
        self.assertEqual(jobs[0].message_id, "linkedin:4496281588")
        self.assertEqual(jobs[0].title, "Software Test Engineer")
        self.assertEqual(jobs[0].company, "Latchform")
        self.assertEqual(jobs[0].location, "Köln (Remote)")
        self.assertEqual(jobs[0].job_url, "https://www.linkedin.com/jobs/view/4496281588/")
        self.assertEqual(jobs[0].category, JobCategory.SOFTWARE_TESTER)

        self.assertEqual(jobs[1].message_id, "linkedin:5511223344")
        self.assertEqual(jobs[1].title, "Testmanager (m/w/d)")
        self.assertEqual(jobs[1].company, "Muster AG")
        self.assertEqual(jobs[1].location, "Düsseldorf")
        self.assertEqual(jobs[1].category, JobCategory.SOFTWARE_TESTER)

    def test_xing_newsletter_html_extracts_jobs_and_ignores_utility_links(self):
        message = EmailMessage()
        message["Subject"] = "Neue Job-Empfehlungen für dich"
        message["From"] = "jobs@mail.xing.com"
        message["Delivered-To"] = "dominik.fluechter@googlemail.com"
        message["Message-ID"] = "<xing-nl-001@mail.xing.com>"
        message["Date"] = "Fri, 04 Dec 2026 07:30:00 +0100"
        message.set_content(
            """
            <html>
              <body>
                <a href="https://www.xing.com/jobs/settings?utm_source=nl">Einstellungen</a>
                <a href="https://www.xing.com/jobs/unsubscribe?sc_src=email">Abmelden</a>
                <div>
                  <a href="https://www.xing.com/jobs/lippstadt-python-developer-123456?utm_source=nl&sc_lid=1">Python Developer (m/w/d)</a>
                  <p>Tech GmbH · Lippstadt</p>
                </div>
                <div>
                  <a href="https://www.xing.com/jobs/paderborn-data-analyst-654321?xng_cmp=nl">Data Analyst</a>
                  <p>Analytics AG · Paderborn</p>
                </div>
              </body>
            </html>
            """,
            subtype="html",
        )

        jobs = parse_jobs_from_email_bytes(
            message.as_bytes(),
            default_source="xing",
            parser_hint="xing",
            allow_generic_fallback=False,
        )

        self.assertEqual(len(jobs), 2)
        self.assertEqual(jobs[0].source, "xing")
        self.assertEqual(jobs[0].mailbox, "dominik.fluechter@googlemail.com")
        self.assertEqual(jobs[0].message_id, "xing:lippstadt-python-developer-123456")
        self.assertEqual(jobs[0].job_url, "https://www.xing.com/jobs/lippstadt-python-developer-123456")
        self.assertEqual(jobs[0].company, "Tech GmbH")
        self.assertEqual(jobs[0].location, "Lippstadt")
        self.assertEqual(jobs[0].category, JobCategory.SOFTWARE_DEVELOPER)

        self.assertEqual(jobs[1].message_id, "xing:paderborn-data-analyst-654321")
        self.assertEqual(jobs[1].category, JobCategory.DATA_ANALYST)

    def test_xing_newsletter_plaintext_fallback_and_long_slug_hash(self):
        long_slug = "sehr-langer-jobtitel-" + ("a" * 260)
        message = EmailMessage()
        message["Subject"] = "XING Jobs"
        message["From"] = "jobs@mail.xing.com"
        message["To"] = "dominik@googlemail.com"
        message["Message-ID"] = "<xing-nl-plain@mail.xing.com>"
        message["Date"] = "Fri, 04 Dec 2026 07:30:00 +0100"
        message.set_content(
            f"IT Support Specialist\nSupport GmbH · Soest\nhttps://www.xing.com/jobs/{long_slug}?utm_medium=mail\n"
        )

        jobs = parse_jobs_from_email_bytes(
            message.as_bytes(),
            default_source="xing",
            parser_hint="xing",
            allow_generic_fallback=False,
        )

        self.assertEqual(len(jobs), 1)
        self.assertTrue(jobs[0].message_id.startswith("xing:"))
        self.assertLessEqual(len(jobs[0].message_id), 255)
        self.assertEqual(jobs[0].title, "IT Support Specialist")
        self.assertEqual(jobs[0].company, "Support GmbH")
        self.assertEqual(jobs[0].location, "Soest")

    def test_newsletter_without_portal_jobs_rejects_generic_fallback(self):
        message = EmailMessage()
        message["Subject"] = "Deine wöchentlichen Empfehlungen"
        message["From"] = "jobs@mail.xing.com"
        message["To"] = "dominik@googlemail.com"
        message["Message-ID"] = "<xing-empty@mail.xing.com>"
        message["Date"] = "Fri, 04 Dec 2026 07:30:00 +0100"
        message.set_content("Heute gibt es keine neuen Treffer. https://www.xing.com/jobs/settings")

        with self.assertRaisesMessage(
            ValueError,
            "Keine Stellenangebote im Newsletter erkannt.",
        ):
            parse_jobs_from_email_bytes(
                message.as_bytes(),
                default_source="xing",
                parser_hint="xing",
                allow_generic_fallback=False,
            )

    def test_single_mail_cleans_hiring_subject_and_caps_overlong_fields(self):
        very_long_url = "https://jobs.example.com/" + ("x" * 1050)
        message = EmailMessage()
        message["Subject"] = "Wg:\u00a0Beispiel AG stellt ein: " + ("Senior Python Developer " * 15)
        message["From"] = "dominik@web.de"
        message["To"] = "dominik@googlemail.com"
        message["Message-ID"] = "<single-fwd-001@web.de>"
        message["Date"] = "Fri, 04 Dec 2026 09:00:00 +0100"
        message.set_content(f"Details unter:\n{very_long_url}")

        jobs = parse_jobs_from_email_bytes(
            message.as_bytes(),
            allow_generic_fallback=True,
        )

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].company, "Beispiel AG")
        self.assertTrue(jobs[0].title.startswith("Senior Python Developer"))
        self.assertLessEqual(len(jobs[0].title), 255)
        self.assertEqual(jobs[0].job_url, "")
        self.assertEqual(jobs[0].mailbox, "dominik@web.de")

    def test_stepstone_forwarded_html_multi_job_extracts_and_deduplicates(self):
        message = EmailMessage()
        message["Subject"] = "Wg: Neue StepStone Jobs für dich"
        message["From"] = "dominik@web.de"
        message["To"] = "dominik@googlemail.com"
        message["Message-ID"] = "<stepstone-1@web.de>"
        message["Date"] = "Thu, 17 Dec 2026 09:00:00 +0100"
        message.set_content(
            """
            <html><body>
                <p>Von: StepStone &lt;info@email.stepstone.de&gt;</p>
                <div>
                    <a href="https://www.stepstone.de/stellenangebote--Python-Backend-Developer-Lippstadt-12345678-inline.html?cid=nl_1">Python Backend Developer</a>
                    <p>Alpha Tech GmbH · Lippstadt</p>
                    <a href="https://www.stepstone.de/stellenangebote--Python-Backend-Developer-Lippstadt-12345678-inline.html?cid=nl_btn">Job ansehen</a>
                </div>
                <div>
                    <a href="https://www.stepstone.de/5/job-application.html?offerid=87654321&amp;utm_source=nl">QA Testmanager</a>
                    <p>Beta Quality AG · Paderborn</p>
                </div>
            </body></html>
            """,
            subtype="html",
        )

        jobs = parse_jobs_from_email_bytes(
            message.as_bytes(),
            parser_hint="stepstone",
            default_source="stepstone",
            allow_generic_fallback=False,
        )

        self.assertEqual(len(jobs), 2)
        self.assertEqual(jobs[0].source, "stepstone")
        self.assertEqual(jobs[0].mailbox, "dominik@web.de")
        self.assertEqual(jobs[0].message_id, "stepstone:12345678")
        self.assertEqual(
            jobs[0].job_url,
            "https://www.stepstone.de/stellenangebote--Python-Backend-Developer-Lippstadt-12345678-inline.html",
        )
        self.assertEqual(jobs[0].title, "Python Backend Developer")
        self.assertEqual(jobs[0].company, "Alpha Tech GmbH")
        self.assertEqual(jobs[0].location, "Lippstadt")
        self.assertEqual(jobs[0].category, JobCategory.SOFTWARE_DEVELOPER)

        self.assertEqual(jobs[1].message_id, "stepstone:87654321")
        self.assertEqual(jobs[1].job_url, "https://www.stepstone.de/job/87654321")
        self.assertEqual(jobs[1].category, JobCategory.SOFTWARE_TESTER)

    def test_stepstone_plaintext_fallback_in_jobs_route(self):
        message = EmailMessage()
        message["Subject"] = "Wg: Passende Stellen bei StepStone"
        message["From"] = "dominik@web.de"
        message["To"] = "dominik@googlemail.com"
        message["Message-ID"] = "<stepstone-plain@web.de>"
        message["Date"] = "Thu, 17 Dec 2026 09:30:00 +0100"
        message.set_content(
            "Von: info@email.stepstone.de\n\n"
            "IT-Systemadministrator\n"
            "Systemhaus Nord · Bielefeld\n"
            "https://www.stepstone.de/job/99887766?utm_source=email\n"
        )

        jobs = parse_jobs_from_email_bytes(
            message.as_bytes(),
            allow_generic_fallback=True,
        )

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].source, "stepstone")
        self.assertEqual(jobs[0].message_id, "stepstone:99887766")
        self.assertEqual(jobs[0].job_url, "https://www.stepstone.de/job/99887766")
        self.assertEqual(jobs[0].title, "IT-Systemadministrator")
        self.assertEqual(jobs[0].company, "Systemhaus Nord")
        self.assertEqual(jobs[0].location, "Bielefeld")

    def test_indeed_forwarded_html_extracts_and_canonicalizes_jk(self):
        message = EmailMessage()
        message["Subject"] = "Wg: 2 neue Jobs auf Indeed"
        message["From"] = "dominik@web.de"
        message["To"] = "dominik@googlemail.com"
        message["Message-ID"] = "<indeed-1@web.de>"
        message["Date"] = "Thu, 17 Dec 2026 10:00:00 +0100"
        message.set_content(
            """
            <html><body>
                <p>Von: Indeed &lt;no-reply@indeed.com&gt;</p>
                <div>
                    <a href="https://de.indeed.com/rc/clk?jk=AbCd1234Ef567890&amp;from=ja&amp;utm_source=email">Data Analyst (m/w/d)</a>
                    <p>Insight GmbH · Dortmund</p>
                </div>
                <div>
                    <a href="https://de.indeed.com/viewjob?jk=AbCd1234Ef567890&amp;tk=duplicate">Job ansehen</a>
                </div>
            </body></html>
            """,
            subtype="html",
        )

        jobs = parse_jobs_from_email_bytes(
            message.as_bytes(),
            parser_hint="indeed",
            default_source="indeed",
            allow_generic_fallback=False,
        )

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].source, "indeed")
        self.assertEqual(jobs[0].mailbox, "dominik@web.de")
        self.assertEqual(jobs[0].message_id, "indeed:abcd1234ef567890")
        self.assertEqual(
            jobs[0].job_url,
            "https://de.indeed.com/viewjob?jk=AbCd1234Ef567890",
        )
        self.assertEqual(jobs[0].title, "Data Analyst (m/w/d)")
        self.assertEqual(jobs[0].company, "Insight GmbH")
        self.assertEqual(jobs[0].location, "Dortmund")
        self.assertEqual(jobs[0].category, JobCategory.DATA_ANALYST)

    def test_indeed_plaintext_fallback_extracts_job(self):
        message = EmailMessage()
        message["Subject"] = "Wg: Indeed Job-Alert"
        message["From"] = "dominik@web.de"
        message["To"] = "dominik@googlemail.com"
        message["Message-ID"] = "<indeed-plain@web.de>"
        message["Date"] = "Thu, 17 Dec 2026 10:15:00 +0100"
        message.set_content(
            "Von: no-reply@indeed.com\n\n"
            "Software Tester\n"
            "TestLab GmbH · Soest\n"
            "https://de.indeed.com/viewjob?jk=112233aabbccdd&from=ja\n"
        )

        jobs = parse_jobs_from_email_bytes(
            message.as_bytes(),
            allow_generic_fallback=True,
        )

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].source, "indeed")
        self.assertEqual(jobs[0].message_id, "indeed:112233aabbccdd")
        self.assertEqual(
            jobs[0].job_url,
            "https://de.indeed.com/viewjob?jk=112233aabbccdd",
        )
        self.assertEqual(jobs[0].category, JobCategory.SOFTWARE_TESTER)

    def test_empty_stepstone_or_indeed_newsletter_raises_without_fallback(self):
        message = EmailMessage()
        message["Subject"] = "Wg: Ihr wöchentlicher Job-Rückblick"
        message["From"] = "dominik@web.de"
        message["To"] = "dominik@googlemail.com"
        message["Message-ID"] = "<empty-nl@web.de>"
        message["Date"] = "Thu, 17 Dec 2026 10:30:00 +0100"
        message.set_content("Keine neuen Stellenangebote heute.")

        for provider_key in ("stepstone", "indeed"):
            with self.assertRaisesMessage(
                ValueError,
                "Keine Stellenangebote im Newsletter erkannt.",
            ):
                parse_jobs_from_email_bytes(
                    message.as_bytes(),
                    parser_hint=provider_key,
                    default_source=provider_key,
                    allow_generic_fallback=False,
                )