"""Ja/Nein für Automationen: schulfrei, Feiertag, Müllabfuhr morgen, Kinder heute hier (Wechselmodell)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import CoParenting, DayInfo, Extras
from .coordinator import FamilienkalenderConfigEntry, FamilienkalenderExtrasCoordinator
from .entity import device_info


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FamilienkalenderConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    extras = entry.runtime_data.extras
    # Ältere App ohne /api/ha/extras: keine Sensoren
    if extras is None or extras.data is None:
        return

    async_add_entities(
        [
            DayFlag(extras, entry, "school_free_today", "Schulfrei heute", "mdi:school-outline", True, lambda x: x.today, "school_free", "grund"),
            DayFlag(extras, entry, "school_free_tomorrow", "Schulfrei morgen", "mdi:school-outline", False, lambda x: x.tomorrow, "school_free", "grund"),
            DayFlag(extras, entry, "holiday_today", "Feiertag heute", "mdi:party-popper", True, lambda x: x.today, "holiday", "name"),
            DayFlag(extras, entry, "holiday_tomorrow", "Feiertag morgen", "mdi:party-popper", False, lambda x: x.tomorrow, "holiday", "name"),
            WasteTomorrow(extras, entry),
        ]
    )

    known: set[str] = set()

    @callback
    def add_new_links() -> None:
        """Neue Wechselmodell-Verbindungen bekommen ohne Neustart ihren Schalter."""
        if extras.data is None:
            return
        new = [c.link_id for c in extras.data.coparenting if c.link_id not in known]
        known.update(new)
        if new:
            async_add_entities(KidsHere(extras, entry, link_id) for link_id in new)

    add_new_links()
    entry.async_on_unload(extras.async_add_listener(add_new_links))


class _ExtrasFlag(CoordinatorEntity[FamilienkalenderExtrasCoordinator], BinarySensorEntity):
    _attr_has_entity_name = True

    @property
    def _extras(self) -> Extras | None:
        return self.coordinator.data


class DayFlag(_ExtrasFlag):
    """Schulfrei bzw. Feiertag heute oder morgen; der Name steht im Attribut."""

    def __init__(
        self,
        coordinator: FamilienkalenderExtrasCoordinator,
        entry: FamilienkalenderConfigEntry,
        key: str,
        name: str,
        icon: str,
        enabled: bool,
        pick_day: Callable[[Extras], DayInfo],
        field: str,
        attribute: str,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = name
        self._attr_icon = icon
        self._attr_device_info = device_info(entry)
        self._attr_entity_registry_enabled_default = enabled
        self._pick_day = pick_day
        self._field = field
        self._attribute = attribute

    def _value(self) -> str | None:
        return getattr(self._pick_day(self._extras), self._field) if self._extras else None

    @property
    def is_on(self) -> bool | None:
        return None if self._extras is None else self._value() is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {self._attribute: self._value()}


class WasteTomorrow(_ExtrasFlag):
    """An, wenn morgen eine Tonne abgeholt wird – für die Erinnerung am Vorabend."""

    _attr_name = "Müllabfuhr morgen"
    _attr_icon = "mdi:trash-can-outline"

    def __init__(self, coordinator: FamilienkalenderExtrasCoordinator, entry: FamilienkalenderConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_waste_tomorrow"
        self._attr_device_info = device_info(entry)

    @property
    def is_on(self) -> bool | None:
        return None if self._extras is None else bool(self._extras.tomorrow.waste)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        bins = [w["title"] for w in self._extras.tomorrow.waste] if self._extras else []
        return {"tonnen": bins}


class KidsHere(_ExtrasFlag):
    """Wechselmodell: An, wenn die Kinder heute im eigenen Haushalt sind."""

    _attr_icon = "mdi:home-heart"

    def __init__(self, coordinator: FamilienkalenderExtrasCoordinator, entry: FamilienkalenderConfigEntry, link_id: str) -> None:
        super().__init__(coordinator)
        self._link_id = link_id
        self._attr_unique_id = f"{entry.entry_id}_kids_here_{link_id}"
        self._attr_device_info = device_info(entry)

    @property
    def _link(self) -> CoParenting | None:
        if self._extras is None:
            return None
        return next((c for c in self._extras.coparenting if c.link_id == self._link_id), None)

    @property
    def available(self) -> bool:
        # Verbindung in der App beendet → „nicht verfügbar“
        return super().available and self._link is not None

    @property
    def name(self) -> str:
        link = self._link
        return f"Kinder heute hier ({', '.join(link.children)})" if link and link.children else "Kinder heute hier"

    @property
    def is_on(self) -> bool | None:
        link = self._link
        return link.home if link else None
