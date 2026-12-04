"""Familienkalender: Termine, Tagesaufgaben, Listen und Sensoren der Familie in Home Assistant."""

from __future__ import annotations

from datetime import datetime

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_change

from .api import FamilienkalenderApi
from .const import CONF_TOKEN, CONF_URL
from .coordinator import FamilienkalenderConfigEntry, FamilienkalenderCoordinator, FamilienkalenderExtrasCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.CALENDAR, Platform.EVENT, Platform.SENSOR, Platform.TODO]


async def async_setup_entry(hass: HomeAssistant, entry: FamilienkalenderConfigEntry) -> bool:
    api = FamilienkalenderApi(async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_TOKEN])
    coordinator = FamilienkalenderCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()
    extras = FamilienkalenderExtrasCoordinator(hass, entry, api)
    await extras.async_config_entry_first_refresh()
    coordinator.extras = extras
    entry.runtime_data = coordinator

    @callback
    def new_day(_now: datetime) -> None:
        """Kurz nach Mitternacht: „heute“ und „morgen“ sofort umstellen, nicht erst nach 10 Minuten."""
        hass.async_create_task(extras.async_request_refresh())
        hass.async_create_task(coordinator.async_request_refresh())

    entry.async_on_unload(async_track_time_change(hass, new_day, hour=0, minute=0, second=30))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: FamilienkalenderConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
