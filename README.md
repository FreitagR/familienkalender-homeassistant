# Familienkalender für Home Assistant

Bringt den selbst gehosteten Familienkalender nach Home Assistant:

| Entität | Inhalt |
|---|---|
| `calendar.familienkalender_familie` | Alle Termine, Geburtstage, Feiertage und Schulferien |
| `calendar.familienkalender_<name>` | Termine einer Person (oder eines Tiers) plus gemeinsame Termine |
| `todo.familienkalender_aufgaben_<name>` | Heutige Aufgaben der Person – bei „reihum“ die Person, die heute dran ist. Abhaken wirkt sofort in der App |
| `todo.familienkalender_aufgaben_wer_zeit_hat` | Heutige Aufgaben ohne feste Person |
| `todo.familienkalender_<liste>` | Listen wie Einkauf oder Packliste – Hinzufügen, Abhaken, Umbenennen und Löschen in beide Richtungen |

Home Assistant fragt die App alle 30 Sekunden ab. Das funktioniert auch, wenn
Home Assistant zu Hause hinter DS-Lite oder CGNAT läuft.

## Installation über den Marketplace (ab Home Assistant 2026.11)

1. In Home Assistant **Einstellungen → Marketplace** öffnen und ein Repository
   per Link hinzufügen: `https://github.com/FreitagR/familienkalender-homeassistant`.
   Beim ersten Mal fragt Home Assistant nach der Verbindung mit GitHub (Code
   anzeigen, auf GitHub bestätigen).
2. **Familienkalender** installieren und Home Assistant neu starten.

Updates erscheinen danach im Marketplace.

**Ältere Home-Assistant-Versionen mit HACS:** In HACS oben rechts
**⋮ → Benutzerdefinierte Repositories** die Adresse oben mit Typ
**Integration** hinzufügen, **Familienkalender** herunterladen und neu starten.

**Ohne Marketplace und HACS:** Auf GitHub **Code → Download ZIP**, den Ordner
`custom_components/familienkalender` nach `config/custom_components` kopieren
und Home Assistant neu starten. Updates spielst du dann selbst ein.

## Einrichtung

1. In der Familienkalender-App unter **Einstellungen → Home Assistant** einen
   Zugang erstellen und den Schlüssel kopieren (er wird nur einmal angezeigt).
2. In Home Assistant **Einstellungen → Geräte & Dienste → Integration
   hinzufügen → Familienkalender**.
3. Adresse der App (z. B. `https://familienkalender.app`) und den Schlüssel
   eintragen.

Der Schlüssel darf nur lesen, Aufgaben abhaken und Listen bearbeiten – Termine
und Aufgaben anlegen oder löschen geht nur in der App. Wird der Zugang in der
App widerrufen, fragt Home Assistant nach einem neuen Schlüssel.

## Beispiele

Erinnerung eine Stunde vor jedem Termin von Mia:

```yaml
triggers:
  - trigger: calendar
    event: start
    entity_id: calendar.familienkalender_mia
    offset: "-1:00:00"
actions:
  - action: notify.mobile_app_handy
    data:
      message: "In einer Stunde: {{ trigger.calendar_event.summary }}"
```

Abends erinnern, wenn das Gassigehen noch offen ist:

```yaml
triggers:
  - trigger: time
    at: "19:00:00"
conditions:
  - condition: template
    value_template: "{{ states('todo.familienkalender_aufgaben_mia') | int(0) > 0 }}"
actions:
  - action: notify.mobile_app_handy
    data:
      message: "Mia hat heute noch offene Aufgaben."
```
