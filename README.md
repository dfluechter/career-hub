# 💼 Career Hub

![Career Hub – persönliches Bewerbungsmanagement](docs/images/career-hub-hero.png)

> Persönliches, lokal betriebenes Bewerbungsmanagement mit Django 5.2, PostgreSQL 17.x, Tailwind CSS v4 und einer Gmail-basierten Multi-Provider-Import-Pipeline für Stellenangebote.

## 🚀 Aktueller Stand (`v0.3.0`)

Career Hub verwaltet Stellenangebote, Bewerbungen, Word-Bewerbungsunterlagen (`.docx`) und PDF-Zertifikate (`.pdf`) vollständig in einer einheitlichen Dark-UI-Weboberfläche. Alle geplanten Arbeitspakete (`AP-1` bis `AP-13`) sind umgesetzt und mit **157 automatisierten Tests** abgesichert.

Die Mail-Import-Pipeline verarbeitet aktuell **5 Gmail-Routen**:

1. **Einzelstellen & manuelle WEB.DE-Weiterleitungen** → `CareerHub/Jobs`
2. **XING-Jobnewsletter (direkt in Gmail)** → `CareerHub/Newsletter/XING` (`from:jobs@mail.xing.com`)
3. **LinkedIn-Newsletter (WEB.DE-Weiterleitung)** → `CareerHub/Newsletter/LinkedIn` (`jobalerts-noreply@linkedin.com`)
4. **StepStone-Newsletter (WEB.DE-Weiterleitung)** → `CareerHub/Newsletter/StepStone` (`info@email.stepstone.de`)
5. **Indeed-Newsletter (WEB.DE-Weiterleitung)** → `CareerHub/Newsletter/Indeed` (`no-reply@indeed.com`)

Der Import kann über **drei Wege** ausgelöst werden (alle über denselben Orchestrierungs-Service):
- **Web-UI-Button** auf `/jobs/` (`POST /mail-import/gmail/run/` mit Quellen-Auswahl)
- **CLI** (`uv run python manage.py import_gmail_jobs [--non-interactive]`)
- **Optionaler lokaler Windows-Zeitplan** (`scripts/run_gmail_import.ps1` & `scripts/register_gmail_import_task.ps1`)

## 🧭 Mail-Architektur

```text
XING Newsletter ───────────────► Gmail (direkt)
                                  └─ CareerHub/Newsletter/XING (label + from)
                                              │
WEB.DE ─► Weiterleitung ────────► Gmail
                                  ├─ CareerHub/Newsletter/LinkedIn  (label-only)
                                  ├─ CareerHub/Newsletter/StepStone (label-only)
                                  ├─ CareerHub/Newsletter/Indeed    (label-only)
                                  └─ CareerHub/Jobs                 (label-only)
                                              │
                                              ▼
                       Multi-Job-Parser (LinkedIn, XING, StepStone, Indeed)
                                 & Generic Mail Parser (Fallback)
                                              │
                                              ▼
                                          Classifier
                                              │
                                              ▼
                                           Importer
                               (source_message_id-Duplikatschutz)
                                              │
                                              ▼
                                    JobOffer (PostgreSQL)
```

## 🏷️ Gmail-Labels

```text
CareerHub/
├── Jobs
└── Newsletter/
    ├── XING
    ├── LinkedIn
    ├── StepStone
    └── Indeed
```

| Route / Label | Eingang | Bestätigter Absender | Gmail-Query |
|---|---|---|---|
| `CareerHub/Jobs` | Manuelle Einzelstellen / Weiterleitungen | beliebig | `label:CareerHub/Jobs` |
| `CareerHub/Newsletter/XING` | Direkt in Gmail (`MailProvider.GMAIL`) | `jobs@mail.xing.com` | `label:CareerHub/Newsletter/XING from:jobs@mail.xing.com` |
| `CareerHub/Newsletter/LinkedIn` | WEB.DE-Weiterleitung (`MailProvider.WEBDE`) | `jobalerts-noreply@linkedin.com` | `label:CareerHub/Newsletter/LinkedIn` |
| `CareerHub/Newsletter/StepStone` | WEB.DE-Weiterleitung (`MailProvider.WEBDE`) | `info@email.stepstone.de` | `label:CareerHub/Newsletter/StepStone` |
| `CareerHub/Newsletter/Indeed` | WEB.DE-Weiterleitung (`MailProvider.WEBDE`) | `no-reply@indeed.com` | `label:CareerHub/Newsletter/Indeed` |

## ⚙️ Konfigurierbare Newsletter-Anbieter

Newsletter-Anbieter werden zentral in `mail_import/providers/config.py` als unveränderliche `NewsletterProvider`-Objekte gepflegt (`ADR-010`). Jeder Anbieter gehört exakt zu einem `MailProvider` (`gmail` oder `webde`) und wird erst nach Echtmail-Verifizierung aktiviert. Weitere Anbieter wie `jobware` können dort ohne Umbau der Pipeline ergänzt werden.

## ✅ Funktionsumfang

- 📊 **Dashboard:** KPI-Karten (aktive Stellen, Bewerbungen, Dokumente, Zertifikate), Top-5-Stellen und Zielprofil-Quicklinks
- 💼 **Stellenangebote (`jobs`):** Suche, kombinierbare Filter (`q`, `category`, `status`, `mailbox`), Pagination, manuelles Erstellen/Bearbeiten (`/jobs/new/`, `/jobs/<pk>/edit/` inkl. `manual:<uuid>`), Status-Update und Archivieren/Wiederherstellen (`JobStatus.ARCHIVED`)
- 📝 **Bewerbungen (`applications`):** Anlage aus Job-Detail, Web-UI-Bearbeitung (`/applications/<pk>/edit/`), automatischer `submitted_at`-Zeitstempel bei Status `Beworben`, Erhalt historisch zugeordneter inaktiver Unterlagen, Notizen-Vorschau, Suche & Status-Filter sowie Löschen ohne `JobOffer`-Status-Manipulation (`ADR-007`)
- 📄 **Dokumente (`documents`):** CRUD, Aktiv/Inaktiv und geschützter Download für `.docx`-Lebensläufe und -Anschreiben (max. 10 MB, ZIP-/XML-Prüfung)
- 🎓 **Zertifikate (`certificates`):** CRUD, Filter, Aktiv/Inaktiv, geschützter PDF-Download (max. 15 MB, `%PDF-`-Prüfung) und nach Kategorie gruppierte M2M-Zuordnung zu Bewerbungen
- ✉️ **Mail-Import (`mail_import`):** Gmail OAuth 2.0 (`gmail.readonly`), Label-Routing, Multi-Job-Parser für **LinkedIn**, **XING**, **StepStone** und **Indeed**, Keyword-Classifier, nachrichtenübergreifender Duplikatschutz (`source_message_id`), Web-UI-Import-Button, CLI (`--non-interactive`) und lokale PowerShell-Zeitplan-Skripte

## 🧰 Tech Stack

| Tool | Version / Vorgabe | Zweck |
|---|---|---|
| 🐍 Python | `>=3.12` | Laufzeit |
| 🌐 Django | `>=5.2.20,<5.3` | Webframework (inkl. Security-Patches) |
| 🐘 PostgreSQL | 17.x lokal | Datenbank |
| 🎨 django-tailwind-cli | `>=4.8.2` | Lokales Tailwind CSS v4 (ohne Runtime-CDNs) |
| 📧 google-api-python-client | `>=2.202.0` | Gmail API |
| 🔐 google-auth-oauthlib | `>=1.5.0` | Gmail OAuth 2.0 |
| 🔑 google-auth-httplib2 | `>=0.4.4` | Google Auth Transport |
| 🗃️ psycopg | `>=3.3.6` | PostgreSQL-Treiber |
| 🔐 python-dotenv | `>=1.2.4` | `.env`-Konfiguration |
| 📦 uv | Projektverwaltung | Pakete & Lockfile (`uv.lock`) |

Aktuelles Release-Tag: **`v0.3.0`** (alle Arbeitspakete `AP-1` bis `AP-13` umgesetzt).

## 📁 Relevante Projektstruktur

```text
career-hub/
├── applications/
├── assets/css/tailwind.css
├── certificates/
├── config/
├── dashboard/
├── docs/
│   ├── README.md
│   ├── adr.md
│   ├── architecture.md
│   ├── mail-import-specification.md
│   ├── requirements.md
│   ├── roadmap.md
│   ├── security-and-operations.md
│   ├── testing-and-qa.md
│   ├── ui-design-specification.md
│   └── images/
├── documents/
├── jobs/
├── mail_import/
│   ├── management/commands/
│   │   └── import_gmail_jobs.py
│   ├── providers/
│   │   ├── config.py
│   │   └── gmail.py
│   ├── services/
│   │   ├── classifier.py
│   │   ├── gmail_importer.py
│   │   ├── importer.py
│   │   └── parser.py
│   ├── tests/
│   ├── urls.py
│   └── views.py
├── scripts/
│   ├── register_gmail_import_task.ps1
│   └── run_gmail_import.ps1
├── templates/
├── .env.example
├── .gitattributes
├── .gitignore
├── manage.py
├── pyproject.toml
└── uv.lock
```

## 📥 Lokal klonen

```powershell
Set-Location "D:\dev"
git clone https://github.com/dfluechter/career-hub.git
Set-Location ".\career-hub"
uv sync
```

## 🔐 Lokale Konfiguration

```powershell
Copy-Item -LiteralPath ".env.example" -Destination ".env"
```

Beispiel:

```text
DJANGO_SECRET_KEY=change-me
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost

DATABASE_NAME=career_hub
DATABASE_USER=career_hub_user
DATABASE_PASSWORD=change-me
DATABASE_HOST=localhost
DATABASE_PORT=5432
```

`.env`, `.secrets/`, `media/` und `logs/` sind per `.gitignore` ausgeschlossen und dürfen niemals committed werden.

## 🐘 PostgreSQL

```powershell
psql -U postgres -h localhost -d postgres
```

```sql
CREATE ROLE career_hub_user WITH LOGIN PASSWORD 'DEIN_LOKALES_PASSWORT';
CREATE DATABASE career_hub OWNER career_hub_user;
ALTER ROLE career_hub_user CREATEDB;
```

Anschließend Migrationen anwenden und Admin-Zugang anlegen:

```powershell
uv run python manage.py migrate
uv run python manage.py createsuperuser
```

## 🔐 Gmail OAuth & Lokaler Zeitplan

Lokale Secret-Struktur:

```text
.secrets/
├── gmail-credentials.json
└── gmail-token.json
```

Die Anwendung verwendet ausschließlich den Gmail-Read-only-Scope:

```text
https://www.googleapis.com/auth/gmail.readonly
```

Import per CLI ausführen:

```powershell
uv run python manage.py import_gmail_jobs
uv run python manage.py import_gmail_jobs --provider stepstone
uv run python manage.py import_gmail_jobs --jobs-only
uv run python manage.py import_gmail_jobs --non-interactive
```

Optionalen lokalen Windows-Zeitplan einrichten (Standard: alle 2 Stunden, schreibt rotierendes Log nach `logs/gmail-import.log`):

```powershell
.\scripts\run_gmail_import.ps1
.\scripts\register_gmail_import_task.ps1
.\scripts\register_gmail_import_task.ps1 -Unregister
```

## ▶️ Entwicklungsserver

```powershell
uv run python manage.py check
uv run python manage.py runserver
```

Lokale Bereiche:

```text
http://127.0.0.1:8000/dashboard/
http://127.0.0.1:8000/jobs/
http://127.0.0.1:8000/applications/
http://127.0.0.1:8000/documents/
http://127.0.0.1:8000/certificates/
http://127.0.0.1:8000/admin/
```

## 📚 Dokumentation

Die vollständigen Projektanforderungen, Architektur- und Betriebsvorgaben liegen gebündelt unter [`docs/`](docs/README.md):

- [Dokumentations-Index](docs/README.md) — Übersicht & Lesereihenfolge
- [Projektanforderungen (PRD)](docs/requirements.md) — Scope, funktionale & nicht-funktionale Anforderungen, Glossar
- [Systemarchitektur & Datenmodell](docs/architecture.md) — App-Struktur, ER-Diagramm, URL-Verträge
- [Architecture Decision Records](docs/adr.md) — Verbindliche Entscheidungen (`ADR-001` bis `ADR-011`)
- [Mail-Import-Spezifikation](docs/mail-import-specification.md) — Routing, Multi-Job-Parser (LinkedIn, XING, StepStone, Indeed), CLI & UI-Trigger
- [UI/UX-Spezifikation](docs/ui-design-specification.md) — Dark-UI Designsystem, Screens & Barrierefreiheit
- [Sicherheit & Lokaler Betrieb](docs/security-and-operations.md) — `.env`-Hardening, Gmail OAuth, Windows-Zeitplan, Backup & Hygiene
- [Teststrategie & QA](docs/testing-and-qa.md) — Verifizierte Baseline (`157 Tests`), Testmatrix & Pre-Push-Checkliste
- [Roadmap & Arbeitspakete](docs/roadmap.md) — Meilensteine `AP-1` bis `AP-13` & Abnahmekriterien

## 🧪 Tests & Security-Checks

Nach Änderungen immer den aktuellen Test- und Abhängigkeitsstand prüfen (verifizierte Baseline: **157 Tests**, `pip-audit`: **0 Schwachstellen**):

```powershell
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py test jobs applications documents certificates dashboard mail_import
uv run --with pip-audit pip-audit
```

Einzelne Testmodule für den Mail-Import:

```powershell
uv run python manage.py test mail_import -v 2
uv run python manage.py test mail_import.tests.test_parser -v 2
uv run python manage.py test mail_import.tests.test_provider_config -v 2
uv run python manage.py test mail_import.tests.test_gmail_importer -v 2
```

## 🗺️ Projektstatus

```text
Phase 1    Django / PostgreSQL / Auth                        ✅
Phase 2    JobOffer / Filter / Details                       ✅
Phase 3    Applications / Documents / Zertifikate            ✅
AP-5       UI / Dashboard / Zertifikate                      ✅
AP-6       Gmail Label Routing & Metadaten                   ✅
AP-7       LinkedIn/XING Multi-Job-Parser & Classifier       ✅
AP-8       Batch-Service, CLI & Web-UI-Import-Button         ✅
AP-9       Settings-Hardening (.env, de-de) & Hygiene        ✅
AP-10      Bewerbungs-Bearbeitung, Filter & Löschen (UI)     ✅
AP-11      M2M-Zertifikate an Bewerbungen (gruppiert)        ✅
AP-12      Manuelles JobOffer-CRUD & Archivieren (UI)        ✅
AP-13      LinkedIn/StepStone/Indeed + Windows-Zeitplan      ✅
Security   Dependency-Upgrades (Django 5.2.20, semver 3.2.2) ✅
```

## 🔒 Vor jedem Push

```powershell
git check-ignore .env
git check-ignore .secrets
git check-ignore media
git check-ignore logs
git diff --check
uv run python manage.py check
uv run python manage.py test jobs applications documents certificates dashboard mail_import
uv run --with pip-audit pip-audit
git status --short
```

Zusätzlich prüfen:

- keine OAuth-Credentials, Tokens oder lokale Logs in Git
- keine Dateien aus `media/`
- Migrationen enthalten, wenn sich Models geändert haben
- Testzahlen in `README.md` und `docs/testing-and-qa.md` nur nach bestandenem Testlauf anpassen

## 👤 Autor

**Dominik Flüchter**

Career Hub ist ein persönliches Portfolio- und Automatisierungsprojekt für strukturiertes Bewerbungsmanagement.
