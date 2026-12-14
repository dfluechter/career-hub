# 💼 Career Hub

![Career Hub – persönliches Bewerbungsmanagement](docs/images/career-hub-hero.png)

> Persönliches Bewerbungsmanagement mit Django, PostgreSQL, Tailwind CSS und einer Gmail-basierten Import-Pipeline für Stellenangebote.

## 🚀 Aktueller Fokus

Career Hub verwaltet Stellenangebote, Bewerbungen, Bewerbungsdokumente und Zertifikate. Die Mail-Integration wird für v0.1 bewusst auf zwei Eingangswege reduziert:

1. **XING-Jobnewsletter im Gmail-Konto** → Gmail-Label `CareerHub/Newsletter/XING`
2. **Einzelne WEB.DE-Stellenmails** → manuell an Googlemail weiterleiten → Gmail-Label `CareerHub/Jobs`

Eine direkte Live/Outlook-Anbindung ist für v0.1 nicht erforderlich.

## 🧭 Mail-Architektur v0.1

```text
XING Newsletter ───────────────► Gmail
                                  │
                                  └─ CareerHub/Newsletter/XING
                                             │
                                             ▼
                                      XING Newsletter Parser
                                             │
WEB.DE ─► manuelle Auswahl ─► Weiterleitung an Googlemail
                                             │
                                             └─ CareerHub/Jobs
                                                        │
                                                        ▼
                                               Generic Mail Parser
                                                        │
                                      ┌─────────────────┘
                                      ▼
                                  Classifier
                                      │
                                      ▼
                                   Importer
                                      │
                           Message-ID-Duplikatschutz
                                      │
                                      ▼
                                   JobOffer
                                      │
                                      ▼
                                  PostgreSQL
```

## 🏷️ Gmail-Labels

```text
CareerHub/
├── Jobs
└── Newsletter/
    └── XING
```

### `CareerHub/Jobs`

Manuell freigegebene Einzelstellen. Für v0.1 werden insbesondere interessante Stellenmails aus WEB.DE manuell an das Googlemail-Konto weitergeleitet und anschließend diesem Label zugeordnet.

### `CareerHub/Newsletter/XING`

XING-Jobnewsletter. Der bestätigte Absender für den aktuellen Gmail-Filter ist:

```text
jobs@mail.xing.com
```

Gmail-Suchregel:

```text
from:jobs@mail.xing.com
```

Filteraktion:

```text
Label anwenden → CareerHub/Newsletter/XING
```

## ⚙️ Konfigurierbare Newsletter-Anbieter

Newsletter-Anbieter sollen zentral konfigurierbar bleiben. Jeder Anbieter gehört genau zu **einem** Mail-Provider.

Für v0.1 wird zunächst XING über Gmail verwendet. Weitere Anbieter wie LinkedIn, Jobware oder Indeed werden erst ergänzt, wenn deren echte Absender und gewünschter Provider bestätigt sind.

Konzeptionell:

```text
NewsletterProvider
├── key
├── name
├── sender
├── mail_provider   # genau ein Provider
├── gmail_label
├── parser
└── active
```

Mail-Provider für den aktuellen Scope:

```text
gmail
webde
```

## ✅ Funktionsumfang

- 📊 Dashboard
- 💼 Stellenangebote mit Suche, Filtern und Status
- 📝 Bewerbungsverwaltung
- 📄 DOCX-Dokumentverwaltung für Lebensläufe und Anschreiben
- 🎓 PDF-Zertifikatsverwaltung
- ✉️ MIME-Mailparser für `text/plain` und HTML
- 🧠 Keyword-basierte Jobklassifizierung
- 🔁 Duplikatschutz über `source_message_id`
- 🔐 Gmail OAuth 2.0
- 📬 Gmail API read-only
- 🏷️ labelbasierte Gmail-Selektion

## 🧰 Tech Stack

| Tool | Version / Vorgabe | Zweck |
|---|---|---|
| 🐍 Python | `>=3.12` | Laufzeit |
| 🌐 Django | `>=5.2,<5.3` | Webframework |
| 🐘 PostgreSQL | 17.x lokal | Datenbank |
| 🎨 django-tailwind-cli | `>=4.8.2` | Tailwind-Integration |
| 📧 google-api-python-client | `>=2.202.0` | Gmail API |
| 🔐 google-auth-oauthlib | `>=1.5.0` | Gmail OAuth |
| 🔑 google-auth-httplib2 | `>=0.4.4` | Google Auth Transport |
| 🗃️ psycopg | `>=3.3.6` | PostgreSQL-Treiber |
| 🔐 python-dotenv | `>=1.2.4` | `.env`-Konfiguration |
| 📦 uv | Projektverwaltung | Packages / Lockfile |

Projektversion: `0.1.0`.

## 📁 Relevante Projektstruktur

```text
career-hub/
├── applications/
├── certificates/
├── config/
├── dashboard/
├── documents/
├── jobs/
├── mail_import/
│   ├── providers/
│   │   └── gmail.py
│   ├── services/
│   │   ├── classifier.py
│   │   ├── importer.py
│   │   └── parser.py
│   └── tests/
├── docs/images/
├── templates/
├── .env.example
├── .gitattributes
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

DATABASE_NAME=career_hub
DATABASE_USER=career_hub_user
DATABASE_PASSWORD=change-me
DATABASE_HOST=localhost
DATABASE_PORT=5432
```

`.env`, OAuth-Credentials und OAuth-Tokens dürfen nicht committed werden.

## 🐘 PostgreSQL

```powershell
psql -U postgres -h localhost -d postgres
```

```sql
CREATE ROLE career_hub_user WITH LOGIN PASSWORD 'DEIN_LOKALES_PASSWORT';
CREATE DATABASE career_hub OWNER career_hub_user;
ALTER ROLE career_hub_user CREATEDB;
```

Anschließend:

```powershell
uv run python manage.py migrate
```

## 🔐 Gmail OAuth

Lokale Secret-Struktur:

```text
.secrets/
├── gmail-credentials.json
└── gmail-token.json
```

`.secrets/` muss durch `.gitignore` ausgeschlossen sein.

Die Anwendung verwendet ausschließlich den Gmail-Read-only-Scope:

```text
https://www.googleapis.com/auth/gmail.readonly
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
- [Projektanforderungen (PRD)](docs/requirements.md) — Scope (`v0.1.0` / `v0.2.0`), funktionale & nicht-funktionale Anforderungen, Glossar
- [Systemarchitektur & Datenmodell](docs/architecture.md) — App-Struktur, ER-Diagramm, URL-Verträge
- [Architecture Decision Records](docs/adr.md) — Verbindliche Entscheidungen (`ADR-001` bis `ADR-011`)
- [Mail-Import-Spezifikation](docs/mail-import-specification.md) — Phasen 4.5–4.7 inkl. CLI & UI-Import-Button
- [UI/UX-Spezifikation](docs/ui-design-specification.md) — Dark-UI Designsystem, Screens & Import-Button
- [Sicherheit & Lokaler Betrieb](docs/security-and-operations.md) — `.env`-Hardening, Gmail OAuth, Backup & Hygiene
- [Teststrategie & QA](docs/testing-and-qa.md) — Baseline (`75 Tests`), Testmatrix & Pre-Push-Checkliste
- [Roadmap & Arbeitspakete](docs/roadmap.md) — Meilensteine `AP-6` bis `AP-13` & Release-Abnahme

## 🧪 Tests

Nach Änderungen immer den tatsächlich aktuellen Teststand ermitteln (verifizierte Baseline: **118 Tests**):

```powershell
uv run python manage.py check
uv run python manage.py test jobs applications documents certificates dashboard mail_import
```

Für den Mail-Import separat:

```powershell
uv run python manage.py test mail_import -v 2
```

Parser:

```powershell
uv run python manage.py test mail_import.tests.test_parser -v 2
```

Classifier:

```powershell
uv run python manage.py test mail_import.tests.test_classifier -v 2
```

Importer:

```powershell
uv run python manage.py test mail_import.tests.test_importer -v 2
```

## 🧹 Bereinigung des verworfenen `.eml`-Workflows

Der lokale `.eml`-Importcommand gehört nicht mehr zur v0.1-Architektur. Wenn die Dateien lokal noch vorhanden sind, können sie entfernt werden:

```powershell
Remove-Item -LiteralPath ".\mail_import\management\commands\import_jobs.py" -ErrorAction SilentlyContinue
Remove-Item -LiteralPath ".\mail_import\tests\test_import_command.py" -ErrorAction SilentlyContinue
```

Anschließend erneut testen:

```powershell
uv run python manage.py check
uv run python manage.py test jobs applications documents certificates dashboard mail_import
```

## 🗺️ Projektstatus

```text
Phase 1    Django / PostgreSQL / Auth       ✅
Phase 2    JobOffer / Filter / Details      ✅
Phase 3    Applications / Documents         ✅
           Zertifikate                      ✅
AP-5       UI/Dashboard/Zertifikate         ✅

Phase 4.1  Mail-Parser / Classifier         ✅
Phase 4.2  Duplikatsicherer Importer        ✅
Phase 4.3  Gmail OAuth                      ✅
Phase 4.4  Gmail API read-only              ✅
Phase 4.5  Gmail Label Routing (AP-6)       ✅
           ├── CareerHub/Jobs
           └── CareerHub/Newsletter/XING
Phase 4.6  Multi-Job-Parser & Classifier    ✅ (AP-7)
Phase 4.7  Gmail → JobOffer (CLI & UI)      ✅ (AP-8)
Hardening  Settings (.env, de-de) & Hygiene ✅ (AP-9)
```

## 🔒 Vor jedem Push

```powershell
git check-ignore .env
git check-ignore .secrets
git check-ignore media
git diff --check
uv run python manage.py check
uv run python manage.py test jobs applications documents certificates dashboard mail_import
git status --short
```

Zusätzlich prüfen:

- keine OAuth-Credentials oder Tokens in Git
- keine Dateien aus `media/`
- Migrationen enthalten, wenn sich Models geändert haben
- README-Testzahl nur aktualisieren, wenn der Testlauf tatsächlich bestätigt wurde

## 🧹 Git-Workflow

```powershell
git status --short
git add --all
git diff --cached --check
git commit -m "feat: update current mail import architecture"
git push origin main
```

## 👤 Autor

**Dominik Flüchter**

Career Hub ist ein persönliches Portfolio- und Automatisierungsprojekt für strukturiertes Bewerbungsmanagement.
