# 📚 Dokumentation – Career Hub

> **Zentraler Dokumentations-Index**
> **Projektstand:** `v0.3.0` (`AP-1` bis `AP-13` vollständig umgesetzt, **157 Tests** bestanden)
> **Sprache:** Deutsch

Dieses Verzeichnis enthält die vollständige, verbindliche Produkt-, Architektur-, Fach- und Betriebsdokumentation für **Career Hub**. Alle Dokumente sind widerspruchsfrei aufeinander abgestimmt und spiegeln den aktuellen Stand inklusive aller `v0.2.0`-Ausbaupakete (`AP-10`–`AP-13`) sowie der aktuellen Sicherheits-Upgrades wider.

---

## 1. Dokumentenübersicht

| Dokument | Zweck & Inhalt | Zielversion | Status |
|---|---|---|---|
| [README.md](../README.md) | Projekt-Einstieg, Kurzüberblick, lokales Setup, Testkommandos & Gesamtstatus | `v0.3.0` | Aktuell |
| [docs/README.md](README.md) | Dokumentations-Index, Lesereihenfolge & Pflege-Regeln | `v0.3.0` | Verbindlich |
| [docs/requirements.md](requirements.md) | Vollständiges Pflichtenheft (PRD): Betriebsmodell, Scope-Matrix, funktionale & nicht-funktionale Anforderungen, Akzeptanzkriterien, Glossar | `v0.1.0` / `v0.2.0` | Verbindlich |
| [docs/architecture.md](architecture.md) | Systemarchitektur, Django-App-Grenzen, Datenmodell (ERD + exakte Felddefinitionen), URL-/HTTP-Verträge, Datei-/Media-Pipeline | `v0.3.0` | Verbindlich |
| [docs/adr.md](adr.md) | Architecture Decision Records (`ADR-001` bis `ADR-011`) mit Kontext, Entscheidung & Konsequenzen | `v0.3.0` | Verbindlich |
| [docs/mail-import-specification.md](mail-import-specification.md) | Technische Spezifikation der Gmail-Import-Pipeline: Label-Routing (`GMAIL` & `WEBDE`-Weiterleitungen), Multi-Job-Parser (LinkedIn, XING, StepStone, Indeed), Classifier, Orchestrierung, CLI (`--non-interactive`) & UI-Trigger | `v0.3.0` | Verbindlich |
| [docs/ui-design-specification.md](ui-design-specification.md) | UI/UX-Designsystem, Tailwind-v4-Tokens, Screen-Katalog (inkl. Bewerbungs-Bearbeitung, Zertifikats-Gruppierung & Job-CRUD), Barrierefreiheit | `v0.3.0` | Verbindlich |
| [docs/security-and-operations.md](security-and-operations.md) | Sicherheitsmodell, Secrets & Gmail OAuth 2.0, `.env`-Hardening, lokaler Windows-Betrieb inkl. Task-Scheduler-Skripte, `pip-audit`, Backup/Restore & Repo-Hygiene | `v0.3.0` | Verbindlich |
| [docs/testing-and-qa.md](testing-and-qa.md) | Teststrategie, verifizierte Test-Baseline (`157 Tests`), Testmatrix für `AP-6` bis `AP-13`, Mock-/Fixture-Regeln & DoR/DoD | `v0.3.0` | Verbindlich |
| [docs/roadmap.md](roadmap.md) | Meilensteine, detaillierte Arbeitspakete (`AP-1` bis `AP-13`), Abhängigkeitsgraph & Release-Abnahmekriterien | `v0.3.0` | Verbindlich |

---

## 2. Empfohlene Lesereihenfolge

1. **Produkt- & Scope-Verständnis:** [docs/requirements.md](requirements.md) — klärt Betriebsmodell, Funktionsumfang und bewusste Abgrenzungen.
2. **Struktur & Datenmodell:** [docs/architecture.md](architecture.md) — zeigt App-Grenzen, Datenbanktabellen, Enums und alle HTTP-Schnittstellen.
3. **Warum bestimmte Wege gewählt wurden:** [docs/adr.md](adr.md) — dokumentiert alle architektonischen Grundsatzentscheidungen (`ADR-001` bis `ADR-011`).
4. **Fachspezifikationen, Betrieb & Automatisierung:**
   - Mail-Pipeline (`AP-6` bis `AP-8`, `AP-13`): [docs/mail-import-specification.md](mail-import-specification.md)
   - UI-Designsystem & Screens (`AP-5`, `AP-8`, `AP-10`–`AP-12`): [docs/ui-design-specification.md](ui-design-specification.md)
   - Sicherheit, `.env`-Hardening & Windows-Zeitplan (`AP-9`, `AP-13`): [docs/security-and-operations.md](security-and-operations.md)
5. **Qualitätssicherung & Meilensteine:** [docs/testing-and-qa.md](testing-and-qa.md) und [docs/roadmap.md](roadmap.md).

---

## 3. Source-of-Truth- & Pflege-Regeln

- **Keine Duplikation ohne Referenz:** Fachliche Anforderungen leben in [requirements.md](requirements.md), technische Detailverträge in den jeweiligen Spezialdokumenten (`architecture.md`, `mail-import-specification.md`, `ui-design-specification.md`, `security-and-operations.md`, `testing-and-qa.md`).
- **Verbindliche Entscheidungen zuerst prüfen:** Änderungen an Scope, Datenmodell oder Schnittstellen müssen in [adr.md](adr.md) als neuer oder fortgeschriebener ADR festgehalten werden.
- **Test-Baseline aktuell halten:** Konkrete Testzahlen in [README.md](../README.md) und [docs/testing-and-qa.md](testing-and-qa.md) dürfen nur nach einem tatsächlich ausgeführten und bestandenen Testlauf geändert werden.
- **Status-Synchronität:** Bei Abschluss eines Arbeitspakets sind der Status in [docs/roadmap.md](roadmap.md), in [docs/requirements.md](requirements.md) und in [README.md](../README.md) zeitgleich zu aktualisieren.
