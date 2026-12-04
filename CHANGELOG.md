# Änderungen

## 1.4.0

- Ereignisse für Automationen: „Aufgabe erledigt“, „Tiere versorgt“, „Einkaufsliste“ – mit Person, Titel und wer es eingetragen hat.
- „Ankunft“ (angekommen / unterwegs, mit Ort) und „Medikament gegeben“ – nur, wenn in der App beim Zugang eingeschaltet.
- Braucht eine aktuelle App (familienkalender.app ist aktuell).

## 1.3.1

- Neue Beschreibung mit Bildern – auch im Marketplace auf dem Handy gut lesbar.

## 1.3.0

- Knöpfe je Tier: „<Tier> gefüttert“ und „<Tier> Gassi“ – hakt die fällige Zeit ab; in der App steht „Home Assistant“.
- Schalter „<Tier> Füttern überfällig“ / „Gassi überfällig“: an, wenn eine geplante Zeit seit 30 Minuten offen ist.
- Medikamente (nur, wenn in der App beim Zugang eingeschaltet): Knopf „<Person> <Mittel> gegeben“ und Schalter „… fällig“.
- Neue Aktion „Im Namen von drücken“ (`familienkalender.press_as`): trägt z. B. „Emma (Home Assistant)“ ein.
- „Essen heute“ zeigt „Nichts geplant“ statt „Unbekannt“; Kalender gelöschter Profile behalten ihren Namen.

## 1.2.0

- Neue Schalter für Automationen: „Schulfrei heute“, „Feiertag heute“, „Müllabfuhr morgen“ und je Wechselmodell „Kinder heute hier“ (dazu „… morgen“, standardmäßig aus).
- Neue Sensoren: nächste Abholung je Tonne, „Essen heute“ (und morgen), Wechselmodell „bei wem heute“ mit nächster Übergabe, nächster Geburtstag, nächster Termin je Person (standardmäßig aus).
- Eigenes Logo – erscheint in Home Assistant ab 2026.3 bei der Integration, auch im Dunkelmodus.
- Versionen erscheinen im Marketplace als Nummer statt als Commit-Kennung.
- Braucht für die neuen Sensoren eine aktuelle App (familienkalender.app ist aktuell).

## 1.1.1

- Anleitung für den Marketplace von Home Assistant (ab 2026.11); HACS und manuelle Installation für ältere Versionen.

## 1.1.0

- Kalender je Person, Aufgaben des Tages zum Abhaken und Listen in beide Richtungen.
