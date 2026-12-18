# 🧪 Teststrategie, Baseline & Qualitätssicherung – Career Hub

> **Dokumenttyp:** Verbindliche QA- und Testspezifikation
> **Verifizierte Baseline:** **157 Tests bestanden (`OK`)** — Stand Release `v0.3.0` (`AP-1` bis `AP-13` + Dependency-Security-Upgrade `ff41a9b`)
> **Test-Datenbank:** PostgreSQL (`test_career_hub`, benötigt `CREATEDB` für `career_hub_user`)

---

## 1. Teststrategie & technische Konventionen

1. **Test-Basisklassen:**
   - Reine Logik ohne Datenbankzugriff (`parser`, `classifier`, `provider_config`, `test_import_command`) verwendet `django.test.SimpleTestCase`.
   - Views, Models, Forms und Importer-Persistenz verwenden `django.test.TestCase` gegen die PostgreSQL-Testdatenbank `test_career_hub`.
2. **Isoliertes `MEDIA_ROOT`:**
   - Jeder Datei-Upload-/Download-/Löschtest (`documents`, `certificates`, `dashboard`) überschreibt `MEDIA_ROOT` mittels `TemporaryDirectory()` und `override_settings`, sodass keine Testdateien im produktiven `media/`-Verzeichnis landen.
3. **Windows-`FileResponse`-Regel:**
   - Bei Download-Tests unter Windows **muss** `response.file_to_stream.close()` im `finally`-Block aufgerufen werden (ohne `response.close()` vorab), damit `TemporaryDirectory.cleanup()` nicht durch offene Dateihandles fehlschlägt.
4. **Keine Live-Netzwerk-/Gmail-Aufrufe:**
   - Automatisierte Tests dürfen niemals echte Google-OAuth-Flows oder Live-Gmail-API-Requests ausführen. Alle Gmail-Interaktionen werden über Fakes/Mocks (`unittest.mock.patch` oder Test-Doubles von `GmailProvider`) und deterministische `EmailMessage`-Byte-Fixtures getestet.

---

## 2. Verifizierte Test-Baseline (`157 Tests`)

Zuletzt ausgeführt und bestätigt nach Umsetzung von `AP-1` bis `AP-13` und dem Security-Upgrade (`django 5.2.20`, `semver 3.2.2`):

```powershell
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py test jobs applications documents certificates dashboard mail_import
uv run --with pip-audit pip-audit
```

| App / Testmodul | Anzahl Tests | Abgedeckte Schwerpunkte |
|---|---|---|
| `jobs.tests` | `22` | Login-Pflicht Liste/Detail/CRUD, Filter (`q`, `category`, `status`, `mailbox`, Archiv-Ausblendung & `status=archived`), Status-Update, manuelles Anlegen (`manual:<uuid>`, leeres Postfach), Bearbeiten unter Schutz technischer Import-Felder, Archivieren & Wiederherstellen (mit/ohne Bewerbung) |
| `applications.tests` | `20` | `Application`-Erstellung & M2M-Zertifikate, Erhalt inaktiver Alt-Zuordnungen, `applications:create` → direkter Redirect auf Edit, `ApplicationForm` (Auto-`submitted_at`, gruppierte Zertifikate, `ADR-007`-Status-Trennung), sicheres `next`-Handling, Filter (`q`, `status`), `POST`-Löschen ohne `JobOffer`-Statusänderung |
| `documents.tests` | `6` | Login-Pflicht, DOCX-Upload, Ablehnung ungültiger Dateien, Deaktivierung, geschützter Download (`FileResponse`), Löschen inkl. Datei-Entfernung |
| `certificates.tests` | `12` | Login-Pflicht, PDF-Upload, Signatur-/Extension-Validierung, `expires_at < issued_at`-Ablehnung, De-/Reaktivierung, Download, Löschen, Filter (`category`, `q`, `state`) |
| `dashboard.tests` | `8` | Login-Pflicht, Zähler inkl. `certificate_count`, Ausschluss archivierter Stellen (`job_count` & `latest_jobs`), `ProjectSettingsTests` (`de-de`, `Europe/Berlin`, `.env`-Parser, Hygiene-Check) |
| `mail_import.tests.test_classifier` | `7` | Textnormalisierung & Klassifizierung für alle 5 `JobCategory`-Werte inkl. `testmanager` / `test manager` |
| `mail_import.tests.test_gmail_provider` | `5` | `GmailProvider` Service-Caching, Pagination via `nextPageToken`, non-interaktives `GmailAuthRequiredError` & `FileNotFoundError` |
| `mail_import.tests.test_gmail_importer` | `7` | Batch-Import über Routen (inkl. weitergeleiteter StepStone-/Indeed-Newsletter), Idempotenz, Fehlertoleranz, CLI-Option `--non-interactive` inkl. `GmailAuthRequiredError` → `CommandError` |
| `mail_import.tests.test_import_command` | `5` | CLI `import_gmail_jobs` Defaults, Optionen (`--max-results`, `--provider`, `--jobs-only`, `--mailbox`), Warnungen & `CommandError`-Fälle |
| `mail_import.tests.test_importer` | `8` | `Message-ID`-Normalisierung, `JobOffer`-Anlage, case-insensitiver & nachrichtenübergreifender Duplikatschutz (`linkedin:<id>`), kein Überschreiben |
| `mail_import.tests.test_parser` | `20` | Plaintext-/HTML-Parsing, `detect_source_mailbox`, `detect_job_source`, LinkedIn-Digest, XING HTML & Plaintext + Hash-ID, StepStone & Indeed Multi-Job-Parser (HTML & Plaintext, `offerid`/`jk`-Kanonisierung), Newsletter-0-Job-Schutz, Betreffbereinigung & Feld-Kappung |
| `mail_import.tests.test_provider_config` | `28` | `MailProvider`, `MailType`, `NewsletterProvider` (`xing`, `linkedin`, `stepstone`, `indeed`), `GMAIL`- vs. `WEBDE`-Query, `get_gmail_routed_newsletter_providers`, `GmailRoute`, `build_gmail_routes` |
| `mail_import.tests.test_views` | `9` | UI-Formular auf `/jobs/` (inkl. aller 4 Provider), `POST /mail-import/gmail/run/` (`all`/`jobs`/`provider:*`, ungültiger Scope, `GET` → 405, Login-Pflicht, Open-Redirect-Schutz, `warning`/`error`-Messages) |
| **Gesamt** | **`157`** | **`Ran 157 tests` — `OK` (`manage.py check`: 0 issues · `pip-audit`: 0 Schwachstellen)** |

---

## 3. Abgedeckte Testmatrix (`AP-6` – `AP-13`)

### 3.1 `AP-6` – Label-Routing & Herkunfts-Metadaten (`Umgesetzt`)

| Testbereich | Abgedeckte Testfälle |
|---|---|
| `test_provider_config.py` | `get_jobs_gmail_route()`, `build_gmail_routes()` (Standard, `--jobs-only`, `--provider`, Kombination `provider` + `jobs_only` → `ValueError`, deaktivierter Provider → `ValueError`). |
| `test_gmail_provider.py` | `GmailProvider` Service-Caching, fehlende Credentials → `FileNotFoundError`, `iter_message_ids` & `get_raw_message` Base64-Dekodierung mit gemocktem API-Client. |
| `test_parser.py` | `detect_source_mailbox` (`@web.de` aus Headern/Body vs. Gmail-Empfänger vs. Fallback) und `detect_job_source` (`xing`, `linkedin`, `stepstone`, `indeed`, `email`). |

### 3.2 `AP-7` – Multi-Job-Parser & Classifier (`Umgesetzt`)

| Testbereich | Abgedeckte Testfälle |
|---|---|
| `test_classifier.py` | `"Testmanager"` und `"Test Manager"` im Titel bzw. Body → `JobCategory.SOFTWARE_TESTER`. |
| `test_parser.py` | LinkedIn-Digest (`linkedin:<id>`, kanonische URL), XING HTML & Plaintext (`xing:<slug_oder_hash>` ≤ 255 Zeichen), Einzelmail-Fallback (`Wg:`/`Fwd:` inkl. `\u00a0`, `<Firma> stellt ein: <Titel>`) & Feldlängen-Kappung. |

### 3.3 `AP-8` – Batch-Service, CLI & UI-Import-Button (`Umgesetzt`)

| Testbereich | Abgedeckte Testfälle |
|---|---|
| `test_gmail_importer.py` | Batch-Durchlauf mit Fake-`GmailProvider`, Duplikat-Schutz bei Wiederholung, Per-Mail-Fehlertoleranz, Validierung `max_results <= 0`. |
| `test_import_command.py` | `call_command("import_gmail_jobs", ...)`: Defaults, Optionen, Warnungen und `CommandError`-Fälle. |
| `test_views.py` (`mail_import`) | `POST /mail-import/gmail/run/`: Login-Pflicht, `GET` → 405, `success`/`warning`/`error`-Messages, Open-Redirect-Schutz. |

### 3.4 `AP-9` – Konfiguration & Hygiene (`Umgesetzt`)

| Testbereich | Abgedeckte Testfälle |
|---|---|
| `dashboard/tests.py` | `LANGUAGE_CODE == "de-de"`, `TIME_ZONE == "Europe/Berlin"`, `.env`-Auswertung (`parse_bool`, `parse_allowed_hosts`, `resolve_secret_key`), Entfernung der Altlasten (`landing.html`, Root-`image.png`, `db.sqlite3`). |

### 3.5 `AP-10` & `AP-11` – Bewerbungs-Bearbeitung, Zertifikats-M2M, Filter & Löschen (`Umgesetzt`)

| Testbereich | Abgedeckte Testfälle |
|---|---|
| `applications/tests.py` | M2M-Zuordnung `Application.certificates`, Validierung & Erhalt historisch zugeordneter inaktiver Dokumente/Zertifikate, automatisches `submitted_at` bei Status `Beworben`, Erhalt bestehender `submitted_at`-Werte, Kategorie-Gruppierung inkl. `Abgelaufen`-Badge, `next`-Open-Redirect-Schutz, Filter (`q`, `status`), `POST`-Löschen ohne `JobOffer.status`-Änderung (`ADR-007`). |

### 3.6 `AP-12` – Manuelles `JobOffer`-CRUD & Archivieren (`Umgesetzt`)

| Testbereich | Abgedeckte Testfälle |
|---|---|
| `jobs/tests.py` & `dashboard/tests.py` | Manuelle Anlage (`/jobs/new/`) mit `manual:<uuid>` und leerem `source_mailbox`, Bearbeiten importierter Stellen unter Schutz von `source_message_id` & `source_mailbox`, `JobStatus.ARCHIVED`-Ausblendung in `/jobs/` und Dashboard, gezieltes Einblenden über `?status=archived`, `POST /jobs/<pk>/archive/` (Archivieren & Wiederherstellen auf `NEW` bzw. `PREPARING`). |

### 3.7 `AP-13` – Weitere Newsletter-Provider & lokaler Windows-Zeitplan (`Umgesetzt`)

| Testbereich | Abgedeckte Testfälle |
|---|---|
| `mail_import/tests/*` & PowerShell-Check | `linkedin`, `stepstone`, `indeed` als `WEBDE`-Weiterleitungs-Provider mit Label-only-Query, alle 4 Provider im UI-Dropdown, StepStone-/Indeed-Multi-Job-Parser (HTML & Plaintext, Dedupe, `offerid`/`jk`-Kanonisierung, 0-Job-Schutz), CLI `--non-interactive` (`interactive=False`, `GmailAuthRequiredError` → `CommandError`), PowerShell-AST-Prüfung für `scripts/run_gmail_import.ps1` und `scripts/register_gmail_import_task.ps1`. |

---

## 4. Mock- & Fixture-Richtlinien

1. **Anonymisierte Fixtures:** Alle Test-E-Mails in `mail_import/tests/` verwenden synthetische Absender, Firmen und IDs ohne echte Passwörter, Tokens oder private Bewerbungstexte.
2. **Keine `.eml`-Altlasten:** E-Mail-Fixtures werden direkt im Python-Testcode mittels `email.message.EmailMessage` aufgebaut statt als lose `.eml`-Dateien im Repo.

---

## 5. Definition of Ready (DoR), Definition of Done (DoD) & Pre-Push-Checkliste

### 5.1 Definition of Ready (DoR) für ein Arbeitspaket

- Fachliche Anforderungen und Akzeptanzkriterien sind in [requirements.md](requirements.md) und der zugehörigen Fachspezifikation eindeutig definiert.
- Betroffene Models, URLs, Views und Templates sind in [architecture.md](architecture.md) bzw. [ui-design-specification.md](ui-design-specification.md) benannt.
- Keine offenen Design-Fragen (ggf. ADR in [adr.md](adr.md) ergänzt).

### 5.2 Definition of Done (DoD)

- Implementierung entspricht exakt der Spezifikation und den bestehenden Code-Konventionen.
- Alle neuen Pfade und Fehlerfälle sind durch automatisierte Tests abgedeckt.
- Bei Template-/CSS-Änderungen wurde `uv run python manage.py tailwind build` ausgeführt.
- Bei Model-Änderungen wurden `makemigrations` und `migrate` ausgeführt und Migrationen geprüft.
- `uv run python manage.py check`, der vollständige Testlauf über alle 6 Apps und `pip-audit` sind ohne Fehler bestanden.
- Dokumentation (`README.md`, `docs/roadmap.md`, `docs/testing-and-qa.md`) ist auf den tatsächlichen Stand aktualisiert.

### 5.3 Verbindliche Pre-Push-Checkliste

```powershell
git check-ignore .env
git check-ignore .secrets
git check-ignore media
git check-ignore logs
git diff --check
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py test jobs applications documents certificates dashboard mail_import
uv run --with pip-audit pip-audit
git status --short
```
