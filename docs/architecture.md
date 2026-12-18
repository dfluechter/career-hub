# 🏗️ Systemarchitektur & Datenmodell – Career Hub

> **Dokumenttyp:** Verbindliche Architektur- und Schnittstellenspezifikation
> **Tech-Stack:** Python `>=3.12` · Django `>=5.2.20,<5.3` · PostgreSQL 17.x · Tailwind CSS v4 (`django-tailwind-cli`) · `uv`
> **Basis-Stand:** Release `v0.3.0` (`AP-1` bis `AP-13` vollständig umgesetzt, `157 Tests`)

---

## 1. Systemkontext & Architekturübersicht

Career Hub ist ein **rein lokal betriebener, modularer Django-Monolith** (`ADR-001`) ohne Cloud-Deployment oder Hintergrund-Daemon-Zwang. Alle Daten werden in einer lokalen PostgreSQL-Datenbank (`career_hub`) und im lokalen Dateisystem (`media/`, `.secrets/`) gehalten.

```mermaid
flowchart TD
    U["Benutzer (Browser / CLI)"] -->|"HTTP lokal :8000"| DJ["Django 5.2 Monolith (config)"]
    U -->|"uv run python manage.py import_gmail_jobs"| MI["App: mail_import"]
    TS["Windows Task Scheduler (optional, scripts/)"] -->|"--non-interactive"| MI
    TS --> LOG[("Lokale Logs: logs/")]

    subgraph "Fach-Apps & UI"
        DJ --> AUTH["django.contrib.auth & admin"]
        DJ --> DASH["App: dashboard"]
        DJ --> JOBS["App: jobs"]
        DJ --> APPS["App: applications"]
        DJ --> DOCS["App: documents"]
        DJ --> CERTS["App: certificates"]
        DJ -->|"POST /mail-import/gmail/run/"| MI
    end

    MI -->|"Read-Only OAuth 2.0 (gmail.readonly)"| GAPI["Google Gmail API v1"]
    MI -->|"get_or_create via source_message_id"| PG[("PostgreSQL 17.x: career_hub")]
    DASH --> PG
    JOBS --> PG
    APPS --> PG
    DOCS --> PG
    CERTS --> PG

    DOCS -->|"DOCX speichern / FileResponse"| FS[("Lokales Dateisystem: media/")]
    CERTS -->|"PDF speichern / FileResponse"| FS
    MI -->|"OAuth Credentials & Token"| SEC[("Lokale Secrets: .secrets/")]
```

---

## 2. Django-Apps & Abhängigkeitsregeln

| App / Paket | Verantwortlichkeit | Direkte Abhängigkeiten | Status |
|---|---|---|---|
| `config` | Projekt-Settings, Root-Routing, WSGI/ASGI | Alle `INSTALLED_APPS` | Umgesetzt (`AP-9`) |
| `dashboard` | Aggregierte KPI-Übersicht, letzte 5 Stellen, Profil-Quicklinks | `jobs`, `applications`, `documents`, `certificates` | Umgesetzt (`AP-5`) |
| `jobs` | `JobOffer`-Domäne, Suche, Filter, Pagination, Detail, manuelles CRUD (`/jobs/new/`, `/jobs/<pk>/edit/`), Status-Update & Archivieren | `mail_import.providers.config` (`get_gmail_routed_newsletter_providers` für Scope-Dropdown) | Umgesetzt (`AP-12`) |
| `applications` | `Application`-Domäne (1:1 zu `JobOffer`), Anlage, Web-UI-Bearbeitung, Filter (`q`, `status`), Löschen & Zertifikats-M2M | `jobs`, `documents`, `certificates` | Umgesetzt (`AP-10`/`AP-11`) |
| `documents` | Verwaltung aktiver/inaktiver `.docx`-Lebensläufe & Anschreiben | Keine auf andere Fach-Apps | Umgesetzt |
| `certificates` | Verwaltung aktiver/inaktiver `.pdf`-Zertifikate mit Metadaten | Keine auf andere Fach-Apps | Umgesetzt |
| `mail_import` | Provider-Config (`xing`, `linkedin`, `stepstone`, `indeed`), Gmail-Client, MIME-/Portal-Parser, Classifier, Importer, CLI (`--non-interactive`) & UI-Trigger | `jobs` | Umgesetzt (`AP-6`–`AP-8`, `AP-13`) |

### Verbindliche Abhängigkeitsregeln

1. **Keine zyklischen App-Imports:** `documents` und `certificates` importieren **niemals** aus anderen Fach-Apps; `jobs` nutzt ausschließlich die zustandslose Provider-Registry `mail_import.providers.config` (`get_gmail_routed_newsletter_providers`) zur Befüllung der Import-Auswahl.
2. **Einseitige Kopplung `applications` → `jobs` / `documents` / `certificates`:** Nur `applications` referenziert `JobOffer`, `Document` und `Certificate`. Im `jobs`-Template wird `job.application` ausschließlich über den Reverse-Accessor gelesen.
3. **Orchestrierung ausschließlich über Services:** Sowohl das CLI (`import_gmail_jobs`) als auch die Web-View (`mail_import:run-gmail`) rufen denselben Service in `mail_import/services/` auf und enthalten selbst keine Parsing- oder Import-Logik.

---

## 3. Datenmodell & Entity-Relationship-Diagramm

### 3.1 ER-Diagramm (Aktueller Ist-Stand `v0.3.0`)

```mermaid
erDiagram
    JOB_OFFER ||--o| APPLICATION : "1:1 (job)"
    DOCUMENT ||--o{ APPLICATION : "0..N als cv"
    DOCUMENT ||--o{ APPLICATION : "0..N als cover_letter"
    APPLICATION }o--o{ CERTIFICATE : "M2M (certificates)"

    JOB_OFFER {
        bigint id PK
        varchar title
        varchar company
        varchar location
        varchar category
        varchar status
        varchar source
        varchar source_mailbox
        varchar source_message_id UK
        varchar job_url
        timestamptz received_at
        timestamptz created_at
        timestamptz updated_at
    }

    APPLICATION {
        bigint id PK
        bigint job_id FK "unique"
        bigint cv_id FK "nullable"
        bigint cover_letter_id FK "nullable"
        varchar status
        text notes
        timestamptz submitted_at
        timestamptz created_at
        timestamptz updated_at
    }

    DOCUMENT {
        bigint id PK
        varchar title
        varchar document_type
        varchar file
        text description
        boolean active
        timestamptz created_at
        timestamptz updated_at
    }

    CERTIFICATE {
        bigint id PK
        varchar title
        varchar issuer
        varchar category
        varchar file
        date issued_at
        date expires_at
        varchar credential_id
        varchar credential_url
        text description
        boolean active
        timestamptz created_at
        timestamptz updated_at
    }
```

### 3.2 Entität: `jobs.models.JobOffer`

- **Meta:** `ordering = ["-received_at"]`, `verbose_name = "Stellenangebot"`, `verbose_name_plural = "Stellenangebote"`.

| Feld | Typ / Länge | Null / Blank | Index / Unique | Default / Choices | Bedeutung |
|---|---|---|---|---|---|
| `title` | `CharField(255)` | Pflicht | – | – | Stellenbezeichnung |
| `company` | `CharField(255)` | `blank=True` | – | `""` | Unternehmen |
| `location` | `CharField(255)` | `blank=True` | – | `""` | Standort |
| `category` | `CharField(30)` | Pflicht | `db_index=True` | `JobCategory.OTHER` | Berufliche Zielkategorie |
| `status` | `CharField(20)` | Pflicht | `db_index=True` | `JobStatus.NEW` | Stellenstatus |
| `source` | `CharField(100)` | `blank=True` | – | `""` | Erkanntes Portal (`xing`, `linkedin`, `stepstone`, `indeed`, `email`, `manual`) |
| `source_mailbox` | `EmailField(254)` | `blank=True` | – | `""` | Ursprüngliches Empfangspostfach (leer bei manuell erfassten Stellen) |
| `source_message_id` | `CharField(255)` | Pflicht | `unique=True` | – | Normalisierter Duplikatschlüssel (`linkedin:<id>`, `xing:...`, `stepstone:...`, `indeed:<jk>`, `manual:<uuid>`) |
| `job_url` | `URLField(1000)` | `blank=True` | – | `""` | Kanonische URL zur Stellenanzeige |
| `received_at` | `DateTimeField` | Pflicht | `db_index=True` | – | Empfangs- bzw. Erfassungszeitpunkt |
| `created_at` | `DateTimeField` | Auto | – | `auto_now_add=True` | Erstellungszeitpunkt in DB |
| `updated_at` | `DateTimeField` | Auto | – | `auto_now=True` | Letzte Änderung in DB |

**Enums in `jobs/models.py`:**
- **`JobCategory`:** `it_technician` (*IT-Techniker*), `software_developer` (*Software Entwickler*), `data_analyst` (*Data Analyst*), `software_tester` (*Software Tester*), `other` (*Sonstige*).
- **`JobStatus`:** `new` (*Neu*), `saved` (*Gemerkt*), `preparing` (*Bewerbung vorbereiten*), `applied` (*Beworben*), `interview` (*Vorstellungsgespräch*), `rejected` (*Absage*), `accepted` (*Zusage*), `archived` (*Archiviert*).

### 3.3 Entität: `applications.models.Application`

- **Meta:** `ordering = ["-created_at"]`, `verbose_name = "Bewerbung"`, `verbose_name_plural = "Bewerbungen"`.

| Feld | Typ / Relation | Null / Blank | `on_delete` / Constraint | Default / Choices | Bedeutung |
|---|---|---|---|---|---|
| `job` | `OneToOneField(JobOffer)` | Pflicht | `CASCADE`, `related_name="application"` | – | Eindeutig zugeordnetes Stellenangebot |
| `cv` | `ForeignKey(Document)` | `null=True, blank=True` | `SET_NULL`, `limit_choices_to={"document_type": "cv"}`, `related_name="cv_applications"` | `None` | Zugeordneter Lebenslauf (Formular filtert aktiv + bereits zugeordnet) |
| `cover_letter` | `ForeignKey(Document)` | `null=True, blank=True` | `SET_NULL`, `limit_choices_to={"document_type": "cover_letter"}`, `related_name="cover_letter_applications"` | `None` | Zugeordnetes Anschreiben (Formular filtert aktiv + bereits zugeordnet) |
| `certificates` | `ManyToManyField(Certificate)` | `blank=True` | `related_name="applications"` | – | Zugeordnete PDF-Zertifikate (`AP-11`, Formular filtert aktiv + bereits zugeordnet) |
| `status` | `CharField(20)` | Pflicht | `db_index=True` | `ApplicationStatus.PREPARING` | Bewerbungsstatus |
| `notes` | `TextField` | `blank=True` | – | `""` | Persönliche Notizen |
| `submitted_at` | `DateTimeField` | `null=True, blank=True` | – | `None` | Zeitpunkt des Versands (Auto-Setzen bei `submitted`, falls leer) |
| `created_at` | `DateTimeField` | Auto | – | `auto_now_add=True` | Erstellungszeitpunkt |
| `updated_at` | `DateTimeField` | Auto | – | `auto_now=True` | Letzte Änderung |

**Enum `ApplicationStatus`:** `preparing` (*In Vorbereitung*), `ready` (*Bereit*), `submitted` (*Beworben*), `interview` (*Vorstellungsgespräch*), `rejected` (*Absage*), `accepted` (*Zusage*).

### 3.4 Entität: `documents.models.Document`

- **Meta:** `ordering = ["document_type", "-updated_at"]`, `verbose_name = "Dokument"`, `verbose_name_plural = "Dokumente"`.

| Feld | Typ / Länge | Null / Blank | Index / Validator | Default / Choices |
|---|---|---|---|---|
| `title` | `CharField(255)` | Pflicht | – | – |
| `document_type` | `CharField(20)` | Pflicht | `db_index=True` | `DocumentType`: `cv` (*Lebenslauf*), `cover_letter` (*Anschreiben*) |
| `file` | `FileField` (`documents/%Y/%m/`) | Pflicht | `FileExtensionValidator(["docx"])` | – |
| `description` | `TextField` | `blank=True` | – | `""` |
| `active` | `BooleanField` | Pflicht | `db_index=True` | `True` |
| `created_at` / `updated_at` | `DateTimeField` | Auto | – | `auto_now_add` / `auto_now` |

### 3.5 Entität: `certificates.models.Certificate`

- **Meta:** `ordering = ["-issued_at", "title"]`, `verbose_name = "Zertifikat"`, `verbose_name_plural = "Zertifikate"`.

| Feld | Typ / Länge | Null / Blank | Index / Validator | Default / Choices |
|---|---|---|---|---|
| `title` | `CharField(255)` | Pflicht | – | – |
| `issuer` | `CharField(255)` | Pflicht | – | – |
| `category` | `CharField(30)` | Pflicht | `db_index=True` | `CertificateCategory.OTHER` |
| `file` | `FileField` (`certificates/%Y/%m/`) | Pflicht | `FileExtensionValidator(["pdf"])` | – |
| `issued_at` | `DateField` | `null=True, blank=True` | – | `None` |
| `expires_at` | `DateField` | `null=True, blank=True` | Form-Check `>= issued_at` | `None` |
| `credential_id` | `CharField(255)` | `blank=True` | – | `""` |
| `credential_url` | `URLField(1000)` | `blank=True` | – | `""` |
| `description` | `TextField` | `blank=True` | – | `""` |
| `active` | `BooleanField` | Pflicht | `db_index=True` | `True` |
| `created_at` / `updated_at` | `DateTimeField` | Auto | – | `auto_now_add` / `auto_now` |

**Enum `CertificateCategory`:** `software_development` (*Softwareentwicklung*), `data_analysis` (*Datenanalyse*), `software_testing` (*Software Testing*), `it_support` (*IT-Support*), `cloud_devops` (*Cloud & DevOps*), `ai` (*Künstliche Intelligenz*), `other` (*Sonstige*).

### 3.6 App `mail_import` (Zustandslose Konfigurations- & Service-Schicht)

`mail_import` besitzt in `v0.1.0` **bewusst keine eigenen Datenbank-Models**; Import-Ergebnisse werden direkt in `jobs.models.JobOffer` persistiert. Konfiguration erfolgt über unveränderliche Dataclasses in `mail_import/providers/config.py`.

---

## 4. URL- & HTTP-Schnittstellenvertrag

### 4.1 Umgesetzte Routen (`v0.3.0` Gesamtstand)

| Pfad | URL-Name | Methoden | Schutz | View / Ziel | Antwortverhalten |
|---|---|---|---|---|---|
| `/` | – | `GET` | Login via Ziel | `RedirectView` | `302` → `dashboard:index` |
| `/admin/` | `admin:*` | `GET`/`POST` | Staff/Superuser | Django Admin | Admin-Oberfläche |
| `/accounts/login/` | `login` | `GET`/`POST` | Öffentlich | `LoginView` | `templates/registration/login.html` |
| `/accounts/logout/` | `logout` | `POST` | CSRF | `LogoutView` | `302` → `/accounts/login/` |
| `/dashboard/` | `dashboard:index` | `GET` | `@login_required` | `dashboard.views.dashboard` | `200` `dashboard/index.html` (exkl. archivierter Stellen) |
| `/jobs/` | `jobs:list` | `GET` | `@login_required` | `jobs.views.job_list` | `200` `jobs/job_list.html` (exkl. archivierter Stellen, außer `status=archived`) |
| `/jobs/new/` | `jobs:create` | `GET`/`POST` | `@login_required`, CSRF | `jobs.views.job_create` | `200` Form / `302` → `jobs:detail` (`AP-12`) |
| `/jobs/<int:pk>/` | `jobs:detail` | `GET` | `@login_required` | `jobs.views.job_detail` | `200` `jobs/job_detail.html` / `404` |
| `/jobs/<int:pk>/edit/` | `jobs:update` | `GET`/`POST` | `@login_required`, CSRF | `jobs.views.job_update` | `200` Form / `302` → `jobs:detail` (`AP-12`) |
| `/jobs/<int:pk>/status/` | `jobs:status-update` | `POST` | `@login_required`, `@require_POST`, CSRF | `jobs.views.job_status_update` | `302` → `jobs:detail` (`400` bei ungültigem Status, `405` bei GET) |
| `/jobs/<int:pk>/archive/` | `jobs:toggle-archive` | `POST` | `@login_required`, `@require_POST`, CSRF | `jobs.views.job_toggle_archive` | Schaltet `ARCHIVED` ↔ `NEW`/`PREPARING`, `302` → `jobs:detail` (`AP-12`) |
| `/applications/` | `applications:list` | `GET` | `@login_required` | `applications.views.application_list` | `200` `applications/application_list.html` (mit Filter `q`, `status` & Zertifikaten) |
| `/applications/create/<int:job_pk>/` | `applications:create` | `POST` | `@login_required`, `@require_POST`, CSRF | `applications.views.application_create` | `302` → `applications:update` (`AP-10`) |
| `/applications/<int:pk>/edit/` | `applications:update` | `GET`/`POST` | `@login_required`, CSRF | `applications.views.application_update` | `200` Form / `302` → sicheres `next` oder `applications:list` (`AP-10`/`AP-11`) |
| `/applications/<int:pk>/delete/` | `applications:delete` | `POST` | `@login_required`, `@require_POST`, CSRF | `applications.views.application_delete` | Löscht nur `Application` (`ADR-007`), `302` → `applications:list` (`AP-10`) |
| `/documents/` | `documents:list` | `GET` | `@login_required` | `documents.views.document_list` | `200` `documents/document_list.html` |
| `/documents/upload/` | `documents:create` | `GET`/`POST` | `@login_required`, CSRF | `documents.views.document_create` | `200` Form / `302` → `documents:list` |
| `/documents/<int:pk>/edit/` | `documents:update` | `GET`/`POST` | `@login_required`, CSRF | `documents.views.document_update` | `200` Form / `302` → `documents:list` |
| `/documents/<int:pk>/download/` | `documents:download` | `GET` | `@login_required` | `documents.views.document_download` | `200` `FileResponse(as_attachment=True)` |
| `/documents/<int:pk>/toggle-active/` | `documents:toggle-active` | `POST` | `@login_required`, `@require_POST`, CSRF | `documents.views.document_toggle_active` | `302` → `documents:list` |
| `/documents/<int:pk>/delete/` | `documents:delete` | `POST` | `@login_required`, `@require_POST`, CSRF | `documents.views.document_delete` | `302` → `documents:list` |
| `/certificates/` | `certificates:list` | `GET` | `@login_required` | `certificates.views.certificate_list` | `200` `certificates/certificate_list.html` |
| `/certificates/upload/` | `certificates:create` | `GET`/`POST` | `@login_required`, CSRF | `certificates.views.certificate_create` | `200` Form / `302` → `certificates:list` |
| `/certificates/<int:pk>/edit/` | `certificates:update` | `GET`/`POST` | `@login_required`, CSRF | `certificates.views.certificate_update` | `200` Form / `302` → `certificates:list` |
| `/certificates/<int:pk>/download/` | `certificates:download` | `GET` | `@login_required` | `certificates.views.certificate_download` | `200` `FileResponse(as_attachment=True)` |
| `/certificates/<int:pk>/toggle-active/` | `certificates:toggle-active` | `POST` | `@login_required`, `@require_POST`, CSRF | `certificates.views.certificate_toggle_active` | `302` → `certificates:list` |
| `/certificates/<int:pk>/delete/` | `certificates:delete` | `POST` | `@login_required`, `@require_POST`, CSRF | `certificates.views.certificate_delete` | `302` → `certificates:list` |
| `/mail-import/gmail/run/` | `mail_import:run-gmail` | `POST` | `@login_required`, `@require_POST`, CSRF | `mail_import.views.run_gmail_import` | Parst `scope` (`all`/`jobs`/`provider:<key>`), führt `import_gmail_jobs(max_results=25, interactive=False)` aus, setzt Flash-Message (`success`/`warning`/`error`), `302` → sicheres `next` oder `jobs:list` |

---

## 5. Datei- & Media-Architektur

- **Speicherort:** `MEDIA_ROOT = BASE_DIR / "media"` (`documents/%Y/%m/` und `certificates/%Y/%m/`).
- **Entwicklungs-Serving:** In `config/urls.py` nur bei `DEBUG = True` aktiv; alle regulären Downloads durchlaufen jedoch verpflichtend die `@login_required`-Views `documents:download` bzw. `certificates:download`, die per `FileResponse(..., as_attachment=True)` ausliefern.
- **Validierungskette:**
  1. **Model-Ebene:** `FileExtensionValidator` (`.docx` bzw. `.pdf`).
  2. **Form-Ebene (`clean_file`):**
     - `DocumentForm`: Dateiendung `.docx`, Größe `<= 10 MB`, `ZipFile`-Prüfung auf `[Content_Types].xml` und `word/document.xml`.
     - `CertificateForm`: Dateiendung `.pdf`, Größe `<= 15 MB`, Magic-Bytes-Prüfung `header == b"%PDF-"`; zusätzlich `clean()`-Check `expires_at >= issued_at`.
- **Storage-Hygiene:** Bei Datei-Austausch in `*_update` wird die alte Datei nach erfolgreichem `form.save()` über `storage.delete(old_file_name)` entfernt. Bei `*_delete` wird erst der DB-Datensatz und danach die physische Datei gelöscht.

---

## 6. Konfiguration `config/settings.py` (`AP-9` umgesetzt)

`config/settings.py` ist auf `.env`-gestützte, lokalisiert deutsche Konfiguration umgestellt:

- `SECRET_KEY`: Aus `os.getenv("DJANGO_SECRET_KEY")` via `resolve_secret_key` (Dev-Fallback bei `DEBUG=True`; `ImproperlyConfigured` bei `DEBUG=False` und leerem Key).
- `DEBUG`: Aus `os.getenv("DJANGO_DEBUG", "False")` mittels Bool-Parsing (`"true"`, `"1"`, `"yes"`).
- `ALLOWED_HOSTS`: Aus `os.getenv("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")` kommagetrennt geparst.
- `LANGUAGE_CODE = "de-de"` und `TIME_ZONE = "Europe/Berlin"` (`USE_I18N = True`, `USE_TZ = True`).
- Datenbank weiterhin PostgreSQL über `DATABASE_NAME`, `DATABASE_USER`, `DATABASE_PASSWORD`, `DATABASE_HOST`, `DATABASE_PORT` mit `TEST["NAME"] = "test_career_hub"`.
