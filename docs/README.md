# 📚 Dokumentation – Career Hub

> **Zentraler Dokumentations-Index**
> **Projektstand:** `v0.1.0` (Entwicklung, Basis-Commit `052faed`)
> **Sprache:** Deutsch

Dieses Verzeichnis enthält die vollständige, verbindliche Produkt-, Architektur-, Fach- und Betriebsdokumentation für **Career Hub**. Alle Dokumente sind widerspruchsfrei aufeinander abgestimmt, sodass für die Fertigstellung von `v0.1.0` und die Weiterentwicklung in `v0.2.0` keine offenen Fragen bestehen.

---

## 1. Dokumentenübersicht

| Dokument | Zweck & Inhalt | Zielversion | Status |
|---|---|---|---|
| [README.md](../README.md) | Projekt-Einstieg, Kurzüberblick, lokales Setup, Testkommandos & Gesamtstatus | `v0.1.0` | Aktuell |
| [docs/README.md](README.md) | Dokumentations-Index, Lesereihenfolge & Pflege-Regeln | `v0.1.0` | Verbindlich |
| [docs/requirements.md](requirements.md) | Vollständiges Pflichtenheft (PRD): Betriebsmodell, Scope-Matrix, funktionale & nicht-funktionale Anforderungen, Akzeptanzkriterien, Glossar | `v0.1.0` / `v0.2.0` | Verbindlich |
| [docs/architecture.md](architecture.md) | Systemarchitektur, Django-App-Grenzen, Datenmodell (ERD + exakte Felddefinitionen), URL-/HTTP-Verträge, Datei-/Media-Pipeline | `v0.1.0` / `v0.2.0` | Verbindlich |
| [docs/adr.md](adr.md) | Architecture Decision Records (`ADR-001` bis `ADR-011`) mit Kontext, Entscheidung & Konsequenzen | `v0.1.0` / `v0.2.0` | Verbindlich |
| [docs/mail-import-specification.md](mail-import-specification.md) | Technische Spezifikation der Gmail-Import-Pipeline (Phasen 4.5–4.7): Label-Routing, LinkedIn-/XING-Parser, Classifier, Orchestrierung, CLI & UI-Trigger | `v0.1.0` | Verbindlich |
| [docs/ui-design-specification.md](ui-design-specification.md) | UI/UX-Designsystem, Tailwind-v4-Tokens, Screen-Spezifikationen (Ist, `v0.1`-Import-Button, `v0.2`-Ausblick), Barrierefreiheit & Template-Altlasten | `v0.1.0` / `v0.2.0` | Verbindlich |
| [docs/security-and-operations.md](security-and-operations.md) | Sicherheitsmodell, Secrets & Gmail OAuth 2.0, `.env`-Hardening, lokaler Windows-Betrieb, Backup/Restore & Repo-Hygiene | `v0.1.0` | Verbindlich |
| [docs/testing-and-qa.md](testing-and-qa.md) | Teststrategie, verifizierte Test-Baseline (`75 Tests`), Pflicht-Testmatrix für `AP-6` bis `AP-9`, Mock-/Fixture-Regeln & DoR/DoD | `v0.1.0` | Verbindlich |
| [docs/roadmap.md](roadmap.md) | Meilensteine, detaillierte Arbeitspakete (`AP-6` bis `AP-13`), Abhängigkeitsgraph & Release-Abnahmekriterien für `v0.1.0` | `v0.1.0` / `v0.2.0` | Verbindlich |

---

## 2. Empfohlene Lesereihenfolge

1. **Produkt- & Scope-Verständnis:** [docs/requirements.md](requirements.md) — klärt *was* bis `v0.1.0` bzw. `v0.2.0` gebaut wird und *was* bewusst ausgeschlossen ist.
2. **Struktur & Datenmodell:** [docs/architecture.md](architecture.md) — zeigt App-Grenzen, Datenbanktabellen, Enums und HTTP-Schnittstellen.
3. **Warum bestimmte Wege gewählt wurden:** [docs/adr.md](adr.md) — dokumentiert alle architektonischen Grundsatzentscheidungen (`ADR-001` bis `ADR-011`).
4. **Umsetzung offener `v0.1.0`-Pakete:**
   - Mail-Pipeline (`AP-6` bis `AP-8`): [docs/mail-import-specification.md](mail-import-specification.md)
   - UI-Import-Button & Design-Konventionen: [docs/ui-design-specification.md](ui-design-specification.md)
   - Settings-Hardening & Bereinigung (`AP-9`): [docs/security-and-operations.md](security-and-operations.md)
5. **Qualitätssicherung & Reihenfolge:** [docs/testing-and-qa.md](testing-and-qa.md) und [docs/roadmap.md](roadmap.md).

---

## 3. Source-of-Truth- & Pflege-Regeln

- **Keine Duplikation ohne Referenz:** Fachliche Anforderungen leben in [requirements.md](requirements.md), technische Detailverträge in den jeweiligen Spezialdokumenten (`architecture.md`, `mail-import-specification.md`, `ui-design-specification.md`, `security-and-operations.md`, `testing-and-qa.md`).
- **Verbindliche Entscheidungen zuerst prüfen:** Änderungen an Scope, Datenmodell oder Schnittstellen müssen in [adr.md](adr.md) als neuer oder ersetzender ADR festgehalten werden.
- **Test-Baseline aktuell halten:** Konkrete Testzahlen in [README.md](../README.md) und [docs/testing-and-qa.md](testing-and-qa.md) dürfen nur nach einem tatsächlich ausgeführten und bestandenen Testlauf erhöht werden.
- **Status-Synchronität:** Bei Abschluss eines Arbeitspakets (`AP-6` bis `AP-13`) sind der Status in [docs/roadmap.md](roadmap.md), in [docs/requirements.md](requirements.md) und in [README.md](../README.md) zeitgleich zu aktualisieren.
