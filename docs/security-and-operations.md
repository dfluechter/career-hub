# 🔐 Sicherheit, Konfiguration & Lokaler Betrieb – Career Hub

> **Dokumenttyp:** Verbindliche Sicherheits-, Konfigurations- und Betriebsspezifikation
> **Betriebsmodell:** Dauerhaft rein lokal unter Windows (Single-User, `127.0.0.1:8000`, lokale PostgreSQL 17.x)
> **Verknüpfte ADRs:** [ADR-001](adr.md#adr-001), [ADR-002](adr.md#adr-002), [ADR-008](adr.md#adr-008), [ADR-011](adr.md#adr-011)

---

## 1. Sicherheitsmodell (Local-First Single-User)

Auch wenn Career Hub ausschließlich lokal betrieben wird (`ADR-001`), gelten verbindliche Sicherheitsstandards:

1. **Authentifizierungspflicht:** Alle fachlichen Views (`dashboard`, `jobs`, `applications`, `documents`, `certificates`, `mail_import`) sind mit `@login_required` geschützt (`LOGIN_URL = "/accounts/login/"`).
2. **HTTP-Methoden & CSRF:** Alle schreibenden/ändernden Aktionen (`jobs:status-update`, `jobs:toggle-archive`, `applications:create`, `applications:delete`, `documents:toggle-active`, `documents:delete`, `certificates:toggle-active`, `certificates:delete`, `mail_import:run-gmail`, `logout`) verwenden ausschließlich `POST` (`@require_POST`) mit Django-CSRF-Schutz.
3. **Upload-Sicherheit (`ADR-008`):**
   - `DocumentForm`: ausschließlich `.docx`, max. `10 MB`, ZIP-Validierung auf `[Content_Types].xml` und `word/document.xml`.
   - `CertificateForm`: ausschließlich `.pdf`, max. `15 MB`, Magic-Byte-Prüfung auf `%PDF-`.
   - Auslieferung ausschließlich über geschützte Download-Views (`FileResponse(..., as_attachment=True)`).
4. **Sichere Redirects & externe Links:**
   - Redirect-Ziele aus Query/POST (`next` bei `mail_import:run-gmail` und `applications:update`) werden über `django.utils.http.url_has_allowed_host_and_scheme` geprüft.
   - Externe Links (`job_url`, `credential_url`) verwenden `target="_blank" rel="noopener noreferrer"`.
5. **Abhängigkeits-Audit:** Vor Releases und nach Paket-Updates prüft `uv run --with pip-audit pip-audit` alle Python-Abhängigkeiten auf bekannte Schwachstellen (verifiziert: `0` bekannte Schwachstellen mit `django>=5.2.20,<5.3` und `semver>=3.2.2`).

---

## 2. Secrets & Gmail OAuth 2.0

### 2.1 Verbotene Git-Artefakte

Folgende Pfade enthalten lokale Zugangsdaten, Nutzerdateien oder Runtime-Daten und sind per `.gitignore` dauerhaft ausgeschlossen:

- `.env` und `.env.*` (Ausnahme: `.env.example`)
- `.secrets/` (`gmail-credentials.json`, `gmail-token.json`)
- `media/` (hochgeladene Lebensläufe, Anschreiben, Zertifikate)
- `logs/` (lokale Import-Zeitplan-Logs wie `logs/gmail-import.log`)
- `db.sqlite3`

### 2.2 Gmail OAuth 2.0 Read-Only-Prozess

- **Berechtigungsumfang (Scope):** Ausschließlich `https://www.googleapis.com/auth/gmail.readonly`. Schreib-, Sende- oder Löschrechte im Postfach sind verboten.
- **Ablageort:**
  - Client-Secrets aus Google Cloud Console: `.secrets/gmail-credentials.json`
  - Persistiertes OAuth-Token inkl. Refresh-Token: `.secrets/gmail-token.json`
- **Erst-Authentifizierung:** Beim ersten Aufruf von `GmailProvider.authenticate()` ohne gültiges Token startet `InstalledAppFlow.from_client_secrets_file(...).run_local_server(port=0)` den lokalen Browser-Consent-Flow und schreibt anschließend `.secrets/gmail-token.json`.
- **Token-Erneuerung & Widerruf:**
  - Abgelaufene Access-Tokens mit gültigem `refresh_token` werden automatisch aktualisiert.
  - Bei ungültigem/widerrufenem Token (z. B. `invalid_grant` oder Wechsel des Google-Kontos): lokale Datei `.secrets/gmail-token.json` löschen und Import erneut lokal anstoßen, um ein frisches Token zu autorisieren.

### 2.3 Gmail-Filterregeln (Voraussetzung im Postfach)

| Regel | Gmail-Suchkriterium | Aktion |
|---|---|---|
| XING-Newsletter (direkt) | `from:jobs@mail.xing.com` | Label `CareerHub/Newsletter/XING` anwenden |
| LinkedIn-Newsletter (WEB.DE-Weiterleitung) | Weiterleitung mit `jobalerts-noreply@linkedin.com` | Label `CareerHub/Newsletter/LinkedIn` anwenden |
| StepStone-Newsletter (WEB.DE-Weiterleitung) | Weiterleitung mit `info@email.stepstone.de` | Label `CareerHub/Newsletter/StepStone` anwenden |
| Indeed-Newsletter (WEB.DE-Weiterleitung) | Weiterleitung mit `no-reply@indeed.com` | Label `CareerHub/Newsletter/Indeed` anwenden |
| Einzelstellen / sonstige WEB.DE-Weiterleitungen | Manuelle Auswahl / Weiterleitung an Googlemail | Label `CareerHub/Jobs` zuweisen |

---

## 3. Umgebungsvariablen & Konfigurations-Hardening (`AP-9`)

### 3.1 Umgebungsvariablen-Katalog

| Variable | Pflicht | Standardwert / Beispiel | Zweck |
|---|---|---|---|
| `DJANGO_SECRET_KEY` | Ja | `change-me` (lokal zufälliger Key) | Kryptografischer Key für Sessions, CSRF & Signing |
| `DJANGO_DEBUG` | Nein | `True` (lokal Dev) / `False` | Aktiviert Django-Debug-Modus & `MEDIA_URL`-Dev-Serving |
| `DJANGO_ALLOWED_HOSTS` | Nein | `127.0.0.1,localhost` | Erlaubte Host-Header (kommagetrennt) |
| `DATABASE_NAME` | Ja | `career_hub` | PostgreSQL-Datenbankname |
| `DATABASE_USER` | Ja | `career_hub_user` | PostgreSQL-Rollenname |
| `DATABASE_PASSWORD` | Ja | `change-me` | PostgreSQL-Passwort |
| `DATABASE_HOST` | Nein | `localhost` | PostgreSQL-Host |
| `DATABASE_PORT` | Nein | `5432` | PostgreSQL-Port |
| `GMAIL_CREDENTIALS_PATH` | Nein | `.secrets/gmail-credentials.json` | Optionaler Pfad zu Gmail-OAuth-Credentials |
| `GMAIL_TOKEN_PATH` | Nein | `.secrets/gmail-token.json` | Optionaler Pfad zum Gmail-OAuth-Token |
| `GMAIL_DEFAULT_MAILBOX` | Nein | `""` | Optionaler Fallback für `source_mailbox` |

### 3.2 Umgesetzte Änderungen in `config/settings.py` & `.env.example` (`AP-9`)

Im Rahmen von `AP-9` wurde `config/settings.py` vollständig auf `.env`-gestützte, deutsche Konfiguration umgestellt:

1. `SECRET_KEY` wird über `resolve_secret_key(os.getenv("DJANGO_SECRET_KEY"), debug=DEBUG)` geladen (lokaler Dev-Fallback bei `DEBUG=True`; `ImproperlyConfigured` bei `DEBUG=False` und leerem Key).
2. `DEBUG` wird über `parse_bool(os.getenv("DJANGO_DEBUG"), default=False)` geladen.
3. `ALLOWED_HOSTS` wird über `parse_allowed_hosts(os.getenv("DJANGO_ALLOWED_HOSTS"), default=("127.0.0.1", "localhost"))` geladen.
4. `LANGUAGE_CODE = "de-de"` und `TIME_ZONE = "Europe/Berlin"` (`USE_I18N = True`, `USE_TZ = True`).
5. `GMAIL_CREDENTIALS_PATH`, `GMAIL_TOKEN_PATH` und `GMAIL_DEFAULT_MAILBOX` sind konfigurierbar hinterlegt; `.env.example` wurde entsprechend ergänzt.

---

## 4. Lokaler Betrieb unter Windows (PowerShell)

### 4.1 Ersteinrichtung

```powershell
Set-Location "D:\dev\career-hub"
uv sync
Copy-Item -LiteralPath ".env.example" -Destination ".env"
```

PostgreSQL 17.x lokal einrichten (Rolle benötigt `CREATEDB`, damit Django die Testdatenbank `test_career_hub` anlegen kann):

```sql
CREATE ROLE career_hub_user WITH LOGIN PASSWORD 'DEIN_LOKALES_PASSWORT';
CREATE DATABASE career_hub OWNER career_hub_user;
ALTER ROLE career_hub_user CREATEDB;
```

Migrationen und lokalen Admin-Zugang anlegen:

```powershell
uv run python manage.py migrate
uv run python manage.py createsuperuser
```

### 4.2 Entwicklungsserver & Tailwind CSS

- **Django-Server starten:**
  ```powershell
  uv run python manage.py check
  uv run python manage.py runserver
  ```
- **Tailwind CSS neu kompilieren** (nach Änderungen an Templates oder Klassen in Forms):
  ```powershell
  uv run python manage.py tailwind build
  ```
  Alternativ im Watcher-Modus während der UI-Entwicklung:
  ```powershell
  uv run python manage.py tailwind watch
  ```

### 4.3 Gmail-Import im Betrieb

- **Über Web-UI (ab `AP-8`):** Auf `http://127.0.0.1:8000/jobs/` auf **„Gmail-Import starten“** klicken.
- **Über CLI (ab `AP-8` / `AP-13`):**
  ```powershell
  uv run python manage.py import_gmail_jobs
  uv run python manage.py import_gmail_jobs --max-results 50
  uv run python manage.py import_gmail_jobs --provider xing
  uv run python manage.py import_gmail_jobs --provider stepstone
  uv run python manage.py import_gmail_jobs --jobs-only
  uv run python manage.py import_gmail_jobs --non-interactive
  ```
- **Lokaler Windows-Zeitplan (`AP-13`, optional):**
  - Direkter Probelauf über den Runner (schreibt rotierendes Zeitstempel-Log nach `logs/gmail-import.log`):
    ```powershell
    .\scripts\run_gmail_import.ps1
    ```
  - Geplante Aufgabe im Windows Task Scheduler registrieren (Standard: alle 2 Stunden, `MaxResults=25`, ohne sichtbares Fenster):
    ```powershell
    .\scripts\register_gmail_import_task.ps1
    .\scripts\register_gmail_import_task.ps1 -IntervalHours 4 -MaxResults 50
    ```
  - Geplante Aufgabe wieder entfernen:
    ```powershell
    .\scripts\register_gmail_import_task.ps1 -Unregister
    ```
  - *Hinweis:* Vor der Aktivierung des Zeitplans muss ein gültiges lokales OAuth-Token (`.secrets/gmail-token.json`) vorliegen; bei widerrufenem/abgelaufenem Token bricht `--non-interactive` sauber mit Exit-Code `!= 0` im Log ab.

---

## 5. Lokale Datensicherung & Wiederherstellung

### 5.1 Backup (PostgreSQL + Media)

```powershell
$stamp = Get-Date -Format "yyyy-MM-dd_HHmm"
New-Item -ItemType Directory -Path ".\backups\$stamp" -Force | Out-Null
pg_dump -U career_hub_user -h localhost -F c -f ".\backups\$stamp\career_hub.dump" career_hub
Copy-Item -Path ".\media" -Destination ".\backups\$stamp\media" -Recurse
```

*(Hinweis: `backups/` darf nicht in Git eingecheckt werden — bei Bedarf außerhalb von `D:\dev\career-hub` ablegen, z. B. unter `D:\backups\career-hub\`.)*

### 5.2 Wiederherstellung

```powershell
pg_restore -U career_hub_user -h localhost -d career_hub --clean --if-exists ".\backups\<DATUM>\career_hub.dump"
```

---

## 6. Repository-Hygiene & Altlasten-Bereinigung (`AP-9` umgesetzt)

Folgende Altlasten wurden für den `v0.1.0`-Abschluss vollständig aus dem Repository entfernt:

| Datei / Artefakt | Grund der Entfernung | Status |
|---|---|---|
| `dashboard/templates/dashboard/landing.html` | Ungenutzter englischer CDN-Prototyp, verstößt gegen `ADR-009` | Entfernt (`AP-9`) |
| `image.png` (im Repository-Root) | Redundante Altdatei; Hero-Bild liegt unter `docs/images/career-hub-hero.png` | Entfernt (`AP-9`) |
| `db.sqlite3` (lokale 0-Byte-Datei) | Überbleibsel ohne Nutzung; DB ist ausschließlich PostgreSQL | Entfernt (`AP-9`) |
