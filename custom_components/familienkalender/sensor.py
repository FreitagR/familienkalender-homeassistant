"""Sensoren fürs Dashboard: Müll je Tonne, Essen, Wechselmodell, nächster Geburtstag, nächster Termin je Person."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import CoParenting, DayInfo, EventEntry, Extras, WasteNext
from .coordinator import FamilienkalenderConfigEntry, FamilienkalenderCoordinator, FamilienkalenderExtrasCoordinator
from .entity import device_info

# Home Assistant begrenzt Zustände auf 255 Zeichen
MAX_STATE = 255


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FamilienkalenderConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    extras = coordinator.extras

    # Nächster Termin je Person (aus den Terminen der nächsten Tage) – standardmäßig aus
    known_people: set[str] = set()

    @callback
    def add_new_people() -> None:
        new = [p.id for p in coordinator.data.snapshot.people.values() if p.role != "PET" and p.id not in known_people]
        known_people.update(new)
        if new:
            async_add_entities(NextEvent(coordinator, entry, person_id) for person_id in new)

    add_new_people()
    entry.async_on_unload(coordinator.async_add_listener(add_new_people))

    # Ältere App ohne /api/ha/extras: nur die Termin-Sensoren
    if extras is None or extras.data is None:
        return

    async_add_entities(
        [
            Meals(extras, entry, "meals_today", "Essen heute", True, lambda x: x.today),
            Meals(extras, entry, "meals_tomorrow", "Essen morgen", False, lambda x: x.tomorrow),
            NextBirthday(extras, entry),
        ]
    )

    known_bins: set[str] = set()
    known_links: set[str] = set()

    @callback
    def add_new_extras() -> None:
        """Neue Tonnen und Wechselmodell-Verbindungen erscheinen ohne Neustart."""
        if extras.data is None:
            return
        bins = [w.key for w in extras.data.waste if w.key not in known_bins]
        known_bins.update(bins)
        links = [c.link_id for c in extras.data.coparenting if c.link_id not in known_links]
        known_links.update(links)
        if bins or links:
            async_add_entities(
                [
                    *(WasteBin(extras, entry, key) for key in bins),
                    *(CoParentingSensor(extras, entry, link_id) for link_id in links),
                ]
            )

    add_new_extras()
    entry.async_on_unload(extras.async_add_listener(add_new_extras))


class _ExtrasSensor(CoordinatorEntity[FamilienkalenderExtrasCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator: FamilienkalenderExtrasCoordinator, entry: FamilienkalenderConfigEntry, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = device_info(entry)

    @property
    def _extras(self) -> Extras | None:
        return self.coordinator.data


class WasteBin(_ExtrasSensor):
    """Nächste Abholung einer Tonne (Datum); verschwindet die Tonne aus dem Plan, wird der Sensor „nicht verfügbar“."""

    _attr_device_class = SensorDeviceClass.DATE
    _attr_icon = "mdi:trash-can"

    def __init__(self, coordinator: FamilienkalenderExtrasCoordinator, entry: FamilienkalenderConfigEntry, key: str) -> None:
        super().__init__(coordinator, entry, f"waste_{key}")
        self._key = key

    @property
    def _bin(self) -> WasteNext | None:
        return next((w for w in self._extras.waste if w.key == self._key), None) if self._extras else None

    @property
    def available(self) -> bool:
        return super().available and self._bin is not None

    @property
    def name(self) -> str:
        return f"Müll – {self._bin.title}" if self._bin else "Müll"

    @property
    def native_value(self) -> date | None:
        return date.fromisoformat(self._bin.date) if self._bin else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        b = self._bin
        if b is None or self._extras is None:
            return {}
        days = (date.fromisoformat(b.date) - date.fromisoformat(self._extras.today.date)).days
        return {"tage": days, "morgen": days == 1, "art": b.kind, "farbe": b.color}


class Meals(_ExtrasSensor):
    """Geplante Mahlzeiten eines Tages – „Mittagessen: Nudeln · Abendessen: Lasagne“."""

    _attr_icon = "mdi:silverware-fork-knife"

    def __init__(self, coordinator, entry, key: str, name: str, enabled: bool, pick_day) -> None:
        super().__init__(coordinator, entry, key)
        self._attr_name = name
        self._attr_entity_registry_enabled_default = enabled
        self._pick_day = pick_day

    @property
    def _day(self) -> DayInfo | None:
        return self._pick_day(self._extras) if self._extras else None

    @property
    def native_value(self) -> str | None:
        day = self._day
        if day is None:
            return None
        if not day.meals:
            return "Nichts geplant"
        text = " · ".join(f"{m['label']}: {m['title']}" for m in day.meals)
        return text if len(text) <= MAX_STATE else text[: MAX_STATE - 1] + "…"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        day = self._day
        return {"mahlzeiten": [{"mahlzeit": m["label"], "gericht": m["title"]} for m in day.meals] if day else []}


class CoParentingSensor(_ExtrasSensor):
    """Wechselmodell: bei wem die Kinder heute sind, dazu die nächste Übergabe."""

    _attr_icon = "mdi:home-switch-outline"

    def __init__(self, coordinator: FamilienkalenderExtrasCoordinator, entry: FamilienkalenderConfigEntry, link_id: str) -> None:
        super().__init__(coordinator, entry, f"coparenting_{link_id}")
        self._link_id = link_id

    @property
    def _link(self) -> CoParenting | None:
        return next((c for c in self._extras.coparenting if c.link_id == self._link_id), None) if self._extras else None

    @property
    def available(self) -> bool:
        return super().available and self._link is not None

    @property
    def name(self) -> str:
        link = self._link
        return f"Wechselmodell ({', '.join(link.children)})" if link and link.children else "Wechselmodell"

    @property
    def native_value(self) -> str | None:
        return self._link.current if self._link else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        link = self._link
        if link is None:
            return {}
        nxt = link.next
        return {
            "kinder": link.children,
            "zu_hause": link.home,
            "naechte_bis_uebergabe": link.nights_until,
            "naechste_uebergabe": (
                {"datum": nxt.get("date"), "uhrzeit": nxt.get("time"), "ort": nxt.get("place"), "zu": nxt.get("to")} if nxt else None
            ),
        }


class NextBirthday(_ExtrasSensor):
    """Nächster Geburtstag (Datum); Name, Alter und die beiden folgenden in den Attributen."""

    _attr_name = "Nächster Geburtstag"
    _attr_device_class = SensorDeviceClass.DATE
    _attr_icon = "mdi:cake-variant-outline"

    def __init__(self, coordinator: FamilienkalenderExtrasCoordinator, entry: FamilienkalenderConfigEntry) -> None:
        super().__init__(coordinator, entry, "next_birthday")

    @property
    def native_value(self) -> date | None:
        b = self._extras.birthdays[0] if self._extras and self._extras.birthdays else None
        return date.fromisoformat(b.date) if b else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self._extras or not self._extras.birthdays:
            return {}
        today = date.fromisoformat(self._extras.today.date)
        first, *rest = self._extras.birthdays
        return {
            "name": first.name,
            "wird": first.turns,
            "tage": (date.fromisoformat(first.date) - today).days,
            "weitere": [{"name": b.name, "datum": b.date, "wird": b.turns} for b in rest],
        }


class NextEvent(CoordinatorEntity[FamilienkalenderCoordinator], SensorEntity):
    """Beginn des nächsten Termins einer Person (7 Tage voraus) – standardmäßig deaktiviert."""

    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:calendar-clock"
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: FamilienkalenderCoordinator, entry: FamilienkalenderConfigEntry, person_id: str) -> None:
        super().__init__(coordinator)
        self._person_id = person_id
        self._attr_unique_id = f"{entry.entry_id}_next_event_{person_id}"
        self._attr_device_info = device_info(entry)

    @property
    def _person(self):
        return self.coordinator.data.snapshot.people.get(self._person_id)

    @property
    def available(self) -> bool:
        return super().available and self._person is not None

    @property
    def name(self) -> str:
        return f"Nächster Termin {self._person.name}" if self._person else "Nächster Termin"

    @staticmethod
    def _start(e: EventEntry) -> datetime | None:
        if e.all_day:
            return dt_util.start_of_local_day(date.fromisoformat(e.start))
        return dt_util.parse_datetime(e.start)

    @property
    def _next(self) -> tuple[datetime, EventEntry] | None:
        now = dt_util.now()
        candidates: list[tuple[datetime, EventEntry]] = []
        for e in self.coordinator.data.upcoming:
            # Eigene Termine (keine Feiertage/Ferien/Geburtstage anderer)
            if e.kind != "event" or self._person_id not in e.participant_ids:
                continue
            start = self._start(e)
            if start is not None and start >= now:
                candidates.append((start, e))
        return min(candidates, key=lambda c: c[0], default=None)

    @property
    def native_value(self) -> datetime | None:
        nxt = self._next
        return nxt[0] if nxt else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        nxt = self._next
        if nxt is None:
            return {}
        e = nxt[1]
        return {"titel": e.summary, "ort": e.location, "ganztaegig": e.all_day}
