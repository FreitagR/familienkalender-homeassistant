"""Regelmäßiger Abgleich mit der App."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import EventEntry, Extras, FamilienkalenderApi, FamilienkalenderAuthError, FamilienkalenderError, Snapshot
from .const import DOMAIN, EXTRAS_INTERVAL, SCAN_INTERVAL, UPCOMING_DAYS

_LOGGER = logging.getLogger(__name__)

type FamilienkalenderConfigEntry = ConfigEntry[FamilienkalenderCoordinator]


@dataclass(slots=True)
class FamilienkalenderData:
    snapshot: Snapshot
    # Termine der nächsten Tage – für „nächster Termin“ der Kalender-Entitäten
    upcoming: list[EventEntry]


class FamilienkalenderCoordinator(DataUpdateCoordinator[FamilienkalenderData]):
    """Hält Listen, Personen, Tagesaufgaben und die nächsten Termine; Entitäten lesen daraus."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: FamilienkalenderApi) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.api = api
        # Sensoren für Ferien, Müll, Essen … – eigener, langsamer Abgleich (siehe unten)
        self.extras: FamilienkalenderExtrasCoordinator | None = None

    async def _async_update_data(self) -> FamilienkalenderData:
        try:
            snapshot = await self.api.snapshot()
            today = date.fromisoformat(snapshot.today)
            upcoming = await self.api.events(today, today + timedelta(days=UPCOMING_DAYS))
        except FamilienkalenderAuthError as err:
            # Startet in Home Assistant den „Erneut anmelden“-Dialog
            raise ConfigEntryAuthFailed(str(err)) from err
        except FamilienkalenderError as err:
            raise UpdateFailed(f"Familienkalender nicht erreichbar: {err}") from err
        return FamilienkalenderData(snapshot=snapshot, upcoming=upcoming)


class FamilienkalenderExtrasCoordinator(DataUpdateCoordinator[Extras | None]):
    """Ferien, Feiertage, Müll, Essen, Wechselmodell und Geburtstage – alle 10 Minuten und kurz nach Mitternacht.

    `None`: Die App ist älter und kennt /api/ha/extras noch nicht – dann gibt es diese Sensoren nicht.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: FamilienkalenderApi) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_extras",
            update_interval=EXTRAS_INTERVAL,
        )
        self.api = api

    async def _async_update_data(self) -> Extras | None:
        try:
            return await self.api.extras()
        except FamilienkalenderAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except FamilienkalenderError as err:
            raise UpdateFailed(f"Familienkalender nicht erreichbar: {err}") from err
