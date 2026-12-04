<p align="center">
  <img src="https://raw.githubusercontent.com/FreitagR/familienkalender-homeassistant/main/custom_components/familienkalender/brand/icon.png" alt="" width="96">
</p>

<h1 align="center">Familienkalender für Home Assistant</h1>

<p align="center">
  Termine, Aufgaben, Listen, Tiere und der Familienalltag aus
  <a href="https://familienkalender.app">Familienkalender.app</a> – direkt in Home Assistant.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Home%20Assistant-ab%202025.2-41BDF5?logo=homeassistant&logoColor=white" alt="Home Assistant ab 2025.2">
  <img src="https://img.shields.io/badge/Marketplace-eigenes%20Repository-A84C31" alt="Marketplace: eigenes Repository">
</p>

## Was du bekommst

- 📅 **Kalender** – einer für die ganze Familie, einer je Person
- ✅ **Aufgaben des Tages** – je Person zum Abhaken
- 🛒 **Listen** – Einkauf, Packliste … in beide Richtungen, auch per Sprache
- 🏫 **Schulfrei & Feiertag** – heute und morgen, für Wecker und Heizung
- 🗑️ **Müllabfuhr** – nächste Abholung je Tonne, „morgen“ für die Erinnerung
- 🍽️ **Essen** – was heute auf dem Plan steht
- 🏠 **Wechselmodell** – bei wem die Kinder heute sind
- 🎂 **Geburtstage** – der nächste mit Alter
- 🐾 **Tiere** – Knöpfe „gefüttert“ und „Gassi“, Schalter „überfällig“
- 💊 **Medikamente** – „gegeben“ und „fällig“, nur wenn du es freigibst
- ⚡ **Ereignisse** – „Aufgabe erledigt“, „angekommen“, „Tier versorgt“ … lösen Automationen aus

## So sieht es aus

<img src="https://raw.githubusercontent.com/FreitagR/familienkalender-homeassistant/main/images/tiere.png" alt="Tierkarte in der App: Gassi um 07:30 von „Emma (Home Assistant)“ erledigt" width="100%">

*Knopf in Home Assistant gedrückt – in der App steht „Home Assistant“ oder der mitgegebene Name.*

<img src="https://raw.githubusercontent.com/FreitagR/familienkalender-homeassistant/main/images/einstellungen.png" alt="Einstellungen der App: Zugang für Home Assistant mit Schalter Medikamente" width="100%">

*Zugänge verwaltest du in der App unter Einstellungen → Home Assistant – Medikamente je Zugang ein- oder ausschalten.*

<img src="https://raw.githubusercontent.com/FreitagR/familienkalender-homeassistant/main/images/verbinden.png" alt="Dialog „Home Assistant verbinden“ mit Repository, Adresse und Zugangsschlüssel" width="420">

*Beim Anlegen zeigt die App alles, was du für die Einrichtung brauchst.*

## Installation

Ab Home Assistant 2026.11 über den eingebauten **Marketplace**:

1. **Einstellungen → Marketplace** öffnen und ein Repository per Link hinzufügen: \
   `https://github.com/FreitagR/familienkalender-homeassistant`
   Beim ersten Mal fragt Home Assistant nach der Verbindung mit GitHub – Code anzeigen, auf GitHub bestätigen.
2. **Familienkalender** installieren.
3. Home Assistant **neu starten**.

Updates erscheinen danach im Marketplace.

<details>
<summary><b>Ältere Home-Assistant-Versionen (HACS)</b></summary>

In HACS oben rechts **⋮ → Benutzerdefinierte Repositories** die Adresse oben mit Typ **Integration** hinzufügen, **Familienkalender** herunterladen und neu starten.

</details>

<details>
<summary><b>Ohne Marketplace und HACS</b></summary>

Auf GitHub **Code → Download ZIP**, den Ordner `custom_components/familienkalender` nach `config/custom_components` kopieren und Home Assistant neu starten. Updates spielst du dann selbst ein.

</details>

## Einrichtung

1. In der App unter **Einstellungen → Home Assistant** auf **Zugang für Home Assistant** tippen und den Schlüssel kopieren – er wird nur einmal angezeigt.
2. In Home Assistant **Einstellungen → Geräte & Dienste → Integration hinzufügen → Familienkalender**.
3. Adresse der App (`https://familienkalender.app`) und den Schlüssel eintragen.

Medikamente und Ankünfte sieht Home Assistant nur, wenn du beim Zugang in der App die Schalter **Medikamente** bzw. **Ankünfte** einschaltest.

## Entitäten

Alle Entitäten hängen am Gerät **Familienkalender**. Die IDs beginnen mit
`…familienkalender_` – Home Assistant bildet sie aus den Namen, sie können also leicht abweichen.
Mit *(aus)* markierte sind angelegt, aber standardmäßig ausgeschaltet; du aktivierst sie beim Gerät.

### Kalender & Aufgaben

- **Familie** – alle Termine, Geburtstage, Feiertage und Schulferien \
  `calendar…_familie`
- ***Name*** – Termine einer Person (oder eines Tiers) plus gemeinsame \
  `calendar…_<name>`
- **Aufgaben *Name*** – heutige Aufgaben; bei „reihum“ die Person, die dran ist \
  `todo…_aufgaben_<name>`
- **Aufgaben – wer Zeit hat** – heutige Aufgaben ohne feste Person \
  `todo…_aufgaben_wer_zeit_hat`
- **Nächster Termin *Name*** *(aus)* – Beginn des nächsten eigenen Termins \
  `sensor…_nachster_termin_<name>`

### Listen

- ***Liste*** – Einkauf, Packliste … Hinzufügen, Abhaken, Umbenennen und Löschen in beide Richtungen \
  `todo…_<liste>`

### Alltag

- **Schulfrei heute** – an bei Schulferien oder freiem Tag; Attribut `grund` \
  `binary_sensor…_schulfrei_heute` · dazu **… morgen** *(aus)*
- **Feiertag heute** – Attribut `name` \
  `binary_sensor…_feiertag_heute` · dazu **… morgen** *(aus)*
- **Müllabfuhr morgen** – an, wenn morgen eine Tonne kommt; Attribut `tonnen` \
  `binary_sensor…_mullabfuhr_morgen`
- **Müll – *Tonne*** – Datum der nächsten Abholung; Attribute `tage`, `morgen`, `farbe` \
  `sensor…_mull_<tonne>`
- **Essen heute** – „Abendessen: Lasagne“ oder „Nichts geplant“; Attribut `mahlzeiten` \
  `sensor…_essen_heute` · dazu **Essen morgen** *(aus)*
- **Wechselmodell (*Kinder*)** – bei wem die Kinder heute sind; Attribut `naechste_uebergabe` \
  `sensor…_wechselmodell_…`
- **Kinder heute hier (*Kinder*)** – an, wenn die Kinder heute bei euch sind \
  `binary_sensor…_kinder_heute_hier_…`
- **Nächster Geburtstag** – Datum; Attribute `name`, `wird`, `tage`, `weitere` \
  `sensor…_nachster_geburtstag`

### Tiere

- ***Tier* gefüttert** / ***Tier* Gassi** – Knopf; hakt die fällige Zeit ab \
  `button…_<tier>_gefuttert` · `button…_<tier>_gassi`
- ***Tier* Füttern überfällig** / **Gassi überfällig** – an, wenn eine geplante Zeit seit 30 Minuten offen ist; Attribut `offene_zeiten` \
  `binary_sensor…_<tier>_futtern_uberfallig`

### Medikamente *(nur mit Freigabe)*

- ***Person Mittel* gegeben** – Knopf; trägt die fällige Gabe ein (bei Bedarf: jetzt) \
  `button…_<person>_<mittel>_gegeben`
- ***Person Mittel* fällig** – an, wenn eine Gabe seit 30 Minuten offen ist \
  `binary_sensor…_<person>_<mittel>_fallig`

### Ereignisse

Ereignis-Entitäten lösen aus, sobald in der App etwas passiert (Abgleich alle 30 Sekunden).
Typ und Daten stehen im Ereignis – im Automations-Editor als Auslöser wählbar.

- **Aufgabe erledigt** – Typ `erledigt`; Daten `person`, `aufgabe` \
  `event…_aufgabe_erledigt`
- **Ankunft** *(nur mit Freigabe „Ankünfte“)* – Typ `angekommen` oder `unterwegs`; Daten `person`, `ort`, `erwartet` \
  `event…_ankunft`
- **Tiere versorgt** – Typ `gefuettert` oder `gassi`; Daten `tier`, `von` \
  `event…_tiere_versorgt`
- **Medikament gegeben** *(nur mit Freigabe)* – Typ `gegeben`; Daten `person`, `mittel`, `von` \
  `event…_medikament_gegeben`
- **Einkaufsliste** – Typ `hinzugefuegt`; Daten `eintrag`, `liste`, `von` \
  `event…_einkaufsliste`

## Aktion „Im Namen von drücken“

Mit `familienkalender.press_as` drückst du einen Knopf und gibst einen Namen mit.
In der App steht dann zum Beispiel **„Emma (Home Assistant)“** statt nur „Home Assistant“ –
praktisch für Taster oder NFC-Tags, die einer Person gehören.

## Beispiele

<details>
<summary><b>Wecker nur an Schultagen</b></summary>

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

</details>

<details>
<summary><b>Am Vorabend an die Tonne erinnern</b></summary>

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
      message: >-
        Morgen: {{ state_attr('binary_sensor.familienkalender_mullabfuhr_morgen',
        'tonnen') | join(', ') }} rausstellen
```

</details>

<details>
<summary><b>Lampe blinkt, solange Gassi überfällig ist</b></summary>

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

</details>

<details>
<summary><b>Taster am Napf – Emma hat gefüttert</b></summary>

```yaml
actions:
  - action: familienkalender.press_as
    target:
      entity_id: button.familienkalender_minka_gefuttert
    data:
      name: Emma
```

</details>

<details>
<summary><b>Licht an, wenn jemand zuhause ankommt</b></summary>

```yaml
triggers:
  - trigger: state
    entity_id: event.familienkalender_ankunft
conditions:
  - condition: template
    value_template: >-
      {{ trigger.to_state.attributes.event_type == 'angekommen'
         and trigger.to_state.attributes.ort == 'Zuhause' }}
actions:
  - action: light.turn_on
    target:
      entity_id: light.flur
```

</details>

<details>
<summary><b>Ansage, wenn eine Aufgabe erledigt ist</b></summary>

```yaml
triggers:
  - trigger: state
    entity_id: event.familienkalender_aufgabe_erledigt
actions:
  - action: tts.speak
    target:
      entity_id: tts.home_assistant_cloud
    data:
      media_player_entity_id: media_player.kueche
      message: >-
        Super, {{ trigger.to_state.attributes.person }}!
        {{ trigger.to_state.attributes.aufgabe }} ist erledigt.
```

</details>

<details>
<summary><b>Eine Stunde vor jedem Termin von Mia erinnern</b></summary>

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

</details>

<details>
<summary><b>Abends an offene Aufgaben erinnern</b></summary>

```yaml
triggers:
  - trigger: time
    at: "19:00:00"
conditions:
  - condition: template
    value_template: >-
      {{ states('todo.familienkalender_aufgaben_mia') | int(0) > 0 }}
actions:
  - action: notify.mobile_app_handy
    data:
      message: "Mia hat heute noch offene Aufgaben."
```

</details>

## Datenschutz & Rechte

- Der Zugangsschlüssel darf **lesen**, **Aufgaben, Listen und Tiere abhaken** und **Listen bearbeiten**.
  Termine und Aufgaben anlegen oder löschen geht nur in der App.
- **Medikamente** sind Gesundheitsdaten, **Ankünfte** verraten, wer wo ist: Home Assistant sieht beides nur, wenn du es je Zugang freigibst.
- Was Home Assistant einträgt, steht in der App als **„Home Assistant“** – nachvollziehbar für alle.
- Home Assistant fragt die App alle **30 Sekunden** ab, Ferien, Müll, Essen und Geburtstage alle **10 Minuten**.
  Das funktioniert auch hinter DS-Lite oder CGNAT.
- Zugang in der App widerrufen – dann fragt Home Assistant nach einem neuen Schlüssel.

## Fragen & Probleme

- Fehler oder Wünsche: [Issue anlegen](https://github.com/FreitagR/familienkalender-homeassistant/issues)
- Anleitung zur App: [familienkalender.app/hilfe](https://familienkalender.app/hilfe)
- Was sich geändert hat: [CHANGELOG.md](CHANGELOG.md)
