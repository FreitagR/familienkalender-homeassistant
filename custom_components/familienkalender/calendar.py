"""Termine des Familienkalenders als Kalender: „Familie“ mit allem, dazu einer je Person."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import EventEntry
from .const import MAX_RANGE_DAYS
from .coordinator import FamilienkalenderConfigEntry, FamilienkalenderCoordinator
from .entity import device_info

# Nur im Kalender „Familie“ – in den Personenkalendern wären sie Rauschen
BACKGROUND_KINDS = {"holiday", "school-holiday"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FamilienkalenderConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities([FamilienkalenderCalendar(coordinator, entry, None)])
    known: set[str] = set()

    @callback
    def add_new_people() -> None:
        """Neue Profile bekommen ohne Neustart ihren Kalender."""
        new = [person_id for person_id in coordinator.data.snapshot.people if person_id not in known]
        known.update(new)
        if new:
            async_add_entities(FamilienkalenderCalendar(coordinator, entry, person_id) for person_id in new)

    add_new_people()
    entry.async_on_unload(coordinator.async_add_listener(add_new_people))


def _to_calendar_event(e: EventEntry) -> CalendarEvent:
    if e.all_day:
        # Home Assistant erwartet das Ende ganztägiger Termine exklusiv
        start: date | datetime = date.fromisoformat(e.start)
        end: date | datetime = date.fromisoformat(e.end) + timedelta(days=1)
    else:
        start = dt_util.parse_datetime(e.start) or dt_util.now()
        end = dt_util.parse_datetime(e.end) or start
    return CalendarEvent(start=start, end=end, summary=e.summary, description=e.description, location=e.location, uid=e.uid)


class FamilienkalenderCalendar(CoordinatorEntity[FamilienkalenderCoordinator], CalendarEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator: FamilienkalenderCoordinator, entry: FamilienkalenderConfigEntry, person_id: str | None) -> None:
        super().__init__(coordinator)
        self._person_id = person_id
        self._last_name: str | None = None
        self._attr_unique_id = f"{entry.entry_id}_calendar_{person_id or 'family'}"
        self._attr_device_info = device_info(entry)
        if person_id is None:
            self._attr_name = "Familie"
            self._attr_icon = "mdi:calendar-heart"

    @property
    def _person(self):
        return self.coordinator.data.snapshot.people.get(self._person_id) if self._person_id else None

    @property
    def available(self) -> bool:
        # In der App gelöschte Profile werden hier „nicht verfügbar“
        return super().available and (self._person_id is None or self._person is not None)

    @property
    def name(self) -> str | None:
        if self._person_id is None:
            return "Familie"
        # Gelöschte Profile behalten ihren letzten Namen (statt nur „Familienkalender“)
        if self._person:
            self._last_name = self._person.name
        return self._last_name

    @property
    def icon(self) -> str | None:
        if self._person and self._person.role == "PET":
            return "mdi:paw"
        return "mdi:calendar-heart" if self._person_id is None else "mdi:calendar-account"

    def _includes(self, e: EventEntry) -> bool:
        if self._person_id is None:
            return True
        if e.kind in BACKGROUND_KINDS:
            return False
        # Eigene Termine und gemeinsame ohne Teilnehmer
        return self._person_id in e.participant_ids or not e.participant_ids

    @property
    def event(self) -> CalendarEvent | None:
        """Laufender oder nächster Termin – Grundlage für Kalender-Auslöser."""
        now = dt_util.now()
        upcoming = [
            ev
            for ev in (_to_calendar_event(e) for e in self.coordinator.data.upcoming if self._includes(e))
            if ev.end_datetime_local > now
        ]
        return min(upcoming, key=lambda ev: ev.start_datetime_local, default=None)

    async def async_get_events(self, hass: HomeAssistant, start_date: datetime, end_date: datetime) -> list[CalendarEvent]:
        first = dt_util.as_local(start_date).date()
        last = dt_util.as_local(end_date).date()
        entries: list[EventEntry] = []
        # Die App liefert höchstens 120 Tage pro Abfrage
        while first <= last:
            chunk_end = min(last, first + timedelta(days=MAX_RANGE_DAYS - 1))
            entries.extend(await self.coordinator.api.events(first, chunk_end))
            first = chunk_end + timedelta(days=1)

        seen: set[str] = set()
        events: list[CalendarEvent] = []
        for e in entries:
            if e.uid in seen or not self._includes(e):
                continue
            seen.add(e.uid)
            ev = _to_calendar_event(e)
            if ev.end_datetime_local > start_date and ev.start_datetime_local < end_date:
                events.append(ev)
        return sorted(events, key=lambda ev: ev.start_datetime_local)
