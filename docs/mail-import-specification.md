# 📬 Technische Spezifikation: Mail-Import-Pipeline (Phase 4.5 – 4.7)

> **Status:** Bereit für Entwicklung (Definition of Ready erfüllt)  
> **Zielversion:** `v0.1.0`  
> **Betroffene App:** `mail_import` (Integration mit `jobs.models.JobOffer`)

---

## 1. Zielsetzung & Kontext

Career Hub importiert Stellenangebote automatisiert aus einem Gmail-Postfach (Read-Only OAuth) in die lokale PostgreSQL-Datenbank (`JobOffer`). Für `v0.1.0` werden genau zwei Eingangswege unterstützt:

1. **Direkte XING-Jobnewsletter in Gmail** unter dem Label `CareerHub/Newsletter/XING` (Absender `jobs@mail.xing.com`).
2. **Manuell von WEB.DE weitergeleitete Stellenmails & Job-Digests** unter dem Label `CareerHub/Jobs` (insbesondere weitergeleitete LinkedIn-Jobbenachrichtigungen sowie klassische Einzelstellen-Mails).

---

## 2. Systemarchitektur & Datenfluss

```mermaid
flowchart TD
    G["Gmail API (read-only)"] --> R1["Route 1: CareerHub/Jobs (MailType.JOB)"]
    G --> R2["Route 2: CareerHub/Newsletter/XING (MailType.NEWSLETTER)"]

    R1 --> M1["Metadaten-Analyse: Ursprungs-Postfach (web.de vs. googlemail.com) & Portal-Erkennung"]
    R2 --> M2["Metadaten-Analyse: source = xing, source_mailbox = googlemail.com"]

    M1 -->|"LinkedIn-Digest erkannt"| LP["LinkedIn Multi-Job-Parser (1 Mail = N Jobs)"]
    M1 -->|"Klassische Einzelmail"| GP["Generic Mail Parser (1 Mail = 1 Job)"]
    M2 --> XP["XING Newsletter Parser (1 Mail = N Jobs)"]

    LP --> ID["URL-Kanonisierung & Deterministische source_message_id"]
    GP --> ID
    XP --> ID

    ID --> CL["Keyword-Classifier (JobCategory)"]
    CL --> IM["Duplikatsicherer Importer (get_or_create via source_message_id)"]
    IM --> DB[("PostgreSQL: JobOffer")]
```

---

## 3. Übergreifende Design-Entscheidungen (ADR-Zusammenfassung)

| Nr. | Thema | Entscheidung | Begründung |
|---|---|---|---|
| **D1** | **Duplikatschutz (`source_message_id`) bei Multi-Job-Mails** | **Nachrichtenübergreifend pro Stelle eindeutig** über kanonische Portal-Job-ID (z. B. `linkedin:<job_id>`, `xing:<job_id_oder_hash>`), Fallback `<normalized_message_id>#<index>` ($\le 255$ Zeichen). | Verhindert sowohl Duplikate beim erneuten Einlesen derselben Mail als auch doppelte Einträge, wenn XING oder LinkedIn dieselbe Stelle an Folgetagen erneut empfehlen. |
| **D2** | **Weitergeleitete Portal-Mails in `CareerHub/Jobs`** | **Multi-Job-Extraktion (alle enthaltenen Stellen)** statt nur Betreff-Stelle. | Weitergeleitete LinkedIn-Mails (selbst mit Einzelstellen-Betreff wie `Wg: Firma stellt ein: ...`) enthalten im Body einen vollständigen Digest mit bis zu 6 relevanten Stellen. |
| **D3** | **Belegung von `source` und `source_mailbox`** | `source_mailbox` speichert das **ursprüngliche Postfach** (`dominik.fluechter@web.de` bei Weiterleitung von WEB.DE, sonst die Gmail-Empfängeradresse). `source` speichert das **erkannte Portal** (`xing`, `linkedin`, Fallback `email`). | Macht den bestehenden UI-Filter „Postfach“ in `/jobs/` für `web.de` vs. `googlemail.com` nutzbar und zeigt das Herkunftsportal in der Detailansicht an. |
| **D4** | **Auslöser der Automatisierung (`v0.1.0`)** | **Orchestrierungs-Service + Django Management Command (`import_gmail_jobs`)**, fehlertolerante Batch-Verarbeitung ohne UI-Template-Änderungen. | Schlanker, automatisierbarer und isoliert testbarer Backend-Abschluss für Phase 4.7. |

---

## 4. Phase 4.5 – Gmail Label Routing & Herkunfts-Metadaten

- **Standard-Label für Einzelstellen / Weiterleitungen:** `CareerHub/Jobs` (`label:CareerHub/Jobs`, `MailType.JOB`)
- **Newsletter-Routen:** Über aktive `NewsletterProvider` (`CareerHub/Newsletter/XING`, Query: `label:CareerHub/Newsletter/XING from:jobs@mail.xing.com`, `MailType.NEWSLETTER`)
- **`source_mailbox`:** `@web.de`-Adresse bei Weiterleitung von WEB.DE, sonst Gmail-Empfängeradresse aus `Delivered-To` / `To` (Fallback: `mailbox`-Argument).
- **`source`:** `"xing"`, `"linkedin"` oder `"email"`.

---

## 5. Phase 4.6 – Multi-Job- & Newsletter-Parser (XING & LinkedIn)

- **LinkedIn:** Extraktion aller `/jobs/view/<id>`- bzw. `/comm/jobs/view/<id>`-Stellenblöcke inkl. `Unternehmen · Standort`, kanonische URL `https://www.linkedin.com/jobs/view/<id>/`, `source_message_id = "linkedin:<id>"`.
- **XING:** Zweistufige Extraktion (HTML & Text) für `xing.com/jobs/...`-Stellen, kanonische URL ohne Tracking-Parameter, `source_message_id = "xing:<slug_oder_hash>"` ($\le 255$ Zeichen).
- **Classifier:** Ergänzung von `"testmanager"` und `"test manager"` in `JobCategory.SOFTWARE_TESTER`.
- **Einzelmail-Fallback:** Bereinigung von `Wg:` / `Fwd:` (inkl. `\u00a0`) sowie `<Unternehmen> stellt ein: <Jobtitel>`.

---

## 6. Phase 4.7 – Gmail → `JobOffer` Automatisierung (Service & CLI)

- **Batch-Import-Service:** Fehlertoleranter Abruf und Import über `CareerHub/Jobs` und aktive Gmail-`NewsletterProvider` mit `GmailImportSummary` (`processed_messages`, `extracted_jobs`, `created_jobs`, `skipped_duplicates`, `failed_messages`).
- **Management Command:** `uv run python manage.py import_gmail_jobs` mit `--max-results`, `--provider` und `--jobs-only`.
