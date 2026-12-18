# 🧭 Architecture Decision Records (ADR) – Career Hub

> **Dokumenttyp:** Verbindliches Entscheidungsprotokoll
> **Stand:** 2026-12-12 (Basis-Commit `052faed`)
> **Geltung:** Alle aufgeführten ADRs sind für Entwicklung, Tests und Dokumentation verbindlich.

---

## Übersicht

| ID | Titel | Status | Betroffene Bereiche |
|---|---|---|---|
| [ADR-001](#adr-001) | Dauerhaft lokaler Single-User-Monolith ohne Cloud-Deployment | Akzeptiert | Gesamtarchitektur, `config` |
| [ADR-002](#adr-002) | Gmail Read-Only OAuth 2.0 & Zwei-Kanal-Eingangsweg in `v0.1.0` | Akzeptiert | `mail_import`, `.secrets/` |
| [ADR-003](#adr-003) | Nachrichtenübergreifende kanonische `source_message_id` | Akzeptiert | `mail_import`, `jobs` |
| [ADR-004](#adr-004) | Multi-Job-Extraktion auch bei weitergeleiteten Einzelmails in `CareerHub/Jobs` | Akzeptiert | `mail_import` |
| [ADR-005](#adr-005) | Semantik von `source_mailbox` (Ursprungspostfach) & `source` (Portal) | Akzeptiert | `mail_import`, `jobs` |
| [ADR-006](#adr-006) | Dualer Import-Auslöser in `v0.1.0`: CLI & Web-UI-Import-Button | Akzeptiert (aktualisiert) | `mail_import`, `jobs` UI |
| [ADR-007](#adr-007) | Bewusste Status-Trennung zwischen `JobOffer` und `Application` | Akzeptiert | `jobs`, `applications` |
| [ADR-008](#adr-008) | Strenge Inhaltsprüfung bei Uploads & geschützte `FileResponse`-Downloads | Akzeptiert | `documents`, `certificates` |
| [ADR-009](#adr-009) | Serverseitige Django Templates & lokales Tailwind CSS v4 (keine CDNs) | Akzeptiert | `templates/`, `assets/` |
| [ADR-010](#adr-010) | Zentrale `NewsletterProvider`-Registry mit 1:1-`MailProvider`-Bindung | Akzeptiert | `mail_import` |
| [ADR-011](#adr-011) | Pflegegrenze Django Admin (`v0.1.0`) vs. Web-UI (`v0.2.0`) & Altlasten-Bereinigung | Akzeptiert | `applications`, `jobs`, `dashboard`, `config` |

---

<a id="adr-001"></a>
## ADR-001: Dauerhaft lokaler Single-User-Monolith ohne Cloud-Deployment

- **Status:** Akzeptiert (2026-12-12)
- **Kontext:** Career Hub ist ein persönliches Werkzeug für Bewerbungsmanagement und Mail-Import. Es stand zur Wahl, ob ein Multi-User-/SaaS- oder Cloud-Deployment (Docker, Reverse Proxy, Mandantentrennung) vorbereitet werden soll.
- **Entscheidung:** Career Hub wird **dauerhaft rein lokal** auf dem Arbeitsrechner des Eigentümers (`127.0.0.1:8000` + lokale PostgreSQL 17.x-Instanz) im Single-User-Modus betrieben.
- **Begründung:** Maximale Datensouveränität für sensible Lebensläufe, Anschreiben, Zertifikate und Gmail-OAuth-Tokens ohne Betriebskosten, Hosting-Risiken oder unnötige Mandantenkomplexität (`owner`-FKs, Registrierungsflows, Cloud-Storage).
- **Konsequenzen:**
  - Alle Fach-Models benötigen keinen `user`-/`owner`-ForeignKey; `@login_required` schützt die lokale Sitzung dennoch konsequent.
  - Keine Deployment-Skripte, Dockerfiles oder Cloud-Storage-Adapter nötig.
  - Lokale Backups (`pg_dump` + `media/`) liegen in der Verantwortung des lokalen Betriebs ([security-and-operations.md](security-and-operations.md)).

---

<a id="adr-002"></a>
## ADR-002: Gmail Read-Only OAuth 2.0 & Zwei-Kanal-Eingangsweg in `v0.1.0`

- **Status:** Akzeptiert
- **Kontext:** Stellenangebote treffen sowohl im Gmail-Konto (XING-Newsletter) als auch im WEB.DE-Postfach ein. Direkte IMAP-/Live-Anbindungen erhöhen Komplexität und Angriffsfläche.
- **Entscheidung:** Für `v0.1.0` existiert genau eine technische Schnittstelle: die **Gmail API v1** mit ausschließlich dem Read-Only-Scope `https://www.googleapis.com/auth/gmail.readonly`. Eingangswege sind:
  1. Direkte XING-Newsletter unter Gmail-Label `CareerHub/Newsletter/XING` (`from:jobs@mail.xing.com`).
  2. Manuell aus WEB.DE weitergeleitete Stellenmails/Digests unter Gmail-Label `CareerHub/Jobs`.
- **Begründung:** Read-Only-OAuth verhindert versehentliche Änderungen oder Löschungen im Postfach und reduziert die v0.1-Pipeline auf zwei eindeutig testbare Pfade.
- **Konsequenzen:**
  - Keine direkte IMAP-/Outlook-Integration in `v0.1.0`.
  - Gmail markiert importierte Mails nicht als gelesen/archiviert; Idempotenz muss vollständig über die Datenbank (`source_message_id`) gewährleistet werden.

---

<a id="adr-003"></a>
## ADR-003: Nachrichtenübergreifende kanonische `source_message_id`

- **Status:** Akzeptiert
- **Kontext:** Newsletter (XING) und weitergeleitete Portal-Digests (LinkedIn) enthalten mehrere Stellen pro E-Mail und empfehlen dieselbe Stelle häufig über mehrere Tage hinweg erneut.
- **Entscheidung:** `JobOffer.source_message_id` speichert bei erkannten Portal-Jobs die **nachrichtenübergreifende kanonische Job-ID** (`linkedin:<job_id>` bzw. `xing:<slug_oder_sha256>`). Nur beim generischen Einzelmail-Fallback wird die normalisierte E-Mail-`Message-ID` (ggf. mit `#<index>`) verwendet. Alle IDs werden kleingeschrieben und auf maximal 255 Zeichen begrenzt.
- **Begründung:** Eine rein pro Nachricht gebildete ID (`<message_id>#<index>`) würde beim zweiten Newsletter am Folgetag ein Duplikat erzeugen.
- **Konsequenzen:**
  - `import_parsed_job` (`get_or_create` auf `source_message_id`) schützt sowohl gegen erneutes Abrufen derselben Mail als auch gegen wiederholte Portal-Empfehlungen.
  - Bestehende `JobOffer`-Einträge (inkl. manuellem Status) werden niemals überschrieben.

---

<a id="adr-004"></a>
## ADR-004: Multi-Job-Extraktion auch bei weitergeleiteten Einzelmails in `CareerHub/Jobs`

- **Status:** Akzeptiert
- **Kontext:** Weitergeleitete LinkedIn-Mails in `CareerHub/Jobs` tragen oft einen Einzelstellen-Betreff (z. B. `Wg: Firma stellt ein: ...`), enthalten im Body aber einen Digest mit bis zu 6 Stellenangeboten.
- **Entscheidung:** Alle Mails unter `CareerHub/Jobs` werden zunächst auf bekannte Portal-Multi-Job-Muster (insbesondere LinkedIn- und XING-Joblinks) geprüft und liefern **alle enthaltenen Stellen (`1..N`)**. Nur wenn keine Portal-Struktur erkannt wird, greift der `1 Mail = 1 Job`-Fallback.
- **Begründung:** Es gehen keine relevanten Stellen aus weitergeleiteten Digests verloren.
- **Konsequenzen:** `parse_jobs_from_email_bytes(...) -> list[ParsedJobEmail]` wird die primäre Multi-Job-Schnittstelle; `parse_email_bytes(...)` bleibt als kompatible Wrapper-Funktion für den Einzelmail-Fall erhalten.

---

<a id="adr-005"></a>
## ADR-005: Semantik von `source_mailbox` (Ursprungspostfach) & `source` (Portal)

- **Status:** Akzeptiert
- **Kontext:** Bei Weiterleitungen von `@web.de` nach `@googlemail.com` ist aus Gmail-Sicht der technische Empfänger `googlemail.com`, fachlich stammt die Mail aber aus `web.de`. Gleichzeitig soll das Herkunftsportal (XING/LinkedIn) erkennbar bleiben.
- **Entscheidung:**
  - `JobOffer.source_mailbox` speichert das **ursprüngliche Postfach** (`@web.de`-Adresse, falls aus Weiterleitungs-Headern oder Body erkannt; sonst Gmail-Empfängeradresse).
  - `JobOffer.source` speichert das **erkannte Portal** (`"xing"`, `"linkedin"`, Fallback `"email"`).
- **Begründung:** Der bestehende Filter „Postfach“ in `/jobs/` unterscheidet sauber zwischen `web.de` und `googlemail.com`, während `source` das Portal-Badge in `/jobs/` und `/jobs/<pk>/` befüllt.
- **Konsequenzen:** Der Parser benötigt eine deterministische Postfach- und Portal-Erkennung vor der Persistierung.

---

<a id="adr-006"></a>
## ADR-006: Dualer Import-Auslöser in `v0.1.0`: CLI & Web-UI-Import-Button

- **Status:** Akzeptiert (ersetzt frühere D4-Annahme „ohne UI-Template-Änderungen“)
- **Kontext:** Ursprünglich sah Phase 4.7 nur ein Management Command vor. Für den täglichen Einsatz im Browser soll der Import jedoch ohne Terminal-Wechsel ausgelöst werden können.
- **Entscheidung:** Bereits in **`v0.1.0`** existieren zwei gleichberechtigte Auslöser auf Basis **eines** gemeinsamen Orchestrierungs-Services (`mail_import/services/gmail_importer.py`):
  1. **CLI:** `uv run python manage.py import_gmail_jobs` (mit `--max-results`, `--provider`, `--jobs-only`, `--mailbox`).
  2. **Web-UI-Import-Button:** Schaltfläche „Gmail-Import starten“ in `/jobs/` (`POST /mail-import/gmail/run/`, `@login_required`, `@require_POST`, CSRF-geschützt, `max_results=25`, Feedback per Django Messages).
- **Begründung:** Sofortige Nutzbarkeit im Browser bei weiterhin voller Automatisierbarkeit und Testbarkeit per CLI.
- **Konsequenzen:** `config/urls.py` bindet `mail_import.urls` ein, `templates/jobs/job_list.html` erhält das POST-Formular im Header, und OAuth-/API-Fehler müssen im Web-View sauber abgefangen und als User-Message dargestellt werden.

---

<a id="adr-007"></a>
## ADR-007: Bewusste Status-Trennung zwischen `JobOffer` und `Application`

- **Status:** Akzeptiert (2026-12-12)
- **Kontext:** `JobOffer.status` (`JobStatus`) und `Application.status` (`ApplicationStatus`) besitzen ähnliche Werte (`preparing`/`applied` vs. `preparing`/`submitted`/`interview`/`rejected`/`accepted`).
- **Entscheidung:** Beide Statusfelder bleiben **bewusst getrennt**. Die einzige automatische Kopplung erfolgt bei `applications:create`: Wird erstmals eine `Application` angelegt, wird `JobOffer.status` auf `JobStatus.PREPARING` gesetzt. Danach werden beide Status unabhängig gepflegt.
- **Begründung:** Verhindert unerwünschte Seiteneffekte und widersprüchliche implizite Überschreibungen zwischen Sichtungspipeline (`JobOffer`) und konkretem Bewerbungsprozess (`Application`).
- **Konsequenzen:** Keine Signals oder View-Hooks für wechselseitige Status-Synchronisation implementieren.

---

<a id="adr-008"></a>
## ADR-008: Strenge Inhaltsprüfung bei Uploads & geschützte `FileResponse`-Downloads

- **Status:** Akzeptiert
- **Kontext:** Bewerbungsunterlagen (`.docx`) und Zertifikate (`.pdf`) dürfen weder manipulierte/defekte Dateien in `media/` ablegen noch ungeschützt ausgeliefert werden.
- **Entscheidung:**
  - Uploads durchlaufen Dateierweiterungs-, Größen- und Struktur-/Signaturprüfung (`DOCX`: ≤ 10 MB, ZIP mit `[Content_Types].xml` + `word/document.xml`; `PDF`: ≤ 15 MB, Header `%PDF-`).
  - Downloads erfolgen ausschließlich über `@login_required`-Views mittels `FileResponse(..., as_attachment=True)`.
  - Alte Dateien werden bei Ersatz oder Löschung aktiv aus dem Storage entfernt.
- **Begründung:** Verhindert verwaiste Dateien, fehlerhafte Uploads und unautorisierte Downloads.
- **Konsequenzen:** Windows-Tests für `FileResponse` müssen `response.file_to_stream.close()` im `finally`-Block aufrufen, damit `TemporaryDirectory` sauber bereinigt wird.

---

<a id="adr-009"></a>
## ADR-009: Serverseitige Django Templates & lokales Tailwind CSS v4 (keine CDNs)

- **Status:** Akzeptiert
- **Kontext:** Die Anwendung soll ein konsistentes Dark-UI besitzen, ohne auf eine SPA-Architektur (React/Vue) oder externe CDN-Skripte angewiesen zu sein.
- **Entscheidung:** Alle Oberflächen werden als serverseitige Django Templates (`templates/`) mit lokal über `django-tailwind-cli` kompiliertem Tailwind CSS v4 (`assets/css/tailwind.css`) umgesetzt.
- **Begründung:** Geringe Komplexität, volle Kontrolle ohne externe Laufzeitabhängigkeiten und nahtlose Integration mit Django Forms, CSRF und Messages.
- **Konsequenzen:** Die noch vorhandene CDN-basierte Prototyp-Datei `dashboard/templates/dashboard/landing.html` widerspricht dieser Entscheidung und wird entfernt (`ADR-011`).

---

<a id="adr-010"></a>
## ADR-010: Zentrale `NewsletterProvider`-Registry mit 1:1-`MailProvider`-Bindung

- **Status:** Akzeptiert
- **Kontext:** Zukünftig könnten weitere Jobportale (LinkedIn-Newsletter, Jobware, Indeed) hinzukommen, ohne die Import-Pipeline jedes Mal umzubauen.
- **Entscheidung:** Newsletter-Anbieter werden zentral als unveränderliche `NewsletterProvider`-Objekte in `mail_import/providers/config.py` registriert. Jeder Anbieter gehört exakt einem `MailProvider` (`gmail` oder `webde`) und wird erst aktiviert, wenn Absender und gewünschter Provider anhand einer echten E-Mail bestätigt sind.
- **Begründung:** Typsichere, testbare Konfiguration ohne Wildwuchs in Parsern oder Queries.
- **Konsequenzen:** In `v0.1.0` war ausschließlich `xing` (`jobs@mail.xing.com`, `MailProvider.GMAIL`, `CareerHub/Newsletter/XING`) aktiv. Im Rahmen von `AP-13` (`v0.2.0`) wurden zusätzlich die anhand echter E-Mails verifizierten WEB.DE-Weiterleitungs-Anbieter `linkedin` (`jobalerts-noreply@linkedin.com`, `CareerHub/Newsletter/LinkedIn`), `stepstone` (`info@email.stepstone.de`, `CareerHub/Newsletter/StepStone`) und `indeed` (`no-reply@indeed.com`, `CareerHub/Newsletter/Indeed`) mit `MailProvider.WEBDE` freigeschaltet; ihre Gmail-Query nutzt ausschließlich `label:<gmail_label>` (ohne striktes äußeres `from:<sender>`). `jobware` bleibt bis zur Echtmail-Verifizierung auskommentiert.

---

<a id="adr-011"></a>
## ADR-011: Pflegegrenze Django Admin (`v0.1.0`) vs. Web-UI (`v0.2.0`) & Altlasten-Bereinigung

- **Status:** Akzeptiert (2026-12-12)
- **Kontext:** Aktuell existieren Web-UI-Bearbeitungsformulare für Dokumente und Zertifikate, jedoch noch nicht für `Application` (Zuweisung von `cv`/`cover_letter`/`notes`/`status`) oder manuelle `JobOffer`-Anlage. Zudem enthält `config/settings.py` noch Startprojekt-Defaults (`en-us`, `UTC`, hartcodierter `SECRET_KEY`, `DEBUG = True`) und das Repo ungenutzte Altlasten (`landing.html`, Root-`image.png`, 0-Byte-`db.sqlite3`).
- **Entscheidung:**
  1. Für `v0.1.0` bleibt Django Admin (`/admin/`) die offizielle Oberfläche für die Detailpflege von `Application` und manuelle `JobOffer`-Einträge. Die Web-UI-Bearbeitung inkl. Zertifikats-Zuordnung folgt in `v0.2.0` (`AP-10`–`AP-12`).
  2. Noch innerhalb von `v0.1.0` (`AP-9`) werden `config/settings.py` (`.env`-Variablen, `de-de`, `Europe/Berlin`) gehärtet und die drei Altlasten (`dashboard/templates/dashboard/landing.html`, `image.png`, `db.sqlite3`) bereinigt.
- **Begründung:** Klarer, risikoarmer Abschluss von `v0.1.0` ohne Scope-Aufblähung bei gleichzeitig sauberem, sicherem Codebase-Zustand.
- **Konsequenzen:** `AP-9` ist zwingendes Release-Kriterium für `v0.1.0`; `AP-10`–`AP-12` sind fest für `v0.2.0` eingeplant.
