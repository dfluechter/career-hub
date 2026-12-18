# 📋 Projektanforderungen (PRD) – Career Hub

> **Dokumenttyp:** Verbindliches Pflichtenheft (Product Requirements Document)
> **Produktversion:** `v0.3.0` (`v0.1.0` & `v0.2.0` vollständig umgesetzt)
> **Autor / Eigentümer:** Dominik Flüchter
> **Letzte Aktualisierung:** 2026-12-18 (Basis-Stand `v0.3.0` + Security-Fix `ff41a9b`)

---

## 1. Projektüberblick, Vision & Betriebsmodell

**Career Hub** ist ein persönliches, lokal betriebenes Bewerbungsmanagement-System auf Basis von **Django 5.2**, **PostgreSQL 17.x** und **Tailwind CSS v4** (`django-tailwind-cli`). Es bündelt eingehende Stellenangebote, Bewerbungsprozesse, Word-Bewerbungsunterlagen (Lebensläufe und Anschreiben) sowie PDF-Zertifikate in einer strukturierten Web-Oberfläche und importiert Stellenangebote automatisiert aus einem Gmail-Postfach.

### 1.1 Verbindliches Betriebsmodell

- **Dauerhaft rein lokal (Single-User):** Career Hub wird ausschließlich auf dem lokalen Windows-Arbeitsrechner (`127.0.0.1:8000` + lokale PostgreSQL-Instanz) für **genau einen Benutzer** betrieben (`ADR-001`).
- **Kein Server-/Cloud-Deployment geplant:** Es gibt keine Produktiv-Server-Bereitstellung, keine Container-Orchestrierung, keinen Reverse Proxy im Internet und keine Multi-User-/Mandantenfähigkeit.
- **Volle Datenhoheit:** Sämtliche Datenbankinhalte, hochgeladenen Dokumente/Zertifikate (`media/`) und OAuth-Secrets (`.secrets/`) verbleiben lokal. Es werden keine externen Analyse-Tracker oder Laufzeit-CDNs in produktiven Templates eingebunden.

---

## 2. Scope & Release-Abgrenzung

### 2.1 Release-Matrix

| Themenbereich | `v0.1.0` (Abnahme-Scope) | `v0.2.0` (Geplanter Ausbau) | Dauerhaft Out-of-Scope |
|---|---|---|---|
| **Authentifizierung & Shell** | Login/Logout, geschützte Views, Sidebar, Topbar (`AP-1`–`AP-5` ✅) | Unverändert | Multi-User, Registrierung, Rollen-/Mandantensystem, SSO |
| **Dashboard** | KPI-Karten (Stellen, Bewerbungen, Dokumente, Zertifikate), letzte 5 Stellen, Zielprofile-Quicklinks ✅ | Optionaler Schnellzugriff / erweiterte Kennzahlen | Öffentliche Landingpage / Marketing-Seite |
| **Stellenangebote (`jobs`)** | Suche, Filter (Kategorie, Status, Postfach), Pagination, Detailansicht, Status-Update ✅ | Manuelles Erstellen, Bearbeiten & Archivieren in der Web-UI (`AP-12`) | Automatisches Web-Scraping externer Jobportale |
| **Bewerbungen (`applications`)** | Übersicht (`/applications/`), Anlage aus Job-Detail (`applications:create`), Detailpflege via Django Admin ✅ | Web-UI-Bearbeitung (CV, Anschreiben, Status, Notizen, `submitted_at`) (`AP-10`), Zertifikats-Zuordnung (`AP-11`) | Automatischer E-Mail-Versand von Bewerbungen; automatische Synchronisation von `JobOffer.status` ↔ `Application.status` |
| **Dokumente (`documents`)** | CRUD + Download + Aktiv/Inaktiv für `.docx` (CV & Anschreiben, max. 10 MB, ZIP/XML-Prüfung) ✅ | Direkte Zuweisung aus der Bewerbungs-UI (`AP-10`) | In-Browser-DOCX-Editor oder PDF-Konvertierung |
| **Zertifikate (`certificates`)** | CRUD + Download + Aktiv/Inaktiv + Filter für `.pdf` (max. 15 MB, `%PDF-`-Prüfung) ✅ | M2M-Verknüpfung mit `Application` (`AP-11`) | Automatische OCR-/Zertifikatsprüfung |
| **Mail-Import (`mail_import`)** | Gmail Read-Only OAuth, Label-Routing (`CareerHub/Jobs`, `CareerHub/Newsletter/XING`), LinkedIn- & XING-Multi-Job-Parser, Classifier (`testmanager`), Batch-Service, CLI `import_gmail_jobs` **und UI-Import-Button** (`AP-6`–`AP-8`) | Weitere Newsletter-Anbieter nach Echtmail-Verifizierung (`AP-13`), optionales lokales Task-Scheduler-Skript | Direkte Live-/Outlook-/WEB.DE-IMAP-Anbindung, OAuth-Schreibrechte (`gmail.modify`), automatischer Hintergrund-Daemon |
| **Konfiguration & Hygiene** | `.env`-Hardening (`SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`), `de-de`/`Europe/Berlin`, Entfernung von `landing.html`, `image.png`, `db.sqlite3` (`AP-9`) | Beibehaltung | Cloud-Deployment-Pipeline, Docker/Kubernetes |

### 2.2 Verbindliche Abgrenzungsregeln

1. **Web-UI vs. Django Admin (`ADR-011`):** In `v0.1.0` bleibt Django Admin (`/admin/`) das verbindliche Werkzeug zur Bearbeitung von `Application`-Feldern (`cv`, `cover_letter`, `status`, `notes`, `submitted_at`) und für manuelle `JobOffer`-Korrekturen. Ab `v0.2.0` stehen diese Workflows vollständig in der Web-UI zur Verfügung.
2. **Import-Auslöser in `v0.1.0` (`ADR-006`):** Der Gmail-Import wird bereits in `v0.1.0` sowohl über das CLI (`uv run python manage.py import_gmail_jobs`) als auch über einen **UI-Import-Button** (`POST /mail-import/gmail/run/`) gestartet.
3. **Status-Trennung (`ADR-007`):** `JobOffer.status` und `Application.status` bleiben **bewusst getrennt**. Die einzige automatische Kopplung besteht beim erstmaligen Anlegen einer Bewerbung (`applications:create`), wodurch `JobOffer.status` auf `JobStatus.PREPARING` gesetzt wird. Spätere Statusänderungen an `Application` verändern `JobOffer.status` nicht (und umgekehrt).

---

## 3. Benutzerrollen & Kern-Workflows

### 3.1 Benutzerrolle

- **Single-User (Eigentümer / Superuser):** Meldet sich über `/accounts/login/` an, nutzt alle fachlichen Web-Bereiche (`/dashboard/`, `/jobs/`, `/applications/`, `/documents/`, `/certificates/`), löst den Gmail-Import per CLI oder UI-Button aus und nutzt in `v0.1.0` ergänzend `/admin/` für Bewerbungs-Details.

### 3.2 End-to-End-Kernworkflows

1. **Stelleneingang & Import:**
   - **Kanal A (XING-Newsletter):** Gmail-Filter versieht Mails von `jobs@mail.xing.com` mit dem Label `CareerHub/Newsletter/XING`.
   - **Kanal B (WEB.DE-Weiterleitung / Einzelstellen):** Interessante Stellenmails (inkl. LinkedIn-Digests oder Einzelausschreibungen) werden manuell von WEB.DE an Gmail weitergeleitet und dort mit `CareerHub/Jobs` gelabelt.
   - **Import-Ausführung:** Nutzer klickt in `/jobs/` auf **„Gmail-Import starten“** oder führt `uv run python manage.py import_gmail_jobs` aus. Alle extrahierten Stellen werden kategorisiert und duplikatsicher als `JobOffer` gespeichert.
2. **Sichtung & Vorauswahl:**
   - Nutzer prüft im Dashboard oder unter `/jobs/` neue Stellen, filtert nach Suche, Kategorie, Status oder Ursprungspostfach (`web.de` vs. `googlemail.com`) und aktualisiert auf `/jobs/<pk>/` den Stellenstatus (`Gemerkt`, `Absage`, etc.).
3. **Bewerbungsvorbereitung & -verfolgung:**
   - Auf `/jobs/<pk>/` startet der Nutzer per Klick auf **„Bewerbung vorbereiten“** eine `Application`.
   - In `v0.1.0` ordnet er im Django Admin aktive `.docx`-Dokumente (`cv`, `cover_letter`), Notizen und Bewerbungsstatus zu (ab `v0.2.0` direkt in der Web-UI inkl. Zertifikate).
   - Unter `/applications/` werden alle Bewerbungen inklusive direktem Word-Download (`documents:download`) zentral überblickt.
4. **Unterlagen- & Zertifikatsverwaltung:**
   - Unter `/documents/` pflegt der Nutzer versionierte `.docx`-Lebensläufe und -Anschreiben; unter `/certificates/` pflegt er `.pdf`-Zertifikate mit Ausstellungs-/Ablaufdatum und Nachweis-URL.

---

## 4. Funktionale Anforderungen

Legende Status: `Umgesetzt` (im Code verifiziert), `Offen (v0.1.0)` (zwingend für Release `v0.1.0`), `Geplant (v0.2.0)` (nach `v0.1.0`).

### 4.1 Authentifizierung & App-Shell (`AUTH`)

| ID | Anforderung | Ziel | Status | Priorität | Akzeptanzkriterien |
|---|---|---|---|---|---|
| `FR-AUTH-01` | Login-Pflicht aller Fachbereiche | `v0.1.0` | `Umgesetzt` | Muss | Jeder nicht authentifizierte Zugriff auf `/`, `/dashboard/`, `/jobs/*`, `/applications/*`, `/documents/*`, `/certificates/*` sowie zukünftig `/mail-import/*` leitet per HTTP `302` auf `/accounts/login/` weiter. |
| `FR-AUTH-02` | Login- & Logout-Verhalten | `v0.1.0` | `Umgesetzt` | Muss | `/accounts/login/` rendert ein Dark-UI-Loginformular mit Fehlermeldung bei ungültigen Zugangsdaten. Logout erfolgt ausschließlich per `POST` und leitet auf `/accounts/login/` weiter. |
| `FR-AUTH-03` | Geschützte Navigation & Admin-Link | `v0.1.0` | `Umgesetzt` | Muss | Die Hauptnavigation in der Sidebar wird nur bei `request.user.is_authenticated` angezeigt; der `Admin`-Link in der Topbar nur bei `request.user.is_staff`. |

### 4.2 Dashboard (`DASH`)

| ID | Anforderung | Ziel | Status | Priorität | Akzeptanzkriterien |
|---|---|---|---|---|---|
| `FR-DASH-01` | Vier KPI-Übersichtskarten | `v0.1.0` | `Umgesetzt` | Muss | `/dashboard/` zeigt die exakten Gesamtanzahlen für `JobOffer`, `Application`, `Document` (inkl. aktiver `cv_count` und `cover_letter_count`) und `Certificate` (mit Direktlink zu `certificates:list` ab 1 Zertifikat). |
| `FR-DASH-02` | Aktuelle Stellenangebote (Top 5) | `v0.1.0` | `Umgesetzt` | Muss | Die Liste zeigt die maximal 5 neuesten `JobOffer`-Einträge (sortiert nach `-received_at`) mit Kategorie-Badge, Status-Badge, Titel, Unternehmen, Standort, Eingangsdatum und Link auf `jobs:detail`. |
| `FR-DASH-03` | Zielprofil-Quicklinks | `v0.1.0` | `Umgesetzt` | Soll | Vier Quicklinks (`IT-Techniker`, `Software Entwickler`, `Data Analyst`, `Software Tester`) verlinken direkt auf `/jobs/?category=<value>`. |

### 4.3 Stellenangebote (`JOB`)

| ID | Anforderung | Ziel | Status | Priorität | Akzeptanzkriterien |
|---|---|---|---|---|---|
| `FR-JOB-01` | Filterbare Stellenliste mit Pagination | `v0.1.0` | `Umgesetzt` | Muss | `/jobs/` unterstützt kombinierbare GET-Filter `q` (Suche in `title`, `company`, `location`), `category`, `status` und `mailbox` (`source_mailbox`) sowie Pagination mit 20 Einträgen pro Seite unter Erhalt aktiver Filterparameter in den Blätter-Links. |
| `FR-JOB-02` | Validierung ungültiger Filterwerte | `v0.1.0` | `Umgesetzt` | Muss | Ungültige `category`- oder `status`-Werte lösen keinen Fehler aus, sondern werden ignoriert (ungefiltert für dieses Kriterium). |
| `FR-JOB-03` | Stellen-Detailansicht & externer Link | `v0.1.0` | `Umgesetzt` | Muss | `/jobs/<pk>/` zeigt alle Metadaten (`category`, `status`, `source`, `source_mailbox`, `received_at`, `source_message_id`), einen Link `Stellenanzeige öffnen ↗` (mit `rel="noopener noreferrer"`, falls `job_url` gesetzt) sowie den aktuellen Bewerbungsstatus. Nicht existente `pk` liefern `404`. |
| `FR-JOB-04` | Stellenstatus aktualisieren | `v0.1.0` | `Umgesetzt` | Muss | `POST /jobs/<pk>/status/` validiert `status` gegen `JobStatus.choices` (ungültig → HTTP `400`, GET → HTTP `405`), speichert `status` + `updated_at`, setzt eine Erfolgs-Message und leitet auf `jobs:detail` um. |
| `FR-JOB-05` | Anzeige des Herkunfts-Badges in `/jobs/` | `v0.1.0` | `Umgesetzt` | Soll | Wenn `job.source` nicht leer ist, zeigt die Job-Karte in `/jobs/` ein Quellen-Badge an. |
| `FR-JOB-06` | Manuelles Erstellen, Bearbeiten & Archivieren von Stellen | `v0.2.0` | `Umgesetzt` | Soll | Web-UI-Formulare `/jobs/new/` und `/jobs/<pk>/edit/` zum Anlegen manueller Stellenangebote (mit automatisch generierter `manual:<uuid>`-ID und leerem `source_mailbox`) sowie zum Bearbeiten aller Stellen (unter Schutz von `source_message_id` & `source_mailbox`), plus `JobStatus.ARCHIVED` (`POST /jobs/<pk>/archive/`) mit Standard-Ausblendung in `/jobs/` und Dashboard. |

### 4.4 Bewerbungen (`APP`)

| ID | Anforderung | Ziel | Status | Priorität | Akzeptanzkriterien |
|---|---|---|---|---|---|
| `FR-APP-01` | Bewerbung aus Stellenangebot anlegen | `v0.1.0` | `Umgesetzt` | Muss | `POST /applications/create/<job_pk>/` legt über `get_or_create(job=job)` genau eine `Application` an (1:1-Beziehung). Bei Neuanlage wird `JobOffer.status` auf `JobStatus.PREPARING` gesetzt und eine Erfolgs-Message angezeigt; existiert bereits eine Bewerbung, wird keine zweite angelegt und eine Info-Message angezeigt. |
| `FR-APP-02` | Bewerbungsübersicht | `v0.1.0` | `Umgesetzt` | Muss | `/applications/` listet alle `Application`-Einträge (sortiert nach `-created_at`, optimiert mit `select_related("job", "cv", "cover_letter")`), zeigt Bewerbungs- und Job-Metadaten sowie verlinkte Downloads für `cv` und `cover_letter`. |
| `FR-APP-03` | Bewusste Status-Unabhängigkeit | `v0.1.0` | `Umgesetzt` | Muss | Abgesehen von der initialen Anlage (`FR-APP-01`) werden `JobOffer.status` und `Application.status` nicht automatisch synchronisiert. |
| `FR-APP-04` | Bewerbung in der Web-UI bearbeiten, filtern & löschen | `v0.2.0` | `Umgesetzt` | Muss | Eigene View `/applications/<pk>/edit/` zur Auswahl aktiver `Document`-Einträge (`cv`, `cover_letter`, inkl. Erhalt bereits zugeordneter inaktiver Einträge), Pflege von `status`, `notes` und `submitted_at` (Auto-Befüllung bei Status `Beworben`, sofern leer) mit sicherem `next`-Rücksprung; Filter (`q`, `status`) und `POST /applications/<pk>/delete/` (belässt `JobOffer.status` unverändert gemäß `ADR-007`). |
| `FR-APP-05` | Zertifikate einer Bewerbung zuordnen | `v0.2.0` | `Umgesetzt` | Soll | `Application` besitzt eine M2M-Beziehung zu `Certificate`, nach Kategorie gruppiert auswählbar in `/applications/<pk>/edit/` (aktive Zertifikate + bereits zugeordnete inaktive Einträge) und sichtbar in `/applications/` inkl. PDF-Download-Links (`certificates:download`). |

### 4.5 Bewerbungsdokumente (`DOC`)

| ID | Anforderung | Ziel | Status | Priorität | Akzeptanzkriterien |
|---|---|---|---|---|---|
| `FR-DOC-01` | DOCX-Upload & strenge Inhaltsvalidierung | `v0.1.0` | `Umgesetzt` | Muss | `/documents/upload/` akzeptiert ausschließlich `.docx`-Dateien ≤ 10 MB, die ein valides ZIP-Archiv mit `[Content_Types].xml` und `word/document.xml` sind. Ungültige Dateien werden mit klaren deutschen Fehlermeldungen abgelehnt. |
| `FR-DOC-02` | Filterbare Dokumentübersicht | `v0.1.0` | `Umgesetzt` | Muss | `/documents/` zeigt Zähler aktiver Lebensläufe und Anschreiben und filtert nach Suche (`q` in `title`), `type` (`cv`/`cover_letter`) und `state` (`active`/`inactive`). |
| `FR-DOC-03` | Bearbeiten mit Bereinigung alter Dateien | `v0.1.0` | `Umgesetzt` | Muss | Beim Ersetzen der Datei über `/documents/<pk>/edit/` wird die bisherige Datei im Storage gelöscht, sobald das Update gespeichert ist. |
| `FR-DOC-04` | Aktiv/Inaktiv-Schaltung & geschützter Download | `v0.1.0` | `Umgesetzt` | Muss | `POST /documents/<pk>/toggle-active/` schaltet `active` um (`limit_choices_to` in `Application` berücksichtigt nur aktive Dokumente). `GET /documents/<pk>/download/` liefert die Datei nur authentifiziert per `FileResponse(..., as_attachment=True)`. |
| `FR-DOC-05` | Vollständiges Löschen | `v0.1.0` | `Umgesetzt` | Muss | `POST /documents/<pk>/delete/` löscht sowohl den Datenbankeintrag als auch die physische Datei aus `MEDIA_ROOT`. |

### 4.6 Zertifikate (`CERT`)

| ID | Anforderung | Ziel | Status | Priorität | Akzeptanzkriterien |
|---|---|---|---|---|---|
| `FR-CERT-01` | PDF-Upload & Signatur-/Datumsvalidierung | `v0.1.0` | `Umgesetzt` | Muss | `/certificates/upload/` akzeptiert ausschließlich `.pdf`-Dateien ≤ 15 MB, deren Inhalt mit `%PDF-` beginnt. Ist `expires_at` gesetzt, darf es nicht vor `issued_at` liegen. |
| `FR-CERT-02` | Filterbare Zertifikatsübersicht | `v0.1.0` | `Umgesetzt` | Muss | `/certificates/` filtert nach Freitext (`title`, `issuer`, `credential_id`), `category` (`CertificateCategory`) und `state` (`active`/`inactive`). |
| `FR-CERT-03` | Bearbeiten & Storage-Bereinigung | `v0.1.0` | `Umgesetzt` | Muss | `/certificates/<pk>/edit/` erlaubt Metadaten- und Datei-Updates unter Beibehaltung der bisherigen Datei bei leerem File-Input bzw. Löschung der alten Datei bei Dateitausch. |
| `FR-CERT-04` | Geschützter PDF-Download & Nachweis-Link | `v0.1.0` | `Umgesetzt` | Muss | `GET /certificates/<pk>/download/` liefert die PDF-Datei authentifiziert per `FileResponse(..., as_attachment=True)`. Wenn `credential_url` gesetzt ist, wird `Nachweis ↗` mit `rel="noopener noreferrer"` angezeigt. |
| `FR-CERT-05` | Aktiv/Inaktiv & Löschen | `v0.1.0` | `Umgesetzt` | Muss | `POST /certificates/<pk>/toggle-active/` schaltet `active` um; `POST /certificates/<pk>/delete/` löscht Datensatz und PDF-Datei. |

### 4.7 Mail-Import-Pipeline & UI-Trigger (`MAIL`)

| ID | Anforderung | Ziel | Status | Priorität | Akzeptanzkriterien |
|---|---|---|---|---|---|
| `FR-MAIL-01` | Gmail OAuth 2.0 Read-Only | `v0.1.0` | `Umgesetzt` | Muss | Authentifizierung erfolgt ausschließlich mit Scope `https://www.googleapis.com/auth/gmail.readonly` unter Verwendung von `.secrets/gmail-credentials.json` und `.secrets/gmail-token.json`; abgelaufene Tokens werden automatisch aktualisiert. |
| `FR-MAIL-02` | Zentrale Newsletter-Provider-Registry | `v0.1.0` / `v0.2.0` | `Umgesetzt` | Muss | `NewsletterProvider` bindet jeden Anbieter an genau einen `MailProvider` (`gmail` oder `webde`), definiert `sender`, `gmail_label`, `parser`, `active` und generiert `gmail_query` (`label:<label> from:<sender>` für `gmail`; `label:<label>` für weitergeleitete `webde`-Newsletter). Aktiv: `xing` (`GMAIL`) sowie seit `AP-13` `linkedin`, `stepstone` und `indeed` (`WEBDE`-Weiterleitungen). |
| `FR-MAIL-03` | Gmail Label-Routing & Herkunfts-Metadaten (`AP-6`) | `v0.1.0` | `Umgesetzt` | Muss | Route 1 (`CareerHub/Jobs`, `MailType.JOB`) und Route 2 (aktive Gmail-`NewsletterProvider`, `MailType.NEWSLETTER`) werden getrennt abgefragt. `source_mailbox` speichert bei WEB.DE-Weiterleitung die erkannte `@web.de`-Adresse, sonst die Gmail-Empfängeradresse (`Delivered-To`/`To`/Fallback). `source` speichert `"xing"`, `"linkedin"` oder `"email"`. |
| `FR-MAIL-04` | Multi-Job-Parser für LinkedIn & XING (`AP-7`) | `v0.1.0` | `Umgesetzt` | Muss | Weitergeleitete LinkedIn-Mails (inkl. Einzelstellen-Betreff `Wg: ... stellt ein: ...`) extrahieren alle enthaltenen `/jobs/view/<id>`- bzw. `/comm/jobs/view/<id>`-Stellenblöcke mit kanonischer URL `https://www.linkedin.com/jobs/view/<id>/`. XING-Newsletter extrahieren alle enthaltenen `xing.com/jobs/...`-Angebote aus HTML oder Text ohne Tracking-Parameter. In `CareerHub/Newsletter/*` (`MailType.NEWSLETTER`) erfolgt bei 0 erkannten Portal-Jobs kein Einzelmail-Fallback (`ValueError` → als Fehler/übersprungen gezählt). |
| `FR-MAIL-05` | Nachrichtenübergreifender Duplikatschutz & Längen-Kappung (`AP-7`) | `v0.1.0` | `Umgesetzt` | Muss | `source_message_id` wird deterministisch gebildet (`linkedin:<id>`, `xing:<slug_oder_hash>`, Fallback `<normalized_message_id>` bzw. `<normalized_message_id>#<idx>`), stets ≤ 255 Zeichen. Bestehende `JobOffer`-Datensätze werden nie überschrieben. |
| `FR-MAIL-06` | Keyword-Classifier-Erweiterung & Betreff-Bereinigung (`AP-7`) | `v0.1.0` | `Umgesetzt` | Muss | `JobCategory.SOFTWARE_TESTER` erkennt zusätzlich `"testmanager"` und `"test manager"`. Einzelmail-Fallback bereinigt `Wg:`/`Fwd:` (inkl. `\u00a0`) sowie `<Unternehmen> stellt ein: <Jobtitel>`. |
| `FR-MAIL-07` | Fehlertoleranter Orchestrierungs-Service & CLI (`AP-8`) | `v0.1.0` | `Umgesetzt` | Muss | Ein zentraler Service liefert `GmailImportSummary` (`processed_messages`, `extracted_jobs`, `created_jobs`, `skipped_duplicates`, `failed_messages`, `errors`). Einzelne fehlerhafte Mails brechen den Batch nicht ab. Das Management Command `import_gmail_jobs` unterstützt `--max-results`, `--provider`, `--jobs-only` und `--mailbox` (bei `--provider` + `--jobs-only` → `CommandError`). |
| `FR-MAIL-08` | Web-UI-Import-Button in `/jobs/` (`AP-8`) | `v0.1.0` | `Umgesetzt` | Muss | Auf `/jobs/` befindet sich ein POST-Formular mit Quellen-Auswahl (`<select name="scope">`: `all`, `jobs`, `provider:<key>`) und Button „Gmail-Import starten“ (`POST /mail-import/gmail/run/`). Der Endpoint ist mit `@login_required` + `@require_POST` + CSRF geschützt, nutzt non-interaktives OAuth (`interactive=False` mit automatischem Refresh und klarer Fehlermeldung via `GmailAuthRequiredError` bei fehlendem/abgelaufenem Token) und meldet Ergebnis oder Fehler per Django Flash-Message zurück nach `/jobs/`. |

### 4.8 Konfiguration, Lokalisierung & Bereinigung (`CLEAN`)

| ID | Anforderung | Ziel | Status | Priorität | Akzeptanzkriterien |
|---|---|---|---|---|---|
| `FR-CLEAN-01` | `.env`-gesteuerte Django-Core-Settings (`AP-9`) | `v0.1.0` | `Umgesetzt` | Muss | `config/settings.py` liest `SECRET_KEY` (`DJANGO_SECRET_KEY` mit Dev-Fallback bei `DEBUG=True`, `ImproperlyConfigured` bei `DEBUG=False`), `DEBUG` (`DJANGO_DEBUG`) und `ALLOWED_HOSTS` (`DJANGO_ALLOWED_HOSTS`) aus der Umgebung statt hartcodierter Werte. |
| `FR-CLEAN-02` | Deutsche Lokalisierung (`AP-9`) | `v0.1.0` | `Umgesetzt` | Muss | `config/settings.py` setzt `LANGUAGE_CODE = "de-de"` und `TIME_ZONE = "Europe/Berlin"` (`USE_I18N = True`, `USE_TZ = True`), sodass Datums-, Zeit- und Formularmeldungen konsistent zur deutschen Oberfläche passen. |
| `FR-CLEAN-03` | Altlasten-Bereinigung (`AP-9`) | `v0.1.0` | `Umgesetzt` | Muss | Ungenutzte Altlasten wurden aus dem Repository entfernt: `dashboard/templates/dashboard/landing.html`, das redundante Root-`image.png` (ersetzt durch `docs/images/career-hub-hero.png`) sowie die lokale 0-Byte-Datei `db.sqlite3`. |

---

## 5. Nicht-funktionale Anforderungen

| ID | Kategorie | Anforderung & Messkriterium |
|---|---|---|
| `NFR-SEC-01` | Sicherheit | Alle Web-Views außer `/accounts/login/` erfordern eine aktive Session (`@login_required`); alle schreibenden/löschenden/importierenden Endpoints erfordern `POST` (`@require_POST`) und gültiges CSRF-Token. |
| `NFR-SEC-02` | Secrets | `.env`, `.secrets/gmail-credentials.json`, `.secrets/gmail-token.json`, `media/` und `logs/` dürfen niemals in Git versioniert werden (`git check-ignore` muss für alle greifen). |
| `NFR-SEC-03` | Datei-Validierung | Uploads werden sowohl über Dateierweiterung (`FileExtensionValidator`), Dateigröße (`10 MB` DOCX, `15 MB` PDF) als auch über Dateistruktur/-Signatur (ZIP-XML bei DOCX, `%PDF-` bei PDF) validiert. |
| `NFR-SEC-04` | Externe Links | Alle externen Links (`job_url`, `credential_url`) öffnen mit `target="_blank" rel="noopener noreferrer"`. |
| `NFR-PRIV-01` | Datenschutz / Lokalität | Keine externen Tracking-Skripte, keine Laufzeit-CDNs für Styles/Icons in produktiven Templates; Tailwind CSS wird lokal via `django-tailwind-cli` kompiliert. |
| `NFR-REL-01` | Idempotenz | Mehrfaches Ausführen des Mail-Imports (CLI oder UI) auf denselben Gmail-Labels erzeugt exakt `0` doppelte `JobOffer`-Einträge und überschreibt keine bereits manuell geänderten Status-/Stellendaten. |
| `NFR-REL-02` | Fehlertoleranz | Eine fehlerhafte E-Mail (z. B. fehlender Header, unerwartetes HTML, API-Einzelfehler) protokolliert den Fehler im `GmailImportSummary` und lässt alle übrigen Nachrichten desselben Laufs weiterverarbeiten. |
| `NFR-PERF-01` | Datenbank & UI-Listen | `JobOffer`-Listen nutzen Pagination (`20` pro Seite) und DB-Indizes auf `category`, `status`, `received_at`; `Application`-Listen nutzen `select_related("job", "cv", "cover_letter")`. |
| `NFR-PERF-02` | Import-Laufzeit | Die `GmailProvider`-Verbindung (`build_service()`) wird pro Import-Lauf wiederverwendet (kein erneuter Service-Build pro Nachricht). Der UI-Import-Button begrenzt den Batch standardmäßig auf `max_results=25`, um synchrone Request-Timeouts zu vermeiden. |
| `NFR-UX-01` | Design & Sprache | Einheitliches Dark-UI (`Slate-950` / `Slate-900` / `Blue-600` / `Emerald-600`) gemäß [ui-design-specification.md](ui-design-specification.md); alle Nutzertexte, Labels, Fehlermeldungen und Flash-Messages durchgängig auf Deutsch. |
| `NFR-UX-02` | Barrierefreiheit | `<html lang="de">`, explizite `<label for="...">`-Zuordnungen, `aria-label` für Navigationen, `aria-live="polite"` für Flash-Messages und `role="alert"` für Fehlerboxen. |
| `NFR-MAINT-01` | Wartbarkeit | Saubere Trennung in fokussierte Django-Apps (`dashboard`, `jobs`, `applications`, `documents`, `certificates`, `mail_import`) ohne zyklische Abhängigkeiten. |
| `NFR-MAINT-02` | Testbarkeit | Alle produktiven Änderungen werden durch automatisierte Tests abgesichert (aktuelle Baseline: `157` Tests; `manage.py check` fehlerfrei; Mail-Import-Tests ausschließlich mit lokalen Fixtures/Mocks ohne Live-Gmail-Zugriff). |

---

## 6. Glossar & Domänenbegriffe

| Begriff | Definition in Career Hub |
|---|---|
| **`JobOffer`** | Ein einzelnes Stellenangebot in PostgreSQL (aus Gmail importiert oder ab `v0.2.0` manuell erfasst). |
| **`Application`** | Ein konkreter Bewerbungsvorgang in 1:1-Beziehung zu genau einem `JobOffer` inklusive zugeordnetem Lebenslauf, Anschreiben, Status und Notizen. |
| **`Document`** | Eine versionierte Word-Bewerbungsunterlage (`.docx`) vom Typ `cv` (Lebenslauf) oder `cover_letter` (Anschreiben). |
| **`Certificate`** | Ein Qualifikationsnachweis als PDF-Datei (`.pdf`) mit Anbieter, Kategorie, Ausstellungs-/Ablaufdatum und optionaler `credential_id` / `credential_url`. |
| **`MailProvider`** | Technisches Transport-/Empfangspostfach auf Scope-Ebene (`gmail`, `webde`). |
| **`NewsletterProvider`** | Konfigurierbarer Anbieter von Job-Newslettern (z. B. `xing`), der exakt einem `MailProvider`, einem Absender, einem Gmail-Label und einem Parser zugeordnet ist. |
| **`source`** | Fachliche Herkunft/Portal einer Stelle (`"xing"`, `"linkedin"`, `"stepstone"`, `"indeed"`, `"email"` oder `"manual"`). |
| **`source_mailbox`** | E-Mail-Adresse des **ursprünglichen Postfachs**, in dem die Stellenmail ursprünglich eingegangen ist (z. B. `@web.de` bei manueller Weiterleitung, sonst die Gmail-Adresse). |
| **`source_message_id`** | Eindeutiger, normalisierter Duplikatschutz-Schlüssel pro Stelle (`linkedin:<id>`, `xing:<slug_oder_hash>`, Fallback `<normalized_message_id>[#<index>]`, maximal 255 Zeichen). |
