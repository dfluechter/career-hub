import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import getaddresses, parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser
from typing import Final
from urllib.parse import parse_qs, urlparse

from .classifier import classify_job


MAX_TITLE_LENGTH: Final[int] = 255
MAX_COMPANY_LENGTH: Final[int] = 255
MAX_LOCATION_LENGTH: Final[int] = 255
MAX_SOURCE_LENGTH: Final[int] = 100
MAX_MESSAGE_ID_LENGTH: Final[int] = 255
MAX_JOB_URL_LENGTH: Final[int] = 1000

URL_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"https?://[^\s<>\"']+",
    re.IGNORECASE,
)

EMAIL_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}",
)

HTML_TAG_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"<[^>]+>",
)

LINKEDIN_JOB_URL_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"https?://(?:[a-z0-9-]+\.)?linkedin\.com/(?:comm/)?jobs/view/(\d+)",
    re.IGNORECASE,
)

XING_JOB_URL_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"https?://(?:www\.)?xing\.com/jobs/([^\s<>\"'?#]+)",
    re.IGNORECASE,
)

STEPSTONE_JOB_URL_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"https?://(?:[a-z0-9-]+\.)?stepstone\.de/"
    r"(?:stellenangebote--[^\s<>\"'?#]+|job/\d+|5/job-application\.html\?[^\s<>\"'#]+)",
    re.IGNORECASE,
)

STEPSTONE_OFFER_ID_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"(?:^|(?:^|/)job/|-)(\d{5,})(?:-inline\.html|\.html|/)?$",
    re.IGNORECASE,
)

STEPSTONE_UTILITY_SEGMENTS: Final[frozenset[str]] = frozenset(
    {
        "unsubscribe",
        "abmelden",
        "settings",
        "einstellungen",
        "privacy",
        "datenschutz",
        "impressum",
        "help",
        "hilfe",
    }
)

INDEED_JOB_URL_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"https?://(?:[a-z0-9-]+\.)?indeed\.(?:com|de)/"
    r"(?:viewjob|rc/clk(?:/dl)?|pagead/clk|m/basecamp/viewjob|clk)[^\s<>\"']*",
    re.IGNORECASE,
)

INDEED_JK_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^[A-Za-z0-9_-]{6,64}$",
)

FORWARD_PREFIX_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^(?:(?:wg|fwd|fw|aw|re)(?:\[\d+\])?\s*:\s*)+",
    re.IGNORECASE,
)

JOB_PREFIX_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^(?:job|stellenangebot|jobangebot|vacancy)\s*[:\-]\s*",
    re.IGNORECASE,
)

HIRING_SUBJECT_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^(.+?)\s+stellt\s+ein\s*:\s*(.+)$",
    re.IGNORECASE,
)

GENERIC_CTA_TEXTS: Final[frozenset[str]] = frozenset(
    {
        "job ansehen",
        "stelle ansehen",
        "stellenanzeige",
        "stellenanzeige ansehen",
        "view job",
        "see job",
        "jetzt bewerben",
        "apply",
        "apply now",
        "easy apply",
        "schnelle bewerbung",
        "mehr erfahren",
        "learn more",
        "zum job",
        "zum stellenangebot",
        "details",
        "alle jobs ansehen",
        "weitere jobs ansehen",
        "hier bewerben",
    }
)

SKIP_META_LINES: Final[frozenset[str]] = frozenset(
    {
        "schnelle bewerbung",
        "easy apply",
        "aktiv rekrutierend",
        "actively recruiting",
        "gesponsert",
        "promoted",
        "neu",
        "new",
        "top-job",
    }
)

XING_UTILITY_SLUGS: Final[frozenset[str]] = frozenset(
    {
        "",
        "search",
        "suche",
        "settings",
        "einstellungen",
        "alerts",
        "jobalerts",
        "unsubscribe",
        "abmelden",
        "recommendations",
        "empfehlungen",
        "saved",
        "gespeichert",
        "discover",
        "entdecken",
        "offers",
        "all",
        "alle",
    }
)


@dataclass(frozen=True, slots=True)
class ParsedJobEmail:
    message_id: str
    mailbox: str
    sender: str
    subject: str
    title: str
    company: str
    location: str
    body: str
    job_url: str
    received_at: datetime
    category: str
    source: str = "email"


class _StructuredHtmlParser(HTMLParser):
    """Extrahiert geordnete Link- und Text-Tokens aus HTML-E-Mails."""

    _BLOCK_TAGS = frozenset(
        {
            "p",
            "div",
            "li",
            "tr",
            "td",
            "th",
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6",
            "section",
            "article",
            "header",
            "footer",
        }
    )

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tokens: list[tuple[str, str, str]] = []
        self._skip_depth = 0
        self._current_href: str | None = None
        self._link_parts: list[str] = []
        self._text_parts: list[str] = []

    def _flush_text(self) -> None:
        text = clean_text("".join(self._text_parts))
        self._text_parts.clear()
        if text:
            self.tokens.append(("text", "", text))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        if tag_lower in {"script", "style", "head"}:
            self._skip_depth += 1
            return

        if self._skip_depth:
            return

        if tag_lower == "br" or tag_lower in self._BLOCK_TAGS:
            self._flush_text()

        if tag_lower == "a":
            self._flush_text()
            attr_map = dict(attrs)
            href = clean_text(attr_map.get("href") or "")
            self._current_href = href or None
            self._link_parts.clear()

        if tag_lower == "img" and self._current_href is not None:
            attr_map = dict(attrs)
            alt_text = clean_text(attr_map.get("alt") or "")
            if alt_text:
                self._link_parts.append(f" {alt_text} ")

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        if tag_lower in {"script", "style", "head"} and self._skip_depth:
            self._skip_depth -= 1
            return

        if self._skip_depth:
            return

        if tag_lower == "a":
            if self._current_href is not None:
                link_text = clean_text("".join(self._link_parts))
                self.tokens.append(("link", self._current_href, link_text))
                self._current_href = None
                self._link_parts.clear()
            return

        if tag_lower in self._BLOCK_TAGS:
            self._flush_text()

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return

        if self._current_href is not None:
            self._link_parts.append(data)
        else:
            self._text_parts.append(data)

    def close(self) -> None:
        super().close()
        if self._current_href is not None:
            link_text = clean_text("".join(self._link_parts))
            self.tokens.append(("link", self._current_href, link_text))
            self._current_href = None
            self._link_parts.clear()
        self._flush_text()


def clean_text(value: str) -> str:
    """Entfernt überflüssige Whitespaces inkl. geschützter Leerzeichen."""

    normalized = value.replace("\u00a0", " ")
    return re.sub(
        r"\s+",
        " ",
        normalized,
    ).strip()


def truncate_field(value: str, max_length: int) -> str:
    """Begrenzt ein Textfeld sauber auf die zulässige Datenbanklänge."""

    cleaned = clean_text(value)
    if len(cleaned) <= max_length:
        return cleaned

    return cleaned[:max_length].rstrip()


def sanitize_job_url(url: str) -> str:
    """Validiert Schema/Host und schützt gegen überlange URLs."""

    cleaned = url.strip()
    if not cleaned or len(cleaned) > MAX_JOB_URL_LENGTH:
        return ""

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() in {"http", "https"} and parsed.netloc:
        return cleaned

    return ""


def build_safe_message_id(raw_id: str, *, suffix: str = "") -> str:
    """Begrenzt eine Message-ID deterministisch auf maximal 255 Zeichen."""

    cleaned = clean_text(raw_id)
    candidate = f"{cleaned}{suffix}" if suffix else cleaned

    if len(candidate) <= MAX_MESSAGE_ID_LENGTH:
        return candidate

    digest = hashlib.sha256(cleaned.casefold().encode("utf-8")).hexdigest()[:32]
    prefix = f"msg:{digest}{suffix}"
    return prefix[:MAX_MESSAGE_ID_LENGTH]


def html_to_text(value: str) -> str:
    """Konvertiert einfaches HTML in strukturierten Text."""

    value = re.sub(
        r"<\s*(?:script|style)[^>]*>.*?<\s*/\s*(?:script|style)\s*>",
        " ",
        value,
        flags=re.IGNORECASE | re.DOTALL,
    )

    value = re.sub(
        r"<\s*br\s*/?\s*>",
        "\n",
        value,
        flags=re.IGNORECASE,
    )

    value = re.sub(
        r"</\s*(?:p|div|li|tr|h[1-6])\s*>",
        "\n",
        value,
        flags=re.IGNORECASE,
    )

    without_tags = HTML_TAG_PATTERN.sub(
        " ",
        value,
    )

    decoded = unescape(
        without_tags
    )

    lines = [
        clean_text(line)
        for line in decoded.splitlines()
        if clean_text(line)
    ]

    return "\n".join(lines)


def extract_email_bodies(
    message: EmailMessage,
) -> tuple[str, str]:
    """Extrahiert (text/plain, text/html) und ignoriert Anhänge."""

    plain_parts: list[str] = []
    html_parts: list[str] = []

    for part in message.walk():
        if part.is_multipart():
            continue

        disposition = part.get_content_disposition()

        if disposition == "attachment":
            continue

        content_type = part.get_content_type()

        try:
            content = part.get_content()

        except (
            LookupError,
            UnicodeDecodeError,
        ):
            payload = part.get_payload(
                decode=True,
            )

            if payload is None:
                continue

            charset = (
                part.get_content_charset()
                or "utf-8"
            )

            content = payload.decode(
                charset,
                errors="replace",
            )

        if not isinstance(
            content,
            str,
        ):
            continue

        if content_type == "text/plain":
            plain_parts.append(
                content.strip()
            )

        elif content_type == "text/html":
            html_parts.append(
                content
            )

    plain_body = "\n".join(plain_parts).strip()
    html_body = "\n".join(html_parts).strip()
    return plain_body, html_body


def extract_text_body(
    message: EmailMessage,
) -> str:
    """Extrahiert bevorzugt text/plain, sonst konvertiertes HTML."""

    plain_body, html_body = extract_email_bodies(message)

    if plain_body:
        return plain_body

    if html_body:
        return html_to_text(html_body)

    return ""


def _extract_addresses_from_header(
    message: EmailMessage,
    header_name: str,
) -> list[str]:
    values = message.get_all(header_name, [])
    if not values:
        return []

    addresses: list[str] = []
    for _, address in getaddresses([str(v) for v in values]):
        cleaned = address.strip().casefold()
        if cleaned and "@" in cleaned:
            addresses.append(cleaned)

    return addresses


def detect_source_mailbox(
    message: EmailMessage,
    *,
    body: str = "",
    default_mailbox: str = "",
) -> str:
    """Ermittelt das ursprüngliche Postfach (bevorzugt @web.de bei Weiterleitungen)."""

    webde_header_candidates = (
        "X-Forwarded-For",
        "X-Original-To",
        "Resent-From",
        "Reply-To",
        "From",
    )

    for header in webde_header_candidates:
        for address in _extract_addresses_from_header(message, header):
            if address.endswith("@web.de"):
                return address

    if body:
        forwarding_line_pattern = re.compile(
            r"(?:^|\n)\s*>?\s*(?:an|to|von|from|weitergeleitet|forwarded|gesendet)\b[^\n]*",
            re.IGNORECASE,
        )
        for line_match in forwarding_line_pattern.finditer(body):
            for email_match in EMAIL_PATTERN.findall(line_match.group(0)):
                normalized = email_match.casefold()
                if normalized.endswith("@web.de"):
                    return normalized

        for email_match in EMAIL_PATTERN.findall(body[:3000]):
            normalized = email_match.casefold()
            if normalized.endswith("@web.de"):
                return normalized

    for header in ("Delivered-To", "To"):
        addresses = _extract_addresses_from_header(message, header)
        if addresses:
            return addresses[0]

    fallback = default_mailbox.strip().casefold()
    if fallback and "@" in fallback:
        return fallback

    raise ValueError("Es konnte kein Ursprungs-Postfach ermittelt werden.")


def detect_job_source(
    message: EmailMessage,
    *,
    body: str = "",
    html_body: str = "",
    default_source: str = "email",
) -> str:
    """Erkennt das Herkunftsportal einer Stellenmail (inkl. WEB.DE-Weiterleitungen)."""

    combined = f"{html_body}\n{body}"
    combined_lower = combined.casefold()
    sender_text = " ".join(
        str(v)
        for header in ("From", "Reply-To", "Resent-From")
        for v in message.get_all(header, [])
    ).casefold()

    if (
        default_source == "linkedin"
        or LINKEDIN_JOB_URL_PATTERN.search(combined)
        or "linkedin.com" in sender_text
        or "jobalerts-noreply@linkedin.com" in combined_lower
    ):
        return "linkedin"

    if (
        default_source == "xing"
        or XING_JOB_URL_PATTERN.search(combined)
        or "xing.com" in sender_text
    ):
        return "xing"

    if (
        default_source == "stepstone"
        or STEPSTONE_JOB_URL_PATTERN.search(combined)
        or "stepstone.de" in sender_text
        or "info@email.stepstone.de" in combined_lower
    ):
        return "stepstone"

    if (
        default_source == "indeed"
        or INDEED_JOB_URL_PATTERN.search(combined)
        or "indeed.com" in sender_text
        or "indeed.de" in sender_text
        or "no-reply@indeed.com" in combined_lower
    ):
        return "indeed"

    return truncate_field(default_source or "email", MAX_SOURCE_LENGTH)


def extract_first_url(
    body: str,
) -> str:
    """Liefert die erste plausible HTTP(S)-URL."""

    for match in URL_PATTERN.findall(body):
        candidate = match.rstrip(
            ".,);]}"
        )
        safe_url = sanitize_job_url(candidate)
        if safe_url:
            return safe_url

    return ""


def parse_received_at(
    date_header: str | None,
) -> datetime:
    """Konvertiert den Date-Header zu datetime."""

    if not date_header:
        raise ValueError(
            "Die E-Mail enthält keinen Date-Header."
        )

    parsed = parsedate_to_datetime(
        date_header,
    )

    if parsed is None:
        raise ValueError(
            "Der Date-Header konnte nicht gelesen werden."
        )

    return parsed


def extract_labeled_value(
    body: str,
    labels: tuple[str, ...],
) -> str:
    """Liest beschriftete Werte aus dem Nachrichtentext."""

    for line in body.splitlines():
        cleaned_line = clean_text(line)

        if not cleaned_line:
            continue

        for label in labels:
            prefix = f"{label}:"

            if cleaned_line.casefold().startswith(
                prefix.casefold()
            ):
                value = cleaned_line[
                    len(prefix):
                ]

                return clean_text(value)

    return ""


def clean_subject(subject: str) -> str:
    """Bereinigt Weiterleitungs-, Antwort- und generische Job-Präfixe."""

    cleaned = clean_text(subject)
    cleaned = FORWARD_PREFIX_PATTERN.sub("", cleaned)
    cleaned = JOB_PREFIX_PATTERN.sub("", cleaned)
    return clean_text(cleaned)


def extract_hiring_subject(cleaned_subject: str) -> tuple[str, str]:
    """Erkennt '<Unternehmen> stellt ein: <Jobtitel>' im Betreff."""

    match = HIRING_SUBJECT_PATTERN.match(cleaned_subject)
    if not match:
        return cleaned_subject, ""

    company = clean_text(match.group(1))
    title = clean_text(match.group(2))
    return title or cleaned_subject, company


def derive_title(
    subject: str,
    body: str,
) -> str:
    """Ermittelt den Jobtitel aus beschriftetem Body-Feld oder bereinigtem Betreff."""

    title = extract_labeled_value(
        body,
        (
            "Stellenbezeichnung",
            "Jobtitel",
            "Position",
            "Job title",
        ),
    )

    if title:
        return title

    cleaned = clean_subject(subject)
    derived_title, _ = extract_hiring_subject(cleaned)
    return derived_title


def _tokenize_html(html_body: str) -> list[tuple[str, str, str]]:
    parser = _StructuredHtmlParser()
    parser.feed(html_body)
    parser.close()
    return parser.tokens


def _is_generic_cta(text: str) -> bool:
    return clean_text(text).casefold() in GENERIC_CTA_TEXTS


def _is_skippable_meta_line(text: str) -> bool:
    normalized = clean_text(text).casefold()
    return (
        not normalized
        or normalized in GENERIC_CTA_TEXTS
        or normalized in SKIP_META_LINES
        or normalized.startswith("http://")
        or normalized.startswith("https://")
    )


def _split_company_location(line: str) -> tuple[str, str]:
    cleaned = clean_text(line)
    if not cleaned:
        return "", ""

    for separator in (" · ", " • ", " | ", " – ", " - "):
        if separator in cleaned:
            left, right = cleaned.split(separator, 1)
            return clean_text(left), clean_text(right)

    return cleaned, ""


def _parse_context_after_token(
    tokens: list[tuple[str, str, str]],
    index: int,
    *,
    stop_pattern: re.Pattern[str],
) -> tuple[str, str]:
    lines: list[str] = []

    for next_kind, next_href, next_text in tokens[index + 1:index + 6]:
        if next_kind == "link" and stop_pattern.search(next_href):
            break

        if _is_skippable_meta_line(next_text):
            continue

        lines.append(next_text)
        if len(lines) >= 2:
            break

    if not lines:
        return "", ""

    company, location = _split_company_location(lines[0])
    if not location and len(lines) >= 2:
        location = clean_text(lines[1])

    return company, location


def _parse_context_before_token(
    tokens: list[tuple[str, str, str]],
    index: int,
    *,
    stop_pattern: re.Pattern[str],
) -> tuple[str, str, str]:
    lines: list[str] = []

    for prev_kind, prev_href, prev_text in reversed(tokens[max(0, index - 6):index]):
        if prev_kind == "link" and stop_pattern.search(prev_href):
            break

        if _is_skippable_meta_line(prev_text):
            continue

        lines.append(prev_text)
        if len(lines) >= 3:
            break

    lines.reverse()
    if not lines:
        return "", "", ""

    title = lines[0]
    company = ""
    location = ""
    if len(lines) >= 2:
        company, location = _split_company_location(lines[1])
        if not location and len(lines) >= 3:
            location = clean_text(lines[2])

    return title, company, location


def _extract_candidate_score(candidate: tuple[str, str, str]) -> int:
    title, company, location = candidate
    score = 0
    if title and not _is_generic_cta(title):
        score += 4
    if company:
        score += 2
    if location:
        score += 1
    return score


def extract_linkedin_jobs(
    *,
    plain_body: str,
    html_body: str,
    mailbox: str,
    sender: str,
    subject: str,
    received_at: datetime,
) -> list[ParsedJobEmail]:
    """Extrahiert alle LinkedIn-Stellenangebote aus HTML oder Plaintext."""

    candidates: dict[str, dict[str, str]] = {}

    if html_body:
        tokens = _tokenize_html(html_body)
        for idx, (kind, href, text) in enumerate(tokens):
            if kind != "link":
                continue

            match = LINKEDIN_JOB_URL_PATTERN.search(href)
            if not match:
                continue

            job_id = match.group(1)
            if text and not _is_generic_cta(text):
                title = text
                company, location = _parse_context_after_token(
                    tokens,
                    idx,
                    stop_pattern=LINKEDIN_JOB_URL_PATTERN,
                )
            else:
                title, company, location = _parse_context_before_token(
                    tokens,
                    idx,
                    stop_pattern=LINKEDIN_JOB_URL_PATTERN,
                )

            if not title:
                continue

            existing = candidates.get(job_id)
            new_tuple = (title, company, location)
            if existing is None or _extract_candidate_score(new_tuple) > _extract_candidate_score(
                (existing["title"], existing["company"], existing["location"])
            ):
                candidates[job_id] = {
                    "title": title,
                    "company": company,
                    "location": location,
                }

    if not candidates and plain_body:
        lines = [clean_text(line) for line in plain_body.splitlines()]
        for idx, line in enumerate(lines):
            match = LINKEDIN_JOB_URL_PATTERN.search(line)
            if not match:
                continue

            job_id = match.group(1)
            prev_lines = [
                candidate
                for candidate in lines[max(0, idx - 3):idx]
                if not _is_skippable_meta_line(candidate)
                and not LINKEDIN_JOB_URL_PATTERN.search(candidate)
            ]

            title = prev_lines[-2] if len(prev_lines) >= 2 else (prev_lines[-1] if prev_lines else "")
            company = ""
            location = ""
            if len(prev_lines) >= 2:
                company, location = _split_company_location(prev_lines[-1])

            if not title:
                continue

            existing = candidates.get(job_id)
            new_tuple = (title, company, location)
            if existing is None or _extract_candidate_score(new_tuple) > _extract_candidate_score(
                (existing["title"], existing["company"], existing["location"])
            ):
                candidates[job_id] = {
                    "title": title,
                    "company": company,
                    "location": location,
                }

    context_body = plain_body or html_to_text(html_body)
    results: list[ParsedJobEmail] = []

    for job_id, data in candidates.items():
        title = truncate_field(data["title"], MAX_TITLE_LENGTH)
        company = truncate_field(data["company"], MAX_COMPANY_LENGTH)
        location = truncate_field(data["location"], MAX_LOCATION_LENGTH)
        canonical_url = f"https://www.linkedin.com/jobs/view/{job_id}/"
        classify_context = "\n".join(part for part in (company, location, context_body[:2000]) if part)

        results.append(
            ParsedJobEmail(
                message_id=build_safe_message_id(f"linkedin:{job_id}"),
                mailbox=mailbox,
                sender=sender,
                subject=subject,
                title=title,
                company=company,
                location=location,
                body=context_body,
                job_url=sanitize_job_url(canonical_url),
                received_at=received_at,
                category=classify_job(title=title, body=classify_context),
                source="linkedin",
            )
        )

    return results


def _canonicalize_xing_url(raw_url: str) -> tuple[str, str] | None:
    match = XING_JOB_URL_PATTERN.search(raw_url)
    if not match:
        return None

    slug_path = match.group(1).strip("/")
    first_segment = slug_path.split("/", 1)[0].casefold()
    if first_segment in XING_UTILITY_SLUGS:
        return None

    canonical_url = f"https://www.xing.com/jobs/{slug_path}"
    safe_url = sanitize_job_url(canonical_url)
    if not safe_url:
        return None

    raw_id = f"xing:{slug_path.casefold()}"
    if len(raw_id) <= MAX_MESSAGE_ID_LENGTH:
        message_id = raw_id
    else:
        digest = hashlib.sha256(canonical_url.encode("utf-8")).hexdigest()[:32]
        message_id = f"xing:{digest}"

    return canonical_url, message_id


def extract_xing_jobs(
    *,
    plain_body: str,
    html_body: str,
    mailbox: str,
    sender: str,
    subject: str,
    received_at: datetime,
) -> list[ParsedJobEmail]:
    """Zweistufige Extraktion (HTML-Anker + Plaintext-Fallback) für XING-Mails."""

    candidates: dict[str, dict[str, str]] = {}

    if html_body:
        tokens = _tokenize_html(html_body)
        for idx, (kind, href, text) in enumerate(tokens):
            if kind != "link":
                continue

            canonical = _canonicalize_xing_url(href)
            if canonical is None:
                continue

            canonical_url, message_id = canonical
            if text and not _is_generic_cta(text):
                title = text
                company, location = _parse_context_after_token(
                    tokens,
                    idx,
                    stop_pattern=XING_JOB_URL_PATTERN,
                )
            else:
                title, company, location = _parse_context_before_token(
                    tokens,
                    idx,
                    stop_pattern=XING_JOB_URL_PATTERN,
                )

            if not title:
                continue

            existing = candidates.get(message_id)
            new_tuple = (title, company, location)
            if existing is None or _extract_candidate_score(new_tuple) > _extract_candidate_score(
                (existing["title"], existing["company"], existing["location"])
            ):
                candidates[message_id] = {
                    "title": title,
                    "company": company,
                    "location": location,
                    "job_url": canonical_url,
                }

    if not candidates and plain_body:
        lines = [clean_text(line) for line in plain_body.splitlines()]
        for idx, line in enumerate(lines):
            canonical = _canonicalize_xing_url(line)
            if canonical is None:
                continue

            canonical_url, message_id = canonical
            prev_lines = [
                candidate
                for candidate in lines[max(0, idx - 3):idx]
                if not _is_skippable_meta_line(candidate)
                and not XING_JOB_URL_PATTERN.search(candidate)
            ]

            title = prev_lines[-2] if len(prev_lines) >= 2 else (prev_lines[-1] if prev_lines else "")
            company = ""
            location = ""
            if len(prev_lines) >= 2:
                company, location = _split_company_location(prev_lines[-1])

            if not title:
                continue

            existing = candidates.get(message_id)
            new_tuple = (title, company, location)
            if existing is None or _extract_candidate_score(new_tuple) > _extract_candidate_score(
                (existing["title"], existing["company"], existing["location"])
            ):
                candidates[message_id] = {
                    "title": title,
                    "company": company,
                    "location": location,
                    "job_url": canonical_url,
                }

    context_body = plain_body or html_to_text(html_body)
    results: list[ParsedJobEmail] = []

    for message_id, data in candidates.items():
        title = truncate_field(data["title"], MAX_TITLE_LENGTH)
        company = truncate_field(data["company"], MAX_COMPANY_LENGTH)
        location = truncate_field(data["location"], MAX_LOCATION_LENGTH)
        classify_context = "\n".join(part for part in (company, location, context_body[:2000]) if part)

        results.append(
            ParsedJobEmail(
                message_id=message_id,
                mailbox=mailbox,
                sender=sender,
                subject=subject,
                title=title,
                company=company,
                location=location,
                body=context_body,
                job_url=data["job_url"],
                received_at=received_at,
                category=classify_job(title=title, body=classify_context),
                source="xing",
            )
        )

    return results


def _canonicalize_stepstone_url(raw_url: str) -> tuple[str, str] | None:
    match = STEPSTONE_JOB_URL_PATTERN.search(raw_url)
    if not match:
        return None

    matched_url = match.group(0).rstrip(".,);]}")
    parsed = urlparse(matched_url)
    path = parsed.path.strip("/")
    if not path:
        return None

    first_segment = path.split("/", 1)[0].casefold()
    if first_segment in STEPSTONE_UTILITY_SEGMENTS:
        return None

    query_params = {
        key.casefold(): values
        for key, values in parse_qs(parsed.query).items()
    }
    offer_ids = query_params.get("offerid", [])
    query_offer_id = next(
        (val.strip() for val in offer_ids if val.strip().isdigit()),
        "",
    )

    if query_offer_id:
        canonical_url = f"https://www.stepstone.de/job/{query_offer_id}"
        message_id = build_safe_message_id(f"stepstone:{query_offer_id}")
    else:
        canonical_url = f"https://www.stepstone.de/{path}"
        id_match = STEPSTONE_OFFER_ID_PATTERN.search(path)
        if id_match:
            message_id = build_safe_message_id(f"stepstone:{id_match.group(1)}")
        else:
            digest = hashlib.sha256(canonical_url.casefold().encode("utf-8")).hexdigest()[:32]
            message_id = f"stepstone:{digest}"

    safe_url = sanitize_job_url(canonical_url)
    if not safe_url:
        return None

    return safe_url, message_id


def extract_stepstone_jobs(
    *,
    plain_body: str,
    html_body: str,
    mailbox: str,
    sender: str,
    subject: str,
    received_at: datetime,
) -> list[ParsedJobEmail]:
    """Zweistufige Extraktion (HTML-Anker + Plaintext-Fallback) für StepStone-Mails."""

    candidates: dict[str, dict[str, str]] = {}

    if html_body:
        tokens = _tokenize_html(html_body)
        for idx, (kind, href, text) in enumerate(tokens):
            if kind != "link":
                continue

            canonical = _canonicalize_stepstone_url(href)
            if canonical is None:
                continue

            canonical_url, message_id = canonical
            if text and not _is_generic_cta(text):
                title = text
                company, location = _parse_context_after_token(
                    tokens,
                    idx,
                    stop_pattern=STEPSTONE_JOB_URL_PATTERN,
                )
            else:
                title, company, location = _parse_context_before_token(
                    tokens,
                    idx,
                    stop_pattern=STEPSTONE_JOB_URL_PATTERN,
                )

            if not title:
                continue

            existing = candidates.get(message_id)
            new_tuple = (title, company, location)
            if existing is None or _extract_candidate_score(new_tuple) > _extract_candidate_score(
                (existing["title"], existing["company"], existing["location"])
            ):
                candidates[message_id] = {
                    "title": title,
                    "company": company,
                    "location": location,
                    "job_url": canonical_url,
                }

    if not candidates and plain_body:
        lines = [clean_text(line) for line in plain_body.splitlines()]
        for idx, line in enumerate(lines):
            canonical = _canonicalize_stepstone_url(line)
            if canonical is None:
                continue

            canonical_url, message_id = canonical
            prev_lines = [
                candidate
                for candidate in lines[max(0, idx - 3):idx]
                if not _is_skippable_meta_line(candidate)
                and not STEPSTONE_JOB_URL_PATTERN.search(candidate)
            ]

            title = prev_lines[-2] if len(prev_lines) >= 2 else (prev_lines[-1] if prev_lines else "")
            company = ""
            location = ""
            if len(prev_lines) >= 2:
                company, location = _split_company_location(prev_lines[-1])

            if not title:
                continue

            existing = candidates.get(message_id)
            new_tuple = (title, company, location)
            if existing is None or _extract_candidate_score(new_tuple) > _extract_candidate_score(
                (existing["title"], existing["company"], existing["location"])
            ):
                candidates[message_id] = {
                    "title": title,
                    "company": company,
                    "location": location,
                    "job_url": canonical_url,
                }

    context_body = plain_body or html_to_text(html_body)
    results: list[ParsedJobEmail] = []

    for message_id, data in candidates.items():
        title = truncate_field(data["title"], MAX_TITLE_LENGTH)
        company = truncate_field(data["company"], MAX_COMPANY_LENGTH)
        location = truncate_field(data["location"], MAX_LOCATION_LENGTH)
        classify_context = "\n".join(part for part in (company, location, context_body[:2000]) if part)

        results.append(
            ParsedJobEmail(
                message_id=message_id,
                mailbox=mailbox,
                sender=sender,
                subject=subject,
                title=title,
                company=company,
                location=location,
                body=context_body,
                job_url=data["job_url"],
                received_at=received_at,
                category=classify_job(title=title, body=classify_context),
                source="stepstone",
            )
        )

    return results


def _canonicalize_indeed_url(raw_url: str) -> tuple[str, str] | None:
    match = INDEED_JOB_URL_PATTERN.search(raw_url)
    if not match:
        return None

    matched_url = unescape(match.group(0)).rstrip(".,);]}")
    parsed = urlparse(matched_url)
    query_params = {
        key.casefold(): values
        for key, values in parse_qs(parsed.query).items()
    }

    jk_values = query_params.get("jk", [])
    job_key = next(
        (val.strip() for val in jk_values if INDEED_JK_PATTERN.match(val.strip())),
        "",
    )
    if not job_key:
        return None

    canonical_url = sanitize_job_url(f"https://de.indeed.com/viewjob?jk={job_key}")
    if not canonical_url:
        return None

    message_id = build_safe_message_id(f"indeed:{job_key.casefold()}")
    return canonical_url, message_id


def extract_indeed_jobs(
    *,
    plain_body: str,
    html_body: str,
    mailbox: str,
    sender: str,
    subject: str,
    received_at: datetime,
) -> list[ParsedJobEmail]:
    """Zweistufige Extraktion (HTML-Anker + Plaintext-Fallback) für Indeed-Mails."""

    candidates: dict[str, dict[str, str]] = {}

    if html_body:
        tokens = _tokenize_html(html_body)
        for idx, (kind, href, text) in enumerate(tokens):
            if kind != "link":
                continue

            canonical = _canonicalize_indeed_url(href)
            if canonical is None:
                continue

            canonical_url, message_id = canonical
            if text and not _is_generic_cta(text):
                title = text
                company, location = _parse_context_after_token(
                    tokens,
                    idx,
                    stop_pattern=INDEED_JOB_URL_PATTERN,
                )
            else:
                title, company, location = _parse_context_before_token(
                    tokens,
                    idx,
                    stop_pattern=INDEED_JOB_URL_PATTERN,
                )

            if not title:
                continue

            existing = candidates.get(message_id)
            new_tuple = (title, company, location)
            if existing is None or _extract_candidate_score(new_tuple) > _extract_candidate_score(
                (existing["title"], existing["company"], existing["location"])
            ):
                candidates[message_id] = {
                    "title": title,
                    "company": company,
                    "location": location,
                    "job_url": canonical_url,
                }

    if not candidates and plain_body:
        lines = [clean_text(line) for line in plain_body.splitlines()]
        for idx, line in enumerate(lines):
            canonical = _canonicalize_indeed_url(line)
            if canonical is None:
                continue

            canonical_url, message_id = canonical
            prev_lines = [
                candidate
                for candidate in lines[max(0, idx - 3):idx]
                if not _is_skippable_meta_line(candidate)
                and not INDEED_JOB_URL_PATTERN.search(candidate)
            ]

            title = prev_lines[-2] if len(prev_lines) >= 2 else (prev_lines[-1] if prev_lines else "")
            company = ""
            location = ""
            if len(prev_lines) >= 2:
                company, location = _split_company_location(prev_lines[-1])

            if not title:
                continue

            existing = candidates.get(message_id)
            new_tuple = (title, company, location)
            if existing is None or _extract_candidate_score(new_tuple) > _extract_candidate_score(
                (existing["title"], existing["company"], existing["location"])
            ):
                candidates[message_id] = {
                    "title": title,
                    "company": company,
                    "location": location,
                    "job_url": canonical_url,
                }

    context_body = plain_body or html_to_text(html_body)
    results: list[ParsedJobEmail] = []

    for message_id, data in candidates.items():
        title = truncate_field(data["title"], MAX_TITLE_LENGTH)
        company = truncate_field(data["company"], MAX_COMPANY_LENGTH)
        location = truncate_field(data["location"], MAX_LOCATION_LENGTH)
        classify_context = "\n".join(part for part in (company, location, context_body[:2000]) if part)

        results.append(
            ParsedJobEmail(
                message_id=message_id,
                mailbox=mailbox,
                sender=sender,
                subject=subject,
                title=title,
                company=company,
                location=location,
                body=context_body,
                job_url=data["job_url"],
                received_at=received_at,
                category=classify_job(title=title, body=classify_context),
                source="indeed",
            )
        )

    return results


def parse_jobs_from_email_bytes(
    raw_message: bytes,
    *,
    mailbox: str = "",
    default_source: str = "email",
    parser_hint: str | None = None,
    allow_generic_fallback: bool = True,
) -> list[ParsedJobEmail]:
    """Parst eine vollständige RFC-/MIME-E-Mail und liefert 1..N Stellen."""

    message = BytesParser(
        policy=policy.default,
    ).parsebytes(raw_message)

    raw_message_id = clean_text(
        str(message.get("Message-ID", ""))
    )

    subject = clean_text(
        str(message.get("Subject", ""))
    )

    sender = clean_text(
        str(message.get("From", ""))
    )

    if not raw_message_id:
        raise ValueError(
            "Die E-Mail enthält keine Message-ID."
        )

    if not subject:
        raise ValueError(
            "Die E-Mail enthält keinen Betreff."
        )

    received_at = parse_received_at(
        message.get("Date"),
    )

    plain_body, html_body = extract_email_bodies(message)
    body = plain_body or (html_to_text(html_body) if html_body else "")

    resolved_mailbox = detect_source_mailbox(
        message,
        body=body,
        default_mailbox=mailbox,
    )

    detected_source = detect_job_source(
        message,
        body=body,
        html_body=html_body,
        default_source=default_source,
    )

    if parser_hint == "linkedin" or detected_source == "linkedin":
        linkedin_jobs = extract_linkedin_jobs(
            plain_body=plain_body,
            html_body=html_body,
            mailbox=resolved_mailbox,
            sender=sender,
            subject=subject,
            received_at=received_at,
        )
        if linkedin_jobs:
            return linkedin_jobs

    if parser_hint == "xing" or detected_source == "xing":
        xing_jobs = extract_xing_jobs(
            plain_body=plain_body,
            html_body=html_body,
            mailbox=resolved_mailbox,
            sender=sender,
            subject=subject,
            received_at=received_at,
        )
        if xing_jobs:
            return xing_jobs

    if parser_hint == "stepstone" or detected_source == "stepstone":
        stepstone_jobs = extract_stepstone_jobs(
            plain_body=plain_body,
            html_body=html_body,
            mailbox=resolved_mailbox,
            sender=sender,
            subject=subject,
            received_at=received_at,
        )
        if stepstone_jobs:
            return stepstone_jobs

    if parser_hint == "indeed" or detected_source == "indeed":
        indeed_jobs = extract_indeed_jobs(
            plain_body=plain_body,
            html_body=html_body,
            mailbox=resolved_mailbox,
            sender=sender,
            subject=subject,
            received_at=received_at,
        )
        if indeed_jobs:
            return indeed_jobs

    if not allow_generic_fallback:
        raise ValueError(
            "Keine Stellenangebote im Newsletter erkannt."
        )

    cleaned_subj = clean_subject(subject)
    subject_title, subject_company = extract_hiring_subject(cleaned_subj)
    title = truncate_field(
        derive_title(subject, body) or subject_title,
        MAX_TITLE_LENGTH,
    )

    if not title:
        raise ValueError(
            "Es konnte kein Jobtitel ermittelt werden."
        )

    company = truncate_field(
        extract_labeled_value(
            body,
            (
                "Unternehmen",
                "Firma",
                "Arbeitgeber",
                "Company",
            ),
        )
        or subject_company,
        MAX_COMPANY_LENGTH,
    )

    location = truncate_field(
        extract_labeled_value(
            body,
            (
                "Standort",
                "Arbeitsort",
                "Location",
            ),
        ),
        MAX_LOCATION_LENGTH,
    )

    job_url = extract_first_url(body)
    category = classify_job(
        title=title,
        body=body,
    )

    return [
        ParsedJobEmail(
            message_id=build_safe_message_id(raw_message_id),
            mailbox=resolved_mailbox,
            sender=sender,
            subject=subject,
            title=title,
            company=company,
            location=location,
            body=body,
            job_url=job_url,
            received_at=received_at,
            category=category,
            source=truncate_field(detected_source, MAX_SOURCE_LENGTH),
        )
    ]


def parse_email_bytes(
    raw_message: bytes,
    *,
    mailbox: str,
) -> ParsedJobEmail:
    """Kompatibler Wrapper für den Einzelmail-Import."""

    jobs = parse_jobs_from_email_bytes(
        raw_message,
        mailbox=mailbox,
        allow_generic_fallback=True,
    )
    return jobs[0]
