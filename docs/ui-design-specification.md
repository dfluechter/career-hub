# 🎨 UI/UX-Spezifikation & Design-Briefing – Career Hub

> **Dokumenttyp:** Verbindliche UI/UX-Spezifikation
> **Status:** `v0.3.0`-UI vollständig umgesetzt (`AP-1` bis `AP-13`)
> **Tech-Stack:** Django Templates + Tailwind CSS v4 (`django-tailwind-cli`, keine Runtime-CDNs)
> **Design-Sprache:** Modernes Dark-UI (`Slate-950` / `Slate-900` mit `Blue-600`- & `Emerald-600`-Akzenten)

---

## 1. Design-System & Tailwind-Tokens

| Element | Semantik / Zweck | Verbindliche Tailwind-Klassen |
|---|---|---|
| **App-Hintergrund (Canvas)** | Gesamte Seitenbasis (`<body>`) | `min-h-screen bg-slate-950 text-slate-100` |
| **Sidebar / Topbar (Chrome)** | Strukturelle Navigationselemente | `bg-slate-900` / `bg-slate-900/70` mit `border-slate-800` |
| **Karten & Container (Surface)** | Inhalts- und Filterkarten | `rounded-2xl border border-slate-800 bg-slate-900 p-5` (bzw. `p-6` / `p-8`) |
| **Sub-Container / Kacheln** | Eingebettete Gruppen (z. B. Unterlagen-Box) | `rounded-xl bg-slate-800 p-4` |
| **Formularfelder (Inputs/Selects)** | Text-, Such-, Datums-, Auswahlfelder | `w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100 focus:border-blue-500 focus:outline-none` |
| **Primäre Aktion (Primary CTA)** | Hauptaktionen (Speichern, Filtern, Upload, Stellenanzeige, Import) | `rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-500` |
| **Sekundäre Aktion (Outline)** | Zurücksetzen, Details, Bearbeiten, Abbrechen | `rounded-lg border border-slate-700 px-4 py-2.5 text-sm text-slate-300 transition hover:bg-slate-800` |
| **Workflow-/Erfolgs-Aktion** | Bewerbung vorbereiten | `rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-500` |
| **Destruktive Aktion** | Löschen (mit Bestätigungsdialog) | `rounded-lg border border-red-500/30 px-3 py-2 text-sm text-red-400 hover:bg-red-500/10` |
| **Status-/Kategorie-Badges** | Kategorie, Status, Quelle, Aktiv/Inaktiv | `rounded-full px-2.5 py-1 text-xs font-medium` (`bg-blue-500/10 text-blue-400`, `bg-slate-800 text-slate-300`, `bg-emerald-500/10 text-emerald-400`, `border border-slate-700 bg-slate-950 text-slate-300`) |
| **Flash-Messages (Alerts)** | Django Messages (`error`, `warning`, `info`, `success`) | `rounded-xl border px-4 py-3 text-sm` in `red-500`, `amber-500`, `blue-500` oder `emerald-500` mit `/10`-Hintergrund und `/20`-Rahmen |
| **Empty States** | Leere Listen | `rounded-2xl border border-dashed border-slate-700 bg-slate-900 px-6 py-16 text-center` |

---

## 2. App-Shell & Navigation (`templates/base.html`)

- **Struktur:** Zweispaltiges Layout ab `lg:` (`lg:flex`) mit linker Sidebar (`lg:w-64 lg:shrink-0`) und rechtem Hauptbereich (`min-w-0 flex-1`).
- **Sidebar:**
  - Brand-Bereich oben (`Dominik` / `Career Hub`) verlinkt auf `dashboard:index`.
  - Hauptnavigation (`<nav aria-label="Hauptnavigation">`) ist **nur bei `request.user.is_authenticated`** sichtbar und enthält genau 5 Bereiche:
    1. `Dashboard` (`dashboard:index`)
    2. `Stellenangebote` (`jobs:list`)
    3. `Bewerbungen` (`applications:list`)
    4. `Dokumente` (`documents:list`)
    5. `Zertifikate` (`certificates:list`)
  - Aktives Element wird über `request.resolver_match.namespace` mit `bg-blue-600 text-white` hervorgehoben.
- **Topbar (`<header>`):**
  - Zeigt Bereichsuntertitel `Bewerbungsmanagement`.
  - Wenn angemeldet: `request.user.username` (mit Untertitel `Administrator` bei `is_superuser`), `Admin`-Link zu `admin:index` (nur `is_staff`) und `POST`-Formular-Button `Abmelden` (`logout`).
- **Messages-Container:** Direkt oberhalb von `{% block content %}` mit `aria-live="polite"`; `error`-Meldungen tragen `role="alert"`, andere `role="status"`.

---

## 3. Spezifikation des `v0.1.0` Gmail-Import-Buttons (`AP-8`)

Gemäß `ADR-006` wird der Gmail-Import bereits in `v0.1.0` direkt aus der Web-UI ausgelöst.

### 3.1 Platzierung & Layout (`templates/jobs/job_list.html`)

- Im Header von `templates/jobs/job_list.html` existiert ein rechtsbündig flexfähiger Header-Container (`sm:flex sm:items-end sm:justify-between`).
- Rechts neben dem Seitentitel `Stellenangebote` befindet sich das Import-Formular:
  - `<form method="post" action="{% url 'mail_import:run-gmail' %}">`
  - `{% csrf_token %}`
  - `<input type="hidden" name="next" value="{{ request.get_full_path }}">` (damit aktive Filter nach dem Import erhalten bleiben können, Fallback `jobs:list`).
  - Quellen-Auswahl `<select name="scope" aria-label="Import-Quelle">` mit den Optionen `all` (`Alle Quellen (Jobs & Newsletter)`), `jobs` (`Nur CareerHub/Jobs`) sowie dynamisch für jeden Gmail-gerouteten Newsletter-Anbieter `provider:<key>` (`Nur <Name>-Newsletter`: aktuell `XING`, `LinkedIn`, `StepStone`, `Indeed`).
  - Submit-Button **`Gmail-Import starten`** (inkl. Doppelklick-Schutz via `onsubmit` mit `disabled:pointer-events-none disabled:cursor-not-allowed disabled:opacity-60`).
- **Optionaler Hinweis im Empty State:** Im Empty State von `job_list.html` bleibt der Hinweis auf Filteranpassung bzw. Import erhalten; der Header-Button ist immer erreichbar (auch bei `0` Stellen).

### 3.2 Rückmeldung & Fehlerdarstellung

- Erfolgs-, Warn- und Fehlermeldungen erscheinen im globalen Django-Messages-Banner von `base.html`:
  - **Erfolg (`success`, grün):** Anzahl neu importierter Stellen, übersprungener Duplikate und geprüfter Mails.
  - **Teilfehler (`warning`, gelb):** Hinweis, falls einzelne E-Mails beim Parsing fehlschlugen (`failed_messages > 0`).
  - **Verbindungs-/OAuth-Fehler (`error`, rot):** Verständlicher deutscher Hinweis (z. B. fehlende `.secrets/gmail-credentials.json` oder fehlgeschlagene Gmail-Authentifizierung) ohne Absturz oder Stacktrace.

---

## 4. Screen-Katalog (Ist-Stand `v0.1.0` & Ausblick `v0.2.0`)

### 4.1 Umgesetzte Screens (`v0.1.0`)

| Screen / Template | Route | Hauptinhalte & Aktionen |
|---|---|---|
| **Login** (`templates/registration/login.html`) | `/accounts/login/` | Zentrierte Dark-Card (`max-w-md`), `Benutzername`, `Passwort`, `next`-Hidden-Input, rote Fehlerbox bei `form.errors`, voller `Anmelden`-Button. |
| **Dashboard** (`templates/dashboard/index.html`) | `/dashboard/` | 4 KPI-Karten (`Stellenangebote`, `Bewerbungen`, `Dokumente` inkl. `cv_count`/`cover_letter_count`, `Zertifikate` mit Link `Zertifikate anzeigen →`), `Aktuelle Stellenangebote` (Top 5), `Zielprofile`-Quicklinks (`?category=...`), `Bewerbungsunterlagen`-Zusammenfassung. |
| **Stellenliste** (`templates/jobs/job_list.html`) | `/jobs/` | Header (`Stelle anlegen`-Button + Gmail-Import-Formular), 4-fach Filterbar (`q`, `category`, `status` inkl. `Archiviert`, `mailbox`) + `Filtern`/`Zurücksetzen`, Job-Karten (`category`-, `status`- & optional `source`-Badge, Titel-Link, Firma, Standort, optionales Postfach, Datum, `Details`- & `Stellenanzeige`-Button), Pagination (20/Seite) mit Filter-Erhalt; archivierte Stellen standardmäßig ausgeblendet. |
| **Stellen-Formular** (`templates/jobs/job_form.html`) | `/jobs/new/`, `/jobs/<pk>/edit/` | `max-w-3xl`-Dark-Card für manuelle Anlage (`source="manual"`, `received_at` vorbelegt, `manual:<uuid>`) und Bearbeitung bestehender/importierter Stellen (`title`, `company`, `location`, `category`, `status`, `job_url`, `source`, `received_at`) inkl. schreibgeschützter Anzeige von `Postfach` & `ID`. |
| **Stellen-Detail** (`templates/jobs/job_detail.html`) | `/jobs/<pk>/` | Zurück-Link, Header mit Badges, `Bearbeiten`-Button & `Stellenanzeige öffnen ↗`, `<dl>`-Informationsbox (`Kategorie`, `Quelle`, `Postfach`, `Eingegangen`, `E-Mail-ID`), Seitenleiste mit Status-Formular (`jobs:status-update`), `Bewerbung vorbereiten`-Button (`applications:create` → `/applications/<pk>/edit/`) bzw. Statusbox `Bewerbung vorhanden` mit `Bewerbung bearbeiten` sowie `Stelle archivieren` / `Aus Archiv wiederherstellen` (`jobs:toggle-archive`). |
| **Bewerbungsübersicht** (`templates/applications/application_list.html`) | `/applications/` | Filterbar (`q`, `status`), Karten pro `Application` mit Status- & Kategorie-Badge, Titel-Link auf `jobs:detail`, Metadaten (`Erstellt`, `Beworben`), gekürzter Notizen-Vorschau, rechter Box `Bewerbungsunterlagen` mit Downloads für `cv`, `cover_letter` (`documents:download`) und `certificates` (`certificates:download`) sowie Aktionen `Bewerbung bearbeiten`, `Stellenangebot öffnen` und `Löschen` (POST mit Confirm). |
| **Bewerbung bearbeiten** (`templates/applications/application_form.html`) | `/applications/<pk>/edit/` | `max-w-3xl`-Dark-Card mit Stellenkontext, `status`, `submitted_at` (`datetime-local`), `cv` & `cover_letter` (inkl. `(inaktiv)`-Erhalt), nach `CertificateCategory` gruppierter Checkbox-Auswahl für `certificates` (inkl. `Inaktiv`/`Abgelaufen`-Badges), `notes` sowie `next`-gestütztem Speichern/Abbrechen. |
| **Dokumentenliste** (`templates/documents/document_list.html`) | `/documents/` | Header + `Dokument hochladen`, 2 Zählerkarten (`Aktive Lebensläufe`, `Aktive Anschreiben`), Filter (`q`, `type`, `state`), 3-spaltiges Grid mit Aktionen (`Herunterladen`, `Bearbeiten`, `Aktivieren`/`Deaktivieren`, `Löschen` mit Confirm). |
| **Dokumenten-Formular** (`templates/documents/document_form.html`) | `/documents/upload/`, `/documents/<pk>/edit/` | `max-w-3xl`-Card, Hinweis `Erlaubt sind DOCX-Dateien bis maximal 10 MB.`, Felder `title`, `document_type`, `file` (inkl. Anzeige aktueller Datei beim Bearbeiten), `description`, `active`. |
| **Zertifikatsliste** (`templates/certificates/certificate_list.html`) | `/certificates/` | Header + `Zertifikat hochladen`, Filter (`q`, `category`, `state`), 3-spaltiges Grid mit Aktionen (`PDF`, optional `Nachweis ↗`, `Bearbeiten`, `Aktivieren`/`Deaktivieren`, `Löschen` mit Confirm). |
| **Zertifikats-Formular** (`templates/certificates/certificate_form.html`) | `/certificates/upload/`, `/certificates/<pk>/edit/` | `max-w-3xl`-Card, Hinweis `Erlaubt sind PDF-Dateien bis maximal 15 MB.`, Felder für Titel, Anbieter, Kategorie, PDF, Ausstellungs-/Ablaufdatum, Credential-ID/-URL, Beschreibung, Aktiv. |

### 4.2 Geplante Screens (`v0.2.0`)

- Alle geplanten `v0.2.0`-Web-UI-Screens (`AP-10`, `AP-11`, `AP-12`) sind umgesetzt. Offen in `v0.2.0` ist ausschließlich `AP-13` (weitere Newsletter-Provider & lokaler Zeitplan).

---

## 5. Barrierefreiheit & Altlasten-Bereinigung

### 5.1 Verbindliche A11y-Standards

- Dokumentensprache `<html lang="de">`.
- Jedes Formularfeld besitzt ein eindeutiges `<label for="...">`.
- Navigationsbereiche tragen `aria-label` (`Hauptnavigation`, `Seitennavigation`).
- Fehlerboxen nutzen `role="alert"`; Statusmeldungen `role="status"` bzw. `aria-live="polite"`.
- Externe Links nutzen `target="_blank" rel="noopener noreferrer"`.

### 5.2 Entfernte Template-Altlast (`AP-9`)

- Die veraltete Prototyp-Datei `dashboard/templates/dashboard/landing.html` (englische Sprache, Tailwind/Lucide via CDN, Demo-Kanban) wurde im Rahmen von `AP-9` ersatzlos aus dem Repository entfernt.
