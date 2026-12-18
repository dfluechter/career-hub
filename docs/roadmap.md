# 🗺️ Roadmap, Arbeitspakete & Release-Plan – Career Hub

> **Dokumenttyp:** Verbindlicher Umsetzungs- und Meilensteinplan
> **Aktueller Stand:** `AP-1` bis `AP-13` Code & Tests umgesetzt (**157 Tests** bestanden — **`v0.2.0` vollständig umgesetzt**)
> **Nächstes Ziel:** Optionale Live-Import-Abnahme & lokale Aktivierung des Windows-Zeitplans (`.\scripts\register_gmail_import_task.ps1`)

---

## 1. Projektphasen-Übersicht

| Phase | Inhalt | Status |
|---|---|---|
| Phase 1 | Django 5.2, PostgreSQL 17.x, Auth (`login`/`logout`), Sidebar-Layout | ✅ Abgeschlossen |
| Phase 2 | `JobOffer`-Domäne, Suche, Filter (`q`, `category`, `status`, `mailbox`), Pagination, Detail & Status-Update | ✅ Abgeschlossen |
| Phase 3 | `Application`-Verwaltung, `Document`-Verwaltung (`.docx`), `Certificate`-Verwaltung (`.pdf`) | ✅ Abgeschlossen |
| Phase 4.1 – 4.4 | `mail_import`: MIME-Parser, Keyword-Classifier, duplikatsicherer Importer, `NewsletterProvider`-Config, Gmail OAuth Read-Only | ✅ Abgeschlossen |
| `AP-5` | UI/UX-Integration Zertifikate in Dashboard & Navigation, Dark-UI-Login, `job.source`-Badge, initialer Spec-Stand | ✅ Abgeschlossen (`052faed`) |
| **Phase 4.5 (`AP-6`)** | **Gmail Label Routing & Herkunfts-Metadaten** | ✅ Abgeschlossen |
| **Phase 4.6 (`AP-7`)** | **Multi-Job- & Newsletter-Parser (LinkedIn & XING) + Classifier-Update** | ✅ Abgeschlossen |
| **Phase 4.7 (`AP-8`)** | **Batch-Service, CLI `import_gmail_jobs` & Web-UI-Import-Button** | ✅ Abgeschlossen |
| **Hardening (`AP-9`)** | **`.env`-Settings (`SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`), `de-de`/`Europe/Berlin` & Altlasten-Bereinigung** | ✅ Abgeschlossen |
| **`AP-10` & `AP-11`** | **Bewerbungs-Bearbeitung in der Web-UI, Zertifikats-Zuordnung (M2M), Filter & Löschen** | ✅ Abgeschlossen |
| **`AP-12`** | **Manuelles `JobOffer`-CRUD (`/jobs/new/`, `/jobs/<pk>/edit/`) & Archivieren (`JobStatus.ARCHIVED`)** | ✅ Abgeschlossen |
| **`AP-13`** | **Weitere verifizierte Newsletter-Provider (`linkedin`, `stepstone`, `indeed`), Multi-Job-Parser, `--non-interactive` & lokaler Windows-Zeitplan** | ✅ Abgeschlossen |

---

## 2. Abhängigkeitsdiagramm bis `v0.2.0`

```mermaid
flowchart LR
    AP5["AP-5: UI/Dashboard/Specs (Fertig)"] --> AP6["AP-6: Label-Routing & Herkunfts-Metadaten"]
    AP6 --> AP7["AP-7: LinkedIn/XING Multi-Job-Parser & Classifier"]
    AP7 --> AP8["AP-8: Batch-Service, CLI & UI-Import-Button"]
    AP5 --> AP9["AP-9: Settings-Hardening & Altlasten-Bereinigung"]
    AP8 --> REL["Release v0.1.0 Abnahme"]
    AP9 --> REL
    REL --> AP10["AP-10: Bewerbungen Web-UI Edit"]
    AP10 --> AP11["AP-11: Zertifikate an Bewerbungen"]
    REL --> AP12["AP-12: JobOffer Web-UI CRUD"]
    REL --> AP13["AP-13: Weitere Provider & lokaler Scheduler"]
```

---

## 3. Offene Arbeitspakete für Release `v0.1.0`

### `AP-6`: Gmail Label Routing & Herkunfts-Metadaten (Phase 4.5)
- **Spezifikation:** [mail-import-specification.md §4](mail-import-specification.md#4-phase-45--gmail-label-routing--herkunfts-metadaten-ap-6)
- **Umfang:**
  - `GmailRoute`, `JOBS_GMAIL_LABEL`, `get_jobs_gmail_route()`, `build_gmail_routes()` in `mail_import/providers/config.py`.
  - Service-Caching und optionale Env-Pfadkonfiguration in `mail_import/providers/gmail.py`.
  - `detect_source_mailbox(...)` (`@web.de` vs. Gmail-Empfänger) und `detect_job_source(...)` (`xing`, `linkedin`, `email`).
- **Abnahme:** Tests in `test_provider_config.py`, `test_gmail_provider.py`, `test_parser.py` grün.

### `AP-7`: Multi-Job- & Newsletter-Parser + Classifier (Phase 4.6)
- **Spezifikation:** [mail-import-specification.md §5](mail-import-specification.md#5-phase-46--multi-job---newsletter-parser-ap-7)
- **Umfang:**
  - `parse_jobs_from_email_bytes(...) -> list[ParsedJobEmail]` (unter Erhalt von `parse_email_bytes(...)`).
  - LinkedIn Multi-Job-Extraktion (`/jobs/view/<id>`, kanonische URL, `linkedin:<id>`).
  - XING-Extraktion (HTML-Anker + Plaintext-Fallback, URL-Bereinigung, `xing:<slug_oder_hash>`).
  - Einzelmail-Betreffbereinigung (`Wg:`/`Fwd:` inkl. `\u00a0`, `<Firma> stellt ein: <Titel>`) & Feldlängen-Kappung.
  - `JobCategory.SOFTWARE_TESTER` um `"testmanager"` und `"test manager"` erweitern.
- **Abnahme:** Alle neuen Parser- und Classifier-Tests grün; Duplikatschutz über `source_message_id` nachgewiesen.

### `AP-8`: Batch-Service, CLI & Web-UI-Import-Button (Phase 4.7)
- **Spezifikation:** [mail-import-specification.md §6](mail-import-specification.md#6-phase-47--gmail--joboffer-automatisierung-ap-8-service-cli--ui-trigger) & [ui-design-specification.md §3](ui-design-specification.md#3-spezifikation-des-v01-gmail-import-buttons-ap-8)
- **Umfang:**
  - `mail_import/services/gmail_importer.py` mit `GmailImportSummary` und `import_gmail_jobs(...)`.
  - `mail_import/management/commands/import_gmail_jobs.py` (`--max-results`, `--provider`, `--jobs-only`, `--mailbox`).
  - `mail_import/urls.py`, `mail_import/views.py` (`run_gmail_import`, `POST /mail-import/gmail/run/`) und Einbindung in `config/urls.py`.
  - Button **„Gmail-Import starten“** im Header von `templates/jobs/job_list.html` + `tailwind build`.
- **Abnahme:** Batch-, CLI- und View-Tests grün; manueller Test mit lokalem Gmail-Postfach erfolgreich (inkl. zweitem Durchlauf mit `0` Duplikaten).

### `AP-9`: Konfigurations-Hardening, Lokalisierung & Hygiene
- **Spezifikation:** [security-and-operations.md §3 & §6](security-and-operations.md)
- **Umfang:**
  - `config/settings.py`: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS` aus `.env`; `LANGUAGE_CODE = "de-de"`; `TIME_ZONE = "Europe/Berlin"`.
  - `.env.example` um `DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost` ergänzen.
  - Entfernen von `dashboard/templates/dashboard/landing.html`, Root-`image.png` und `db.sqlite3`.
- **Abnahme:** `manage.py check` und komplette Test-Suite grün; Altlasten nicht mehr im Repo vorhanden.

---

## 4. Release-Abnahmekriterien für `v0.1.0`

Release `v0.1.0` gilt erst als abgenommen, wenn **alle** folgenden Punkte erfüllt sind:

1. Alle Anforderungen mit Ziel `v0.1.0` in [requirements.md](requirements.md) stehen auf `Umgesetzt`.
2. `uv run python manage.py check` liefert `0` Probleme.
3. `uv run python manage.py test jobs applications documents certificates dashboard mail_import` läuft vollständig ohne übersprungene Tests durch.
4. `git check-ignore .env`, `git check-ignore .secrets` und `git check-ignore media` bestätigen den Ausschluss sensibler Daten.
5. `git diff --check` meldet keine Whitespace- oder Konfliktfehler.
6. Ein einmaliger End-to-End-Import über den UI-Button auf `/jobs/` und über `uv run python manage.py import_gmail_jobs` zeigt bei direkter Wiederholung `0` neu angelegte Duplikate *(Hinweis: Nach Ablauf des lokalen OAuth-Tokens muss der Nutzer diesen ersten Browser-Consent-Lauf einmalig lokal im Terminal anstoßen).*

---

## 5. Geplante Arbeitspakete für `v0.2.0`

| Paket | Titel | Kernumfang | Abhängigkeiten |
|---|---|---|---|
| `AP-10` | **Bewerbungs-Bearbeitung in der Web-UI** ✅ | View/Form `/applications/<pk>/edit/` für `cv`, `cover_letter`, `status`, `notes`, `submitted_at` (inkl. Auto-Zeitstempel bei `Beworben`, Erhalt inaktiver Alt-Zuordnungen, `next`-Rücksprung); Filter (`q`, `status`) & Löschen (`POST /applications/<pk>/delete/`) in `/applications/`; Edit-Buttons in `application_list.html` und `job_detail.html` (`FR-APP-04`). | `v0.1.0` |
| `AP-11` | **Zertifikate an Bewerbungen** ✅ | M2M-Feld `Application.certificates` + Migration (`0003`) + Admin `filter_horizontal`; nach Kategorie gruppierte Checkbox-Auswahl im Bewerbungsformular und Anzeige/PDF-Download in `/applications/` (`FR-APP-05`). | `AP-10` |
| `AP-12` | **Manuelles JobOffer-CRUD in der Web-UI** ✅ | Views/Formulare `/jobs/new/` und `/jobs/<pk>/edit/` (inkl. `manual:<uuid>`-ID, optionalem `source_mailbox`, Schutz technischer Import-Felder) sowie `JobStatus.ARCHIVED` + `POST /jobs/<pk>/archive/` (`FR-JOB-06`). | `v0.1.0` |
| `AP-13` | **Weitere Newsletter-Anbieter & lokaler Zeitplan** ✅ | Freischaltung der verifizierten WEB.DE-Weiterleitungs-Anbieter `linkedin` (`jobalerts-noreply@linkedin.com`), `stepstone` (`info@email.stepstone.de`) und `indeed` (`no-reply@indeed.com`) inkl. Label-only-Query, StepStone-/Indeed-Multi-Job-Parser, UI-Dropdown, `--non-interactive`-CLI-Flag sowie PowerShell-Skripten (`scripts/run_gmail_import.ps1`, `scripts/register_gmail_import_task.ps1`) und `logs/` in `.gitignore`. | `v0.1.0` |
