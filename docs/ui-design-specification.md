# 🎨 UI/UX-Spezifikation & Design-Briefing (`docs/ui-design-specification.md`)

> **Status:** In Umsetzung (AP-5)  
> **Tech-Stack:** Django Templates + Tailwind CSS (`django-tailwind-cli`)  
> **Design-Sprache:** Modernes Dark-UI (`Slate-950` / `Slate-900` mit `Blue-600`- & `Emerald-600`-Akzenten)

---

## 1. Design-System & Tailwind-Tokens

| Element | Vorgabe / Semantik | Tailwind-Klassen |
|---|---|---|
| **App-Hintergrund (Canvas)** | Tiefdunkles Schiefergrau | `bg-slate-950 text-slate-100` |
| **Karten & Container (Surface)** | Abgesetzte Karten mit feinem Rahmen | `rounded-2xl border border-slate-800 bg-slate-900 p-5` (bzw. `p-6`) |
| **Formularfelder (Inputs/Selects)** | Dunkles Eingabefeld mit Fokus-Ring | `w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100 focus:border-blue-500 focus:outline-none` |
| **Primäre Aktion (Primary CTA)** | Blaues Button-Element | `rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-500` |
| **Sekundäre Aktion (Outline)** | Neutraler Rahmen-Button | `rounded-lg border border-slate-700 px-4 py-2.5 text-sm text-slate-300 hover:bg-slate-800` |
| **Erfolgs-/Workflow-Aktion** | Grüner CTA (Bewerbung vorbereiten) | `rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-500` |

---

## 2. Spezifizierte Oberflächen-Anpassungen (AP-5)

1. **Login-Oberfläche (`templates/registration/login.html`):**
   - Zentrierte Dark-Mode-Login-Card (`max-w-md mx-auto rounded-2xl border border-slate-800 bg-slate-900 p-8`).
   - Gestylte Eingabefelder für Benutzername und Passwort (`bg-slate-950 border-slate-700`).
   - Rote Alert-Box bei `form.errors` und vollbreiter `bg-blue-600`-Submit-Button.
2. **App-Shell & Sidebar (`templates/base.html`):**
   - Menüpunkt „Zertifikate“ als aktiver Link auf `certificates:list` mit Active-State-Highlighting (`request.resolver_match.namespace == 'certificates'`).
   - Ausblenden der geschützten Hauptnavigation in der Sidebar für nicht authentifizierte Nutzer (`request.user.is_authenticated`).
3. **Dashboard (`dashboard/views.py` & `templates/dashboard/index.html`):**
   - `certificate_count` liest `Certificate.objects.count()` aus.
   - KPI-Karte „Zertifikate“ enthält bei vorhandenen Zertifikaten den Link `Zertifikate anzeigen →` (`certificates:list`).
4. **Stellenangebote-Liste (`templates/jobs/job_list.html`):**
   - `<h2>` enthält ausschließlich den verlinkten Stellentitel.
   - Rechtsbündige Aktionsgruppe mit `Details` (Sekundär-Button) und `Stellenanzeige` (Primär-Button).
   - Anzeige eines Quellen-Badges für `job.source` (falls gesetzt) und Korrektur des schließenden `</div>` vor `{% endblock %}`.
5. **Bewerbungsübersicht (`templates/applications/application_list.html`):**
   - Verlinkung von Lebenslauf und Anschreiben über den authentifizierten Download-View `documents:download`.
