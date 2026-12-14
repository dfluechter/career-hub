# 🧪 Teststrategie, Baseline & Qualitätssicherung – Career Hub

> **Dokumenttyp:** Verbindliche QA- und Testspezifikation
> **Verifizierte Baseline:** **118 Tests bestanden (`OK`)** — Stand Umsetzung `AP-6` bis `AP-9`
> **Test-Datenbank:** PostgreSQL (`test_career_hub`, benötigt `CREATEDB` für `career_hub_user`)

---

## 1. Teststrategie & technische Konventionen

1. **Test-Basisklassen:**
   - Reine Logik ohne Datenbankzugriff (`parser`, `classifier`, `provider_config`) verwendet `django.test.SimpleTestCase`.
   - Views, Models, Forms und Importer-Persistenz verwenden `django.test.TestCase` gegen die PostgreSQL-Testdatenbank `test_career_hub`.
2. **Isoliertes `MEDIA_ROOT`:**
   - Jeder Datei-Upload-/Download-/Löschtest (`documents`, `certificates`, `dashboard`) überschreibt `MEDIA_ROOT` mittels `TemporaryDirectory()` und `override_settings`, sodass keine Testdateien im produktiven `media/`-Verzeichnis landen.
3. **Windows-`FileResponse`-Regel:**
   - Bei Download-Tests unter Windows **muss** `response.file_to_stream.close()` im `finally`-Block aufgerufen werden (ohne `response.close()` vorab), damit `TemporaryDirectory.cleanup()` nicht durch offene Dateihandles fehlschlägt.
4. **Keine Live-Netzwerk-/Gmail-Aufrufe:**
   - Automatisierte Tests dürfen niemals echte Google-OAuth-Flows oder Live-Gmail-API-Requests ausführen. Alle Gmail-Interaktionen werden über Fakes/Mocks (`unittest.mock.patch` oder Test-Doubles von `GmailProvider`) und deterministische `EmailMessage`-Byte-Fixtures getestet.

---

## 2. Verifizierte Test-Baseline (`118 Tests`)

Zuletzt ausgeführt und bestätigt nach Umsetzung von `AP-6` bis `AP-9`:

```powershell
uv run python manage.py check
uv run python manage.py test jobs applications documents certificates dashboard mail_import
```

| App / Testmodul | Anzahl Tests | Abgedeckte Schwerpunkte |
|---|---|---|
| `jobs.tests` | `13` | Login-Pflicht Liste/Detail, Detail-404, Filter (`q`, `category`, `status`, `mailbox`, kombiniert, ungültige Kategorie), Status-Update (`POST`, ungültig → 400, `GET` → 405) |
| `applications.tests` | `4` | `Application`-Erstellung & Default-Status, `applications:create` setzt `JobStatus.PREPARING`, Duplikatschutz (`get_or_create`), Login-Pflicht |
| `documents.tests` | `6` | Login-Pflicht, DOCX-Upload, Ablehnung ungültiger Dateien, Deaktivierung, geschützter Download (`FileResponse`), Löschen inkl. Datei-Entfernung |
| `certificates.tests` | `12` | Login-Pflicht, PDF-Upload, Signatur-/Extension-Validierung, `expires_at < issued_at`-Ablehnung, De-/Reaktivierung, Download, Löschen, Filter (`category`, `q`, `state`) |
| `dashboard.tests` | `7` | Login-Pflicht, Zähler inkl. `certificate_count`, `ProjectSettingsTests` (`de-de`, `Europe/Berlin`, `parse_bool`, `parse_allowed_hosts`, `resolve_secret_key`, Hygiene-Check) |
| `mail_import.tests.test_classifier` | `7` | Textnormalisierung & Klassifizierung für alle 5 `JobCategory`-Werte inkl. `testmanager` / `test manager` |
| `mail_import.tests.test_gmail_provider` | `5` | `GmailProvider` Service-Caching, Pagination via `nextPageToken`, non-interaktives `GmailAuthRequiredError` & `FileNotFoundError` |
| `mail_import.tests.test_gmail_importer` | `3` | Batch-Import über beide Routen, Duplikat-Überspringen beim zweiten Lauf, Per-Mail-Fehlertoleranz, Validierung `max_results <= 0` |
| `mail_import.tests.test_import_command` | `5` | CLI `import_gmail_jobs` Defaults, Optionen (`--max-results`, `--provider`, `--jobs-only`, `--mailbox`), Warnungen & `CommandError`-Fälle |
| `mail_import.tests.test_importer` | `8` | `Message-ID`-Normalisierung, `JobOffer`-Anlage, case-insensitiver & nachrichtenübergreifender Duplikatschutz (`linkedin:<id>`), kein Überschreiben |
| `mail_import.tests.test_parser` | `15` | Plaintext-/HTML-Parsing, `detect_source_mailbox`, `detect_job_source`, LinkedIn-Digest, XING HTML & Plaintext + Hash-ID, Newsletter-0-Job-Schutz, Betreffbereinigung & Feld-Kappung |
| `mail_import.tests.test_provider_config` | `24` | `MailProvider`, `MailType`, `NewsletterProvider`, `GmailRoute`, `get_jobs_gmail_route`, `build_gmail_routes` |
| `mail_import.tests.test_views` | `9` | UI-Formular auf `/jobs/`, `POST /mail-import/gmail/run/` (`all`/`jobs`/`provider:xing`, ungültiger Scope, `GET` → 405, Login-Pflicht, Open-Redirect-Schutz, `warning`/`error`-Messages) |
| **Gesamt** | **`118`** | **`Ran 118 tests` — `OK` (`manage.py check`: 0 issues)** |

---

## 3. Verbindliche Testmatrix für offene Arbeitspakete (`AP-6` – `AP-9`)

Für den Abschluss von `v0.1.0` müssen folgende Testfälle ergänzt und nachweislich bestanden werden:

### 3.1 `AP-6` – Label-Routing & Herkunfts-Metadaten

| Testbereich | Verbindliche Testfälle |
|---|---|
| `test_provider_config.py` | `get_jobs_gmail_route()`, `build_gmail_routes()` (Standard: `CareerHub/Jobs` + `xing`, `--jobs-only`, `--provider xing`, Kombination `provider` + `jobs_only` → `ValueError`, deaktivierter Provider → `ValueError`). |
| `test_gmail_provider.py` | `GmailProvider` Service-Caching (nur 1× `build` pro Instanz/Batch), fehlende Credentials → `FileNotFoundError`, `iter_message_ids` & `get_raw_message` Base64-Dekodierung mit gemocktem API-Client. |
| `test_parser.py` | `detect_source_mailbox`: `@web.de` aus `From`/Weiterleitungs-Headern/Body, `Delivered-To`/`To` für `googlemail.com`, Fallback auf `mailbox`-Parameter; `detect_job_source`: `xing`, `linkedin`, `email`. |

### 3.2 `AP-7` – Multi-Job-Parser & Classifier

| Testbereich | Verbindliche Testfälle |
|---|---|
| `test_classifier.py` | `"Testmanager"` und `"Test Manager"` im Titel bzw. Body werden `JobCategory.SOFTWARE_TESTER` zugeordnet. |
| `test_parser.py` | **LinkedIn Multi-Job:** Weitergeleiteter Digest (auch mit Einzel-Betreff `Wg: Firma stellt ein: ...`) extrahiert alle `N` Stellen mit kanonischer URL `https://www.linkedin.com/jobs/view/<id>/`, `source="linkedin"`, `source_message_id="linkedin:<id>"`, deduplizierten Mehrfachlinks pro ID. **XING Newsletter:** HTML- und Plaintext-Extraktion mehrerer `xing.com/jobs/...`-Einträge ohne Tracking-Parameter, `source="xing"`, `source_message_id="xing:<slug_oder_hash>"` ≤ 255 Zeichen. **Einzelmail-Fallback:** Bereinigung von `Wg:`/`Fwd:` (inkl. `\u00a0`) und `<Firma> stellt ein: <Titel>`; Feldlängen-Kappung bei Überlängen (> 255 / > 1000 Zeichen). |

### 3.3 `AP-8` – Batch-Service, CLI & UI-Import-Button

| Testbereich | Verbindliche Testfälle |
|---|---|
| `test_gmail_importer.py` | Vollständiger Batch-Durchlauf mit Fake-`GmailProvider` über beide Routen; Duplikat wird in DB nicht erneut angelegt (`created_jobs` vs. `skipped_duplicates`); fehlerhafte Einzelmail erhöht `failed_messages` und bricht restliche Mails nicht ab; fehlende Credentials propagieren Fehler. |
| `test_import_command.py` | `call_command("import_gmail_jobs", ...)` mit gemocktem Service/Provider: Default-Lauf, `--max-results`, `--provider xing`, `--jobs-only`, `--mailbox`; ungültige Kombination `--provider` + `--jobs-only` und `--max-results 0` werfen `CommandError`; Summary-Ausgabe prüfen. |
| `test_views.py` (`mail_import`) | `POST /mail-import/gmail/run/`: Login-Pflicht (`302` → Login), `GET` abgelehnt (`405`), erfolgreicher Import erzeugt `success`-Message & Redirect auf `jobs:list` (bzw. sicheres `next`), `failed_messages > 0` erzeugt `warning`-Message, OAuth-/FileNotFound-Fehler erzeugt `error`-Message (kein 500er), Button in `GET /jobs/` vorhanden. |

### 3.4 `AP-9` – Konfiguration & Hygiene

| Testbereich | Verbindliche Testfälle |
|---|---|
| `config` / Settings-Tests | `LANGUAGE_CODE == "de-de"`, `TIME_ZONE == "Europe/Berlin"`, `.env`-Auswertung für `DJANGO_DEBUG` / `DJANGO_ALLOWED_HOSTS` / `DJANGO_SECRET_KEY`. |
| Hygiene-Check | Verifikation per Git/Dateiprüfung, dass `landing.html`, Root-`image.png` und `db.sqlite3` entfernt sind. |

---

## 4. Mock- & Fixture-Richtlinien

1. **Anonymisierte Fixtures:** Alle Test-E-Mails in `mail_import/tests/` verwenden synthetische Absender, Firmen und IDs (z. B. `example.com`, `dominik.fluechter@web.de` / `dominik@example.com` ohne echte Passwörter, Tokens oder private Bewerbungstexte).
2. **Keine `.eml`-Altlasten:** E-Mail-Fixtures werden direkt im Python-Testcode mittels `email.message.EmailMessage` aufgebaut (`build_email(...)`) statt als lose `.eml`-Dateien im Repo.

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
- `uv run python manage.py check` und der vollständige Testlauf über alle 6 Apps sind ohne Fehler bestanden.
- Dokumentation (`README.md`, `docs/roadmap.md`, `docs/testing-and-qa.md`) ist auf den tatsächlichen Stand aktualisiert.

### 5.3 Verbindliche Pre-Push-Checkliste

```powershell
git check-ignore .env
git check-ignore .secrets
git check-ignore media
git diff --check
uv run python manage.py check
uv run python manage.py test jobs applications documents certificates dashboard mail_import
git status --short
```
