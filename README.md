# Familienkalender für Home Assistant

Bringt den selbst gehosteten Familienkalender nach Home Assistant:

| Entität | Inhalt |
|---|---|
| `calendar.familienkalender_familie` | Alle Termine, Geburtstage, Feiertage und Schulferien |
| `calendar.familienkalender_<name>` | Termine einer Person (oder eines Tiers) plus gemeinsame Termine |
| `todo.familienkalender_aufgaben_<name>` | Heutige Aufgaben der Person – bei „reihum“ die Person, die heute dran ist. Abhaken wirkt sofort in der App |
| `todo.familienkalender_aufgaben_wer_zeit_hat` | Heutige Aufgaben ohne feste Person |
| `todo.familienkalender_<liste>` | Listen wie Einkauf oder Packliste – Hinzufügen, Abhaken, Umbenennen und Löschen in beide Richtungen |
| `binary_sensor.familienkalender_schulfrei_heute` | An bei Schulferien oder freiem Tag, Attribut `grund` (dazu „… morgen“, standardmäßig aus) |
| `binary_sensor.familienkalender_feiertag_heute` | An an Feiertagen, Attribut `name` (dazu „… morgen“, standardmäßig aus) |
| `binary_sensor.familienkalender_mullabfuhr_morgen` | An, wenn morgen eine Tonne abgeholt wird, Attribut `tonnen` |
| `binary_sensor.familienkalender_kinder_heute_hier_…` | Wechselmodell: an, wenn die Kinder heute im eigenen Haushalt sind |
| `sensor.familienkalender_mull_<tonne>` | Nächste Abholung der Tonne (Datum), Attribute `tage`, `morgen`, `farbe` |
| `sensor.familienkalender_essen_heute` | Geplante Mahlzeiten („Abendessen: Lasagne“), Attribut `mahlzeiten` (dazu „morgen“, standardmäßig aus) |
| `sensor.familienkalender_wechselmodell_…` | Bei wem die Kinder heute sind, Attribut `naechste_uebergabe` |
| `sensor.familienkalender_nachster_geburtstag` | Datum, Attribute `name`, `wird`, `tage`, `weitere` |
| `sensor.familienkalender_nachster_termin_<name>` | Beginn des nächsten eigenen Termins (standardmäßig aus) |
| `button.familienkalender_<tier>_gefuttert` / `_gassi` | Füttern bzw. Gassi abhaken – in der App steht „Home Assistant“ |
| `binary_sensor.familienkalender_<tier>_futtern_uberfallig` / `_gassi_uberfallig` | An, wenn eine geplante Zeit seit 30 Minuten offen ist; Attribut `offene_zeiten` |
| `button.familienkalender_<person>_<mittel>_gegeben` | Medikament als gegeben eintragen (nur, wenn beim Zugang eingeschaltet) |
| `binary_sensor.familienkalender_<person>_<mittel>_fallig` | An, wenn eine Gabe seit 30 Minuten offen ist |

Home Assistant fragt die App alle 30 Sekunden ab (Ferien, Müll, Essen,
Wechselmodell und Geburtstage alle 10 Minuten und kurz nach Mitternacht). Das
funktioniert auch, wenn Home Assistant zu Hause hinter DS-Lite oder CGNAT läuft.

Die genauen Entitäts-IDs vergibt Home Assistant aus den Namen; sie können leicht
abweichen. Standardmäßig ausgeschaltete Entitäten aktivierst du beim Gerät
„Familienkalender“.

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

Der Schlüssel darf lesen, Aufgaben und Tiere abhaken und Listen bearbeiten –
Termine und Aufgaben anlegen oder löschen geht nur in der App. Medikamente
sieht Home Assistant nur, wenn du sie in der App unter **Einstellungen → Home
Assistant** beim Zugang einschaltest. Wird der Zugang in der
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

Wecker nur an Schultagen (Werktag, keine Ferien, kein Feiertag):

```yaml
triggers:
  - trigger: time
    at: "06:30:00"
conditions:
  - condition: time
    weekday: [mon, tue, wed, thu, fri]
  - condition: state
    entity_id: binary_sensor.familienkalender_schulfrei_heute
    state: "off"
  - condition: state
    entity_id: binary_sensor.familienkalender_feiertag_heute
    state: "off"
actions:
  - action: light.turn_on
    target:
      entity_id: light.kinderzimmer
```

Am Vorabend der Müllabfuhr erinnern:

```yaml
triggers:
  - trigger: time
    at: "19:00:00"
conditions:
  - condition: state
    entity_id: binary_sensor.familienkalender_mullabfuhr_morgen
    state: "on"
actions:
  - action: notify.mobile_app_handy
    data:
      message: "Morgen: {{ state_attr('binary_sensor.familienkalender_mullabfuhr_morgen', 'tonnen') | join(', ') }} rausstellen"
```

Lampe im Flur blinkt, solange Gassi überfällig ist:

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.familienkalender_balu_gassi_uberfallig
    to: "on"
actions:
  - action: light.turn_on
    target:
      entity_id: light.flur
    data:
      flash: long
```

Taster neben dem Napf – Emma hat gefüttert:

```yaml
actions:
  - action: familienkalender.press_as
    target:
      entity_id: button.familienkalender_minka_gefuttert
    data:
      name: Emma
```
