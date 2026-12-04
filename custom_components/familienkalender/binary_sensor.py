"""Ja/Nein für Automationen: schulfrei, Feiertag, Müllabfuhr morgen, Kinder heute hier, Tier/Medikament überfällig."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import CoParenting, DayInfo, Extras, Medication, PetCare, Slot
from .coordinator import FamilienkalenderConfigEntry, FamilienkalenderCoordinator, FamilienkalenderExtrasCoordinator
from .entity import device_info

# „Überfällig“ erst 30 Minuten nach der geplanten Zeit
OVERDUE_AFTER = timedelta(minutes=30)


def _overdue(slots: list[Slot]) -> list[str]:
    """Offene Zeiten von heute, die seit mindestens 30 Minuten vorbei sind."""
    now = dt_util.utcnow()
    out: list[str] = []
    for s in slots:
        start = dt_util.parse_datetime(s.slot)
        if not s.done and start is not None and start + OVERDUE_AFTER <= now:
            out.append(s.time)
    return out


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FamilienkalenderConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    known_care: set[str] = set()

    @callback
    def add_new_care() -> None:
        """Tiere mit festen Zeiten und geplante Medikamente – auch später hinzugekommene."""
        snapshot = coordinator.data.snapshot
        new: list[BinarySensorEntity] = []
        for pet in snapshot.pets.values():
            for kind, slots in (("FEED", pet.feeding), ("WALK", pet.walks)):
                key = f"pet_{kind}_{pet.id}"
                if slots and key not in known_care:
                    known_care.add(key)
                    new.append(PetOverdue(coordinator, entry, pet.id, kind))
        for med in (snapshot.medications or {}).values():
            key = f"med_{med.id}"
            if not med.as_needed and med.today and key not in known_care:
                known_care.add(key)
                new.append(MedicationDue(coordinator, entry, med.id))
        if new:
            async_add_entities(new)

    add_new_care()
    entry.async_on_unload(coordinator.async_add_listener(add_new_care))

    extras = coordinator.extras
    # Ältere App ohne /api/ha/extras: keine Sensoren für Ferien, Müll …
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


class PetOverdue(CoordinatorEntity[FamilienkalenderCoordinator], BinarySensorEntity):
    """„Balu Gassi überfällig“: an, wenn eine Zeit von heute seit 30 Minuten offen ist."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: FamilienkalenderCoordinator, entry: FamilienkalenderConfigEntry, pet_id: str, kind: str) -> None:
        super().__init__(coordinator)
        self._pet_id = pet_id
        self._kind = kind
        self._attr_unique_id = f"{entry.entry_id}_pet_overdue_{kind.lower()}_{pet_id}"
        self._attr_device_info = device_info(entry)
        self._attr_icon = "mdi:food-drumstick-off-outline" if kind == "FEED" else "mdi:dog-side"
        self._last_name = ""

    @property
    def _pet(self) -> PetCare | None:
        return self.coordinator.data.snapshot.pets.get(self._pet_id)

    @property
    def _slots(self) -> list[Slot]:
        pet = self._pet
        if pet is None:
            return []
        return pet.feeding if self._kind == "FEED" else pet.walks

    @property
    def available(self) -> bool:
        return super().available and self._pet is not None

    @property
    def name(self) -> str:
        if self._pet:
            self._last_name = self._pet.name
        return f"{self._last_name} {'Füttern' if self._kind == 'FEED' else 'Gassi'} überfällig".strip()

    @property
    def is_on(self) -> bool | None:
        return bool(_overdue(self._slots)) if self._pet else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        pet = self._pet
        return {
            "offene_zeiten": _overdue(self._slots),
            "geplant": [s.time for s in self._slots],
            "zuletzt": (pet.last_feed if self._kind == "FEED" else pet.last_walk) if pet else None,
        }


class MedicationDue(CoordinatorEntity[FamilienkalenderCoordinator], BinarySensorEntity):
    """„Mia Antibiotikum fällig“: an, wenn eine Zeit von heute seit 30 Minuten offen ist."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:pill-multiple"

    def __init__(self, coordinator: FamilienkalenderCoordinator, entry: FamilienkalenderConfigEntry, course_id: str) -> None:
        super().__init__(coordinator)
        self._course_id = course_id
        self._attr_unique_id = f"{entry.entry_id}_medication_due_{course_id}"
        self._attr_device_info = device_info(entry)
        self._last_name = "Medikament"

    @property
    def _course(self) -> Medication | None:
        meds = self.coordinator.data.snapshot.medications
        return meds.get(self._course_id) if meds else None

    @property
    def available(self) -> bool:
        return super().available and self._course is not None

    @property
    def name(self) -> str:
        if self._course:
            self._last_name = f"{self._course.person} {self._course.name}"
        return f"{self._last_name} fällig"

    @property
    def is_on(self) -> bool | None:
        return bool(_overdue(self._course.today)) if self._course else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        c = self._course
        if c is None:
            return {}
        return {
            "offene_zeiten": _overdue(c.today),
            "geplant": [s.time for s in c.today],
            "dosis": c.dose,
            "zuletzt_gegeben": c.last_given_at,
        }
