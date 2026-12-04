"""Ereignisse für Automationen: Aufgabe erledigt, Ankunft, Tiere versorgt, Medikament gegeben, Einkaufsliste."""

from __future__ import annotations

from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import Activity
from .coordinator import FamilienkalenderConfigEntry, FamilienkalenderCoordinator
from .entity import device_info

# Bereich → (Name, Symbol, Ereignistypen, nötige Freigabe in der App oder None)
AREAS: dict[str, tuple[str, str, list[str], str | None]] = {
    "task": ("Aufgabe erledigt", "mdi:check-circle-outline", ["erledigt"], None),
    "trip": ("Ankunft", "mdi:map-marker-check-outline", ["angekommen", "unterwegs"], "arrivals"),
    "pet": ("Tiere versorgt", "mdi:paw", ["gefuettert", "gassi"], None),
    "medication": ("Medikament gegeben", "mdi:pill", ["gegeben"], "medications"),
    "shopping": ("Einkaufsliste", "mdi:cart-plus", ["hinzugefuegt"], None),
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FamilienkalenderConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def add_new() -> None:
        """Ereignis-Entitäten anlegen – Ankunft und Medikament erst, wenn sie in der App freigegeben sind."""
        enabled = coordinator.data.activity_enabled
        if enabled is None:
            # Ältere App ohne Ereignisse
            return
        new = [area for area, (_, _, _, flag) in AREAS.items() if area not in known and (flag is None or enabled.get(flag))]
        known.update(new)
        if new:
            async_add_entities(FamilienkalenderEvent(coordinator, entry, area) for area in new)

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


def _attributes(e: Activity) -> dict[str, Any]:
    """Daten zum Ereignis – Schlüssel wie in der Anleitung beschrieben."""
    data: dict[str, Any] = {"person": e.person, "zeit": e.at}
    if e.area == "task":
        data["aufgabe"] = e.title
    elif e.area == "trip":
        data["ort"] = e.title
        data["erwartet"] = e.expected_at
    elif e.area == "pet":
        data["tier"] = e.title
    elif e.area == "medication":
        data["mittel"] = e.title
    elif e.area == "shopping":
        data["eintrag"] = e.title
        data["liste"] = e.list_name
    if e.area != "task":
        data["von"] = e.by
    return data


class FamilienkalenderEvent(CoordinatorEntity[FamilienkalenderCoordinator], EventEntity):
    """Löst aus, wenn in der App etwas passiert – Typ und Daten stehen im Ereignis."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: FamilienkalenderCoordinator, entry: FamilienkalenderConfigEntry, area: str) -> None:
        super().__init__(coordinator)
        name, icon, types, flag = AREAS[area]
        self._area = area
        self._flag = flag
        self._attr_unique_id = f"{entry.entry_id}_event_{area}"
        self._attr_device_info = device_info(entry)
        self._attr_name = name
        self._attr_icon = icon
        self._attr_event_types = types
        self._handled: set[str] = set()

    @property
    def available(self) -> bool:
        # Freigabe in der App wieder ausgeschaltet → „nicht verfügbar“
        enabled = self.coordinator.data.activity_enabled if self.coordinator.data else None
        if self._flag is not None and not (enabled or {}).get(self._flag):
            return False
        return super().available

    @callback
    def _handle_coordinator_update(self) -> None:
        for e in self.coordinator.data.activity:
            if e.area != self._area or e.id in self._handled or e.type not in self._attr_event_types:
                continue
            self._handled.add(e.id)
            self._trigger_event(e.type, _attributes(e))
        # Nicht unbegrenzt wachsen lassen
        if len(self._handled) > 500:
            self._handled = {e.id for e in self.coordinator.data.activity}
        self.async_write_ha_state()
