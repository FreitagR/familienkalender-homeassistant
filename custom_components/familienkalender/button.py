"""Knöpfe: Tier gefüttert / Gassi, Medikament gegeben – eingetragen als „Home Assistant“."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, entity_platform
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
import voluptuous as vol

from .api import FamilienkalenderError, Medication, PetCare
from .coordinator import FamilienkalenderConfigEntry, FamilienkalenderCoordinator
from .entity import device_info

# Aktion für Automationen: Knopf „im Namen von“ drücken („Emma (Home Assistant)“)
SERVICE_PRESS_AS = "press_as"
ATTR_NAME = "name"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FamilienkalenderConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entity_platform.async_get_current_platform().async_register_entity_service(
        SERVICE_PRESS_AS,
        {vol.Optional(ATTR_NAME): cv.string},
        "async_press_as",
    )
    known_pets: set[tuple[str, str]] = set()
    known_meds: set[str] = set()

    @callback
    def add_new() -> None:
        """Neue Tiere und Medikamente bekommen ohne Neustart ihre Knöpfe."""
        snapshot = coordinator.data.snapshot
        pets: list[tuple[str, str]] = []
        for pet in snapshot.pets.values():
            for kind in ("FEED", "WALK") if pet.walkable else ("FEED",):
                if (pet.id, kind) not in known_pets:
                    pets.append((pet.id, kind))
        known_pets.update(pets)
        meds = [m.id for m in (snapshot.medications or {}).values() if m.id not in known_meds]
        known_meds.update(meds)
        if pets or meds:
            async_add_entities(
                [
                    *(PetButton(coordinator, entry, pet_id, kind) for pet_id, kind in pets),
                    *(MedicationButton(coordinator, entry, course_id) for course_id in meds),
                ]
            )

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


class _FamilyButton(CoordinatorEntity[FamilienkalenderCoordinator], ButtonEntity):
    _attr_has_entity_name = True

    async def _send(self, name: str | None) -> None:
        raise NotImplementedError

    async def async_press(self) -> None:
        await self.async_press_as()

    async def async_press_as(self, name: str | None = None) -> None:
        try:
            await self._send(name)
        except FamilienkalenderError as err:
            # z. B. „Heute ist nichts mehr offen“ – erscheint in Home Assistant als Hinweis
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.async_request_refresh()


class PetButton(_FamilyButton):
    """„Minka gefüttert“ bzw. „Balu Gassi“ – hakt die fällige Zeit ab (sonst außer der Reihe)."""

    def __init__(self, coordinator: FamilienkalenderCoordinator, entry: FamilienkalenderConfigEntry, pet_id: str, kind: str) -> None:
        super().__init__(coordinator)
        self._pet_id = pet_id
        self._kind = kind
        self._attr_unique_id = f"{entry.entry_id}_pet_{kind.lower()}_{pet_id}"
        self._attr_device_info = device_info(entry)
        self._attr_icon = "mdi:food-drumstick-outline" if kind == "FEED" else "mdi:dog-side"
        self._last_name = ""

    @property
    def _pet(self) -> PetCare | None:
        return self.coordinator.data.snapshot.pets.get(self._pet_id)

    @property
    def available(self) -> bool:
        return super().available and self._pet is not None

    @property
    def name(self) -> str:
        if self._pet:
            self._last_name = self._pet.name
        return f"{self._last_name} {'gefüttert' if self._kind == 'FEED' else 'Gassi'}".strip()

    async def _send(self, name: str | None) -> None:
        await self.coordinator.api.log_pet(self._pet_id, self._kind, name)


class MedicationButton(_FamilyButton):
    """„Mia Ibuprofen gegeben“ – nur, wenn der Zugang Medikamente freigibt."""

    _attr_icon = "mdi:pill"

    def __init__(self, coordinator: FamilienkalenderCoordinator, entry: FamilienkalenderConfigEntry, course_id: str) -> None:
        super().__init__(coordinator)
        self._course_id = course_id
        self._attr_unique_id = f"{entry.entry_id}_medication_give_{course_id}"
        self._attr_device_info = device_info(entry)
        self._last_name = "Medikament"

    @property
    def _course(self) -> Medication | None:
        meds = self.coordinator.data.snapshot.medications
        return meds.get(self._course_id) if meds else None

    @property
    def available(self) -> bool:
        # Kurs beendet oder Freigabe in der App ausgeschaltet → „nicht verfügbar“
        return super().available and self._course is not None

    @property
    def name(self) -> str:
        if self._course:
            self._last_name = f"{self._course.person} {self._course.name}"
        return f"{self._last_name} gegeben"

    async def _send(self, name: str | None) -> None:
        await self.coordinator.api.give_medication(self._course_id, name)
