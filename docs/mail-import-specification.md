# 📬 Technische Spezifikation: Mail-Import-Pipeline (Phase 4.5 – 4.7)

> **Status:** Umgesetzt (`AP-6`, `AP-7`, `AP-8` in `v0.1.0`; `AP-13` in `v0.2.0`)
> **Zielversion:** `v0.1.0` & `v0.2.0`
> **Betroffene App:** `mail_import` (Integration mit `jobs.models.JobOffer`, UI-Trigger in `jobs` und lokale Windows-Zeitplan-Skripte in `scripts/`)
> **Verknüpfte ADRs:** [ADR-002](adr.md#adr-002), [ADR-003](adr.md#adr-003), [ADR-004](adr.md#adr-004), [ADR-005](adr.md#adr-005), [ADR-006](adr.md#adr-006), [ADR-010](adr.md#adr-010)

---

## 1. Zielsetzung & Kontext

Career Hub importiert Stellenangebote automatisiert aus einem Gmail-Postfach (Read-Only OAuth 2.0) in die lokale PostgreSQL-Datenbank (`JobOffer`). Für `v0.1.0` werden genau zwei Eingangswege unterstützt:

1. **Direkte XING-Jobnewsletter in Gmail** unter dem Label `CareerHub/Newsletter/XING` (Absender `jobs@mail.xing.com`).
2. **Manuell von WEB.DE weitergeleitete Stellenmails & Job-Digests** unter dem Label `CareerHub/Jobs` (insbesondere weitergeleitete LinkedIn-Jobbenachrichtigungen sowie klassische Einzelstellen-Mails).

Der Import wird in `v0.1.0` sowohl über das **Management Command (`import_gmail_jobs`)** als auch über einen **Web-UI-Import-Button** in `/jobs/` (`POST /mail-import/gmail/run/`) ausgelöst. Beide Einstiegspunkte rufen exakt denselben Orchestrierungs-Service auf (`ADR-006`).

---

## 2. Systemarchitektur & Datenfluss

```mermaid
flowchart TD
    TS["Windows Task Scheduler (scripts/run_gmail_import.ps1)"] -->|"--non-interactive"| CLI["CLI: manage.py import_gmail_jobs"]
    CLI --> ORCH["Orchestrierungs-Service: import_gmail_jobs()"]
    UI["Web-UI: POST /mail-import/gmail/run/"] --> ORCH

    ORCH --> G["GmailProvider (Read-Only OAuth v1, Service-Caching)"]
    G --> R1["Route: CareerHub/Jobs (MailType.JOB)"]
    G --> R2["Route: CareerHub/Newsletter/XING (GMAIL: label + from)"]
    G --> R3["Routen: LinkedIn, StepStone, Indeed (WEBDE-Weiterleitung: label-only)"]

    R1 --> M1["Metadaten-Analyse: source_mailbox & Portal-Erkennung"]
    R2 --> XP["XING Multi-Job-Parser (1 Mail = N Jobs)"]
    R3 --> MP["LinkedIn / StepStone / Indeed Multi-Job-Parser (1 Mail = N Jobs)"]

    M1 -->|"Portal-Mail erkannt"| MP
    M1 -->|"XING-Weiterleitung erkannt"| XP
    M1 -->|"Klassische Einzelmail"| GP["Generic Mail Parser (1 Mail = 1 Job)"]

    MP --> ID["URL-Kanonisierung, Feld-Kappung & source_message_id"]
    GP --> ID
    XP --> ID

    ID --> CL["Keyword-Classifier (JobCategory)"]
    CL --> IM["Duplikatsicherer Importer (get_or_create via source_message_id)"]
    IM --> DB[("PostgreSQL: JobOffer")]
    IM --> SUM["GmailImportSummary (Zähler & Fehlerliste)"]
```

---

## 3. Übergreifende Design-Entscheidungen (Verbindlich)

| Nr. | Thema | Entscheidung | Begründung |
|---|---|---|---|
| **D1** (`ADR-003`) | **Duplikatschutz (`source_message_id`) bei Multi-Job-Mails** | **Nachrichtenübergreifend pro Stelle eindeutig** über kanonische Portal-Job-ID (`linkedin:<job_id>`, `xing:<slug_oder_hash>`), Fallback `<normalized_message_id>` bzw. `<normalized_message_id>#<index>` ($\le 255$ Zeichen). | Verhindert Duplikate sowohl beim erneuten Einlesen derselben Mail als auch bei wiederholten Portal-Empfehlungen an Folgetagen. |
| **D2** (`ADR-004`) | **Weitergeleitete Portal-Mails in `CareerHub/Jobs`** | **Multi-Job-Extraktion (alle enthaltenen Stellen)** statt nur Betreff-Stelle. | Weitergeleitete LinkedIn-Mails (selbst mit Einzelstellen-Betreff wie `Wg: Firma stellt ein: ...`) enthalten im Body einen Digest mit bis zu 6 Stellen. |
| **D3** (`ADR-005`) | **Belegung von `source` und `source_mailbox`** | `source_mailbox` speichert das **ursprüngliche Postfach** (`@web.de`-Adresse bei Weiterleitung, sonst Gmail-Empfängeradresse). `source` speichert das **erkannte Portal** (`xing`, `linkedin`, Fallback `email`). | Macht den UI-Filter „Postfach“ in `/jobs/` für `web.de` vs. `googlemail.com` nutzbar und zeigt das Herkunftsportal im Badge/Detail an. |
| **D4** (`ADR-006`) | **Auslöser der Automatisierung (`v0.1.0`)** | **Dualer Trigger über gemeinsamen Service:** Orchestrierungs-Service (`gmail_importer.py`) + Management Command (`import_gmail_jobs`) **und** Web-UI-Import-Button (`POST /mail-import/gmail/run/`). | Bietet sowohl skriptbare CLI-Ausführung als auch komfortablen Ein-Klick-Import in `/jobs/` ohne Duplizierung der Importlogik. |

---

## 4. Phase 4.5 – Gmail Label Routing & Herkunfts-Metadaten (`AP-6`)

### 4.1 Erweiterung `mail_import/providers/config.py`

Bestehende Typen (`MailProvider`, `MailType`, `NewsletterProvider`, `NEWSLETTER_PROVIDERS`) bleiben vollständig rückwärtskompatibel erhalten. Ergänzt werden:

- **Konstanten:**
  - `JOBS_GMAIL_LABEL = "CareerHub/Jobs"`
  - `JOBS_GMAIL_QUERY = f"label:{JOBS_GMAIL_LABEL}"`
- **Route-Modell (`GmailRoute`):**
  ```python
  @dataclass(frozen=True, slots=True)
  class GmailRoute:
      key: str
      mail_type: MailType
      gmail_label: str
      gmail_query: str
      parser: str | None = None
      default_source: str = "email"
  ```
- **Helper-Funktionen:**
  - `get_jobs_gmail_route() -> GmailRoute`: Liefert die Standard-Route für `CareerHub/Jobs` (`key="jobs"`, `mail_type=MailType.JOB`, `gmail_label="CareerHub/Jobs"`, `gmail_query="label:CareerHub/Jobs"`, `parser=None`, `default_source="email"`).
  - `build_gmail_routes(*, provider_key: str | None = None, jobs_only: bool = False) -> tuple[GmailRoute, ...]`:
    - `provider_key` angegeben und `jobs_only=True` → `ValueError` (bzw. im CLI `CommandError`).
    - `provider_key` angegeben → genau die Route des aktiven `NewsletterProvider` (`mail_type=MailType.NEWSLETTER`, `default_source=provider.key`).
    - `jobs_only=True` → nur `(get_jobs_gmail_route(),)`.
    - Standard (`provider_key=None, jobs_only=False`) → `(get_jobs_gmail_route(),)` gefolgt von allen aktiven Gmail-gerouteten `NewsletterProvider`-Routen (`get_gmail_routed_newsletter_providers()`, sowohl direktes `MailProvider.GMAIL` als auch über Gmail-Labels abgerufene `MailProvider.WEBDE`-Weiterleitungen).
  - **Query-Regel (`AP-13`):** Für `MailProvider.GMAIL` erzeugt `provider.gmail_query` weiterhin `label:<gmail_label> from:<sender>`; für `MailProvider.WEBDE`-Weiterleitungen (z. B. `linkedin`, `stepstone`, `indeed`) wird `label:<gmail_label>` ohne striktes äußeres `from:<sender>` erzeugt, da der äußere `From:`-Header die eigene `@web.de`-Adresse enthält.

### 4.2 Verbesserung `mail_import/providers/gmail.py`

- **Service-Caching & Non-Interactive Mode:** `GmailProvider` hält eine gecachte `_service`-Instanz (über `build_service(force_refresh=False)`), unterstützt Pagination über `nextPageToken` in `iter_message_ids()` und besitzt `interactive: bool = True`. Im non-interaktiven Modus (`interactive=False` für Web-UI) startet kein blockierender Browser-Consent-Flow; stattdessen wird bei fehlendem/widerrufenem Token `GmailAuthRequiredError` geworfen.
- **Konfigurationspfade:** Standardpfade bleiben `BASE_DIR / ".secrets/gmail-credentials.json"` und `BASE_DIR / ".secrets/gmail-token.json"`, überschreibbar über Django-Settings bzw. `.env` (`GMAIL_CREDENTIALS_PATH`, `GMAIL_TOKEN_PATH`).
- **Scope:** Ausschließlich `https://www.googleapis.com/auth/gmail.readonly`.

### 4.3 Herkunfts-Metadaten (`source_mailbox` & `source`)

1. **`detect_source_mailbox(message: EmailMessage, *, default_mailbox: str = "") -> str`:**
   - Prüft in folgender Prioritätsreihenfolge auf gültige `@web.de`-E-Mail-Adresse (case-insensitiv normalisiert via `casefold()`):
     1. Weiterleitungs-Header (`X-Forwarded-For`, `X-Original-To`, `Resent-From`, `Reply-To`, `From` falls `@web.de`).
     2. Weiterleitungs-Block im Text-/HTML-Body (z. B. `An: ...@web.de`, `To: ...@web.de`, `Gesendet von ...@web.de`, `Von: ...@web.de` innerhalb typischer `Wg:`/`Fwd:`-Headerzeilen).
   - Wird keine `@web.de`-Adresse gefunden: Auslesen des Gmail-Empfängers aus `Delivered-To`, danach `To` (erste gültige E-Mail-Adresse via `email.utils.getaddresses`), danach `default_mailbox`.
   - Ergebnis ist immer eine normalisierte E-Mail-Adresse (wenn weder Header noch `default_mailbox` vorhanden sind, `ValueError`).
2. **`detect_job_source(message: EmailMessage, body: str, html_body: str = "", default_source: str = "email") -> str`:**
   - Erkennt `"linkedin"`, wenn `default_source == "linkedin"`, Links/Text auf `linkedin.com/jobs` oder `linkedin.com/comm/jobs` verweisen oder `From`/Weiterleitungs-Absender `linkedin.com` bzw. `jobalerts-noreply@linkedin.com` enthält.
   - Erkennt `"xing"`, wenn `default_source == "xing"`, `From`/Weiterleitungs-Absender `xing.com` enthält oder Links/Text auf `xing.com/jobs` verweisen.
   - Erkennt `"stepstone"`, wenn `default_source == "stepstone"`, StepStone-Joblinks vorkommen oder Absender/Weiterleitungs-Body `stepstone.de` bzw. `info@email.stepstone.de` enthält (`AP-13`).
   - Erkennt `"indeed"`, wenn `default_source == "indeed"`, Indeed-Joblinks vorkommen oder Absender/Weiterleitungs-Body `indeed.com`/`indeed.de` bzw. `no-reply@indeed.com` enthält (`AP-13`).
   - Fallback: `default_source` (Standard `"email"`).

---

## 5. Phase 4.6 – Multi-Job- & Newsletter-Parser (`AP-7`)

### 5.1 Öffentliche Parser-Schnittstelle & Rückwärtskompatibilität

- `ParsedJobEmail` erhält optional `source: str = "email"` (Default `"email"`, damit bestehende Konstruktoren/Tests unverändert bleiben).
- **Neue Multi-Job-Funktion:**
  ```python
  def parse_jobs_from_email_bytes(
      raw_message: bytes,
      *,
      mailbox: str = "",
      default_source: str = "email",
      parser_hint: str | None = None,
      allow_generic_fallback: bool = True,
  ) -> list[ParsedJobEmail]:
  ```
  - Bei `MailType.JOB` (`allow_generic_fallback=True`) greift bei 0 Portal-Treffern der Einzelmail-Fallback (`1 Mail = 1 Job`).
  - Bei `MailType.NEWSLETTER` (`allow_generic_fallback=False`) löst 0 erkannte Portal-Jobs `ValueError("Keine Stellenangebote im Newsletter erkannt.")` aus, damit keine generischen Newsletter-Betreffe als Stellen gespeichert werden.
- **Bestehende Funktion `parse_email_bytes(raw_message: bytes, *, mailbox: str) -> ParsedJobEmail`:** Bleibt vollständig kompatibel für alle bestehenden Unit-Tests (`test_parser.py`, `test_importer.py`) und liefert das erste Element aus dem Einzelmail-/Multi-Job-Parsing bzw. wirft bei fehlender `Message-ID`, fehlendem `Subject` oder fehlendem `Date`-Header die dokumentierten `ValueError`-Meldungen.

### 5.2 LinkedIn Multi-Job-Parser

- **Erkennung:** `parser_hint == "linkedin"` oder Vorkommen von `linkedin.com/(?:comm/)?jobs/view/<digits>` in HTML-Ankern oder Plaintext.
- **Extraktion pro Stellenblock:**
  - **Job-ID:** Numerische `<id>` aus `/jobs/view/<id>` bzw. `/comm/jobs/view/<id>`.
  - **Kanonische `job_url`:** `https://www.linkedin.com/jobs/view/<id>/` (ohne Query-Tracking-Parameter wie `trk`, `refId`, `trackingId`).
  - **Kanonische `source_message_id`:** `f"linkedin:{job_id}"`.
  - **Titel, Unternehmen, Standort:** Aus Link-Text bzw. direkt angrenzenden Textzeilen (typisches LinkedIn-Muster: Zeile 1 = `title`, Zeile 2 = `Unternehmen · Standort` oder `Unternehmen - Standort` bzw. getrennte Zeilen; HTML-Entities decodiert, Whitespaces normalisiert).
  - **Deduplizierung innerhalb derselben Mail:** Kommt dieselbe `<id>` mehrfach (z. B. Titel-Link + Button-Link „Job ansehen“), wird pro `<id>` genau **ein** `ParsedJobEmail` mit den vollständigsten Metadaten erzeugt.
  - **`source`:** `"linkedin"`.

### 5.3 XING Newsletter- & Weiterleitungs-Parser

- **Erkennung:** `parser_hint == "xing"` oder Vorkommen von `xing.com/jobs/` in HTML-Ankern oder Plaintext.
- **Zweistufige Extraktion:**
  1. **HTML-Anker-Extraktion (primär):** Durchsuchen von `<a href="...">` mit `xing.com/jobs/...` inklusive umliegendem Block-Kontext (Titel, Unternehmen, Standort).
  2. **Plaintext-Fallback (sekundär):** Falls kein HTML vorhanden ist oder HTML keine Treffer liefert, Extraktion aus `text/plain` anhand von `xing.com/jobs/...`-URLs und direkt vorangehenden Zeilen.
- **URL-Kanonisierung:** Entfernen von Tracking-Parametern (`utm_*`, `sc_src`, `sc_lid`, `sc_uid`, `xng_*`, Fragmenten); Schema + Host + Pfad normalisiert (`https://www.xing.com/jobs/...`).
- **Kanonische `source_message_id`:**
  - Extrahierter Pfad-Slug (z. B. `muenchen-python-developer-123456` → `"xing:<slug>"`), kleingeschrieben.
  - Überschreitet `"xing:<slug>"` 255 Zeichen (oder ist kein eindeutiger Slug ermittelbar), wird deterministisch `f"xing:{hashlib.sha256(canonical_url.encode('utf-8')).hexdigest()[:32]}"` verwendet.
- **`source`:** `"xing"`.

### 5.3a StepStone & Indeed Multi-Job-Parser (`AP-13`)

- **StepStone (`extract_stepstone_jobs`):**
  - Aktivierte WEB.DE-Weiterleitungs-Route `CareerHub/Newsletter/StepStone` (bestätigter Absender `info@email.stepstone.de`, `parser="stepstone"`), zusätzlich automatische Erkennung in `CareerHub/Jobs`.
  - Zweistufige HTML-Anker- und Plaintext-Extraktion für `/stellenangebote--<slug>-<id>-inline.html`, `/job/<id>` und `offerid=<id>` (bereinigte URL ohne Tracking-Parameter, deterministische ID `stepstone:<id>` bzw. `stepstone:<sha256-32>`, `source="stepstone"`).
- **Indeed (`extract_indeed_jobs`):**
  - Aktivierte WEB.DE-Weiterleitungs-Route `CareerHub/Newsletter/Indeed` (bestätigter Absender `no-reply@indeed.com`, `parser="indeed"`), zusätzlich automatische Erkennung in `CareerHub/Jobs`.
  - Zweistufige HTML-Anker- und Plaintext-Extraktion für `viewjob`, `rc/clk`, `pagead/clk` mit `jk=<id>` (kanonische URL `https://de.indeed.com/viewjob?jk=<jk>`, deterministische ID `indeed:<jk>`, `source="indeed"`).
- **LinkedIn-Newsletter (`AP-13`):**
  - Zusätzlich als eigene WEB.DE-Weiterleitungs-Route `CareerHub/Newsletter/LinkedIn` (bestätigter Absender `jobalerts-noreply@linkedin.com`, `parser="linkedin"`) freigeschaltet.

### 5.4 Einzelmail-Fallback & Feldlängen-Schutz

- **Betreff-Bereinigung im Einzelmail-Fallback:**
  - Entfernt führende Weiterleitungs-/Antwort-Präfixe (`Wg:`, `Fwd:`, `Aw:`, `Re:`) einschließlich geschützter Leerzeichen (`\u00a0`) und optionaler Zähler (`Re[2]:`).
  - Entfernt bestehende Präfixe `Job:`, `Stellenangebot:`, `Jobangebot:`, `Vacancy:`.
  - Erkennt das Portal-Muster `<Unternehmen> stellt ein: <Jobtitel>` (falls kein explizites Body-Label vorhanden ist, wird `<Unternehmen>` als `company`-Fallback und `<Jobtitel>` als `title` übernommen).
- **Fallback-ID bei Mehrfach-Extraktion ohne Portal-ID:**
  - `1` Job → `<normalized_message_id>` (gekürzt auf ≤ 255 Zeichen; bei Überlänge SHA-256-Hash-Suffix).
  - `N > 1` Jobs → `f"{normalized_message_id}#{index}"` (1-basiert; falls > 255 Zeichen, deterministischer Hash + `#<index>` mit garantiert ≤ 255 Zeichen).
- **Verbindliche Längen-Kappung vor DB-Speicherung (`JobOffer`-Schutz):**
  - `title` ≤ 255 Zeichen
  - `company` ≤ 255 Zeichen
  - `location` ≤ 255 Zeichen
  - `source` ≤ 100 Zeichen
  - `source_message_id` ≤ 255 Zeichen
  - `job_url` ≤ 1000 Zeichen (bei Überschreitung leeren statt DB-`DataError`)

### 5.5 Classifier-Erweiterung (`mail_import/services/classifier.py`)

- In `CATEGORY_KEYWORDS[JobCategory.SOFTWARE_TESTER]` werden folgende Keywords ergänzt:
  - `"testmanager"`
  - `"test manager"`
- Bewertungslogik bleibt unverändert: Treffer im `title` = `+3`, Treffer im `body` = `+1`, bei Gesamtscore `0` → `JobCategory.OTHER`.

---

## 6. Phase 4.7 – Gmail → `JobOffer` Automatisierung (`AP-8`: Service, CLI & UI-Trigger)

### 6.1 Orchestrierungs-Service (`mail_import/services/gmail_importer.py`)

- **Ergebnis-Dataclass:**
  ```python
  @dataclass(frozen=True, slots=True)
  class GmailImportSummary:
      processed_messages: int = 0
      extracted_jobs: int = 0
      created_jobs: int = 0
      skipped_duplicates: int = 0
      failed_messages: int = 0
      errors: tuple[str, ...] = ()
  ```
- **Signatur:**
  ```python
  def import_gmail_jobs(
      *,
      provider_client: GmailProvider | None = None,
      max_results: int = 25,
      provider_key: str | None = None,
      jobs_only: bool = False,
      default_mailbox: str = "",
  ) -> GmailImportSummary:
  ```
- **Ablauf & Fehlertoleranz:**
  1. Routen über `build_gmail_routes(provider_key=provider_key, jobs_only=jobs_only)` bestimmen.
  2. Standard-`GmailProvider` über `settings.BASE_DIR / ".secrets/..."` (bzw. konfigurierte Env-Pfade) initialisieren, falls `provider_client is None`.
  3. Pro Route `iter_message_ids(query=route.gmail_query, max_results=max_results)` aufrufen (Route-/Auth-Initialisierungsfehler wie fehlendes `gmail-credentials.json` werden nach außen propagiert, damit CLI bzw. UI klar melden können).
  4. Pro Nachricht `get_raw_message(message_id)` → `parse_jobs_from_email_bytes(...)` → `import_parsed_job(..., source=parsed.source)`.
  5. Tritt bei einer einzelnen Nachricht eine Exception auf (z. B. fehlender `Date`-Header, defektes MIME, einzelne HTTP-Abfrage fehlgeschlagen), wird `failed_messages += 1`, eine kurze Fehlermeldung in `errors` protokolliert (`logging.warning`) und der Batch mit der nächsten Nachricht fortgesetzt.

### 6.2 Management Command (`mail_import/management/commands/import_gmail_jobs.py`)

- **Aufruf:** `uv run python manage.py import_gmail_jobs [Optionen]`
- **Optionen:**
  - `--max-results <int>`: Maximale Nachrichten pro Route (Default: `25`; Wert `<= 0` → `CommandError`).
  - `--provider <key>`: Importiert nur diesen aktiven `NewsletterProvider` (z. B. `xing`; unbekannter/deaktivierter Key → `CommandError`).
  - `--jobs-only`: Importiert ausschließlich die Route `CareerHub/Jobs`.
  - `--mailbox <email>`: Optionaler Fallback für `source_mailbox`, falls weder Weiterleitungs- noch Empfänger-Header ermittelt werden können.
  - `--non-interactive` (`AP-13`): Deaktiviert den Browser-Consent-Flow (`interactive=False`) für unbeaufsichtigte Läufe im Windows Task Scheduler; bricht bei fehlendem oder abgelaufenem OAuth-Token sofort mit `CommandError` (Exit-Code `!= 0`) ab.
- **Validierung:** Gleichzeitige Angabe von `--provider` und `--jobs-only` wird mit `CommandError` abgelehnt.
- **Ausgabe & Exit-Code:**
  - Gibt strukturierte Zusammenfassung aus (`Verarbeitete Mails`, `Erkannte Stellen`, `Neu erstellt`, `Duplikate übersprungen`, `Fehlerhafte Mails`).
  - Einzelne `failed_messages > 0` geben eine Warnung aus, beenden das Kommando aber normal (Exit-Code `0`), damit bereits erstellte Stellen erhalten bleiben.
  - Fehlende Credentials / ungültige Optionen / fatale API-Fehler lösen `CommandError` aus (Exit-Code `!= 0`).

### 6.3 Web-UI-Import-Button (`mail_import/views.py`, `mail_import/urls.py`, `config/urls.py`, `jobs/job_list.html`)

- **URL:** `path("mail-import/", include("mail_import.urls"))` → `path("gmail/run/", views.run_gmail_import, name="run-gmail")`.
- **View `run_gmail_import(request)`:**
  - Dekoratoren: `@login_required` und `@require_POST`.
  - Liest `scope` aus `request.POST.get("scope", "all")` (`"all"`, `"jobs"`, `"provider:<key>"`; ungültiger Wert → `messages.error` ohne Importlauf).
  - Ruft `import_gmail_jobs(max_results=25, provider_key=..., jobs_only=..., interactive=False)` auf (automatischer Token-Refresh ja, kein blockierender Browser-Consent).
  - **Meldungslogik (Django Messages):**
    - Normaler Lauf: `messages.success(request, f"Gmail-Import abgeschlossen: {summary.created_jobs} neue Stellen importiert, {summary.skipped_duplicates} Duplikate übersprungen ({summary.processed_messages} Mails geprüft).")`
    - Falls `summary.failed_messages > 0`: zusätzlich `messages.warning(request, f"{summary.failed_messages} E-Mail(s) konnten nicht verarbeitet werden.")`
    - Bei `GmailAuthRequiredError` / `FileNotFoundError` / `ValueError` / Gmail-API-/Transportfehler: `messages.error(request, ...)` (kein unbehandelter HTTP `500`, keine sensiblen Stacktraces oder Tokenpfade nach außen; bei abgelaufenem/fehlendem Token Hinweis auf einmaligen CLI-Aufruf).
  - **Redirect:** Sicheres `next`-Ziel über `url_has_allowed_host_and_scheme(...)`, Fallback `redirect("jobs:list")`.
- **UI-Einbindung:** Siehe [ui-design-specification.md](ui-design-specification.md#3-spezifikation-des-v01-gmail-import-buttons-ap-8).

---

## 7. Abnahme- & Testkriterien (Phasen 4.5 – 4.7 & `AP-13`)

Die detaillierte Testmatrix ist in [testing-and-qa.md](testing-and-qa.md) festgelegt. Alle Unit-, CLI- und UI-Tests für `AP-6`, `AP-7`, `AP-8` und `AP-13` laufen ohne Live-Gmail-Zugriff und sind im Gesamtlauf (**157 Tests**) grün.
