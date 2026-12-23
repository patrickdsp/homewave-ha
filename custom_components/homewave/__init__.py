"""Homewave in Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PIN, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import HomewaveApi
from .coordinator import HomewaveCoordinator

PLATFORMS = [Platform.MEDIA_PLAYER, Platform.SELECT, Platform.SWITCH, Platform.BUTTON]

type HomewaveConfigEntry = ConfigEntry[HomewaveCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: HomewaveConfigEntry) -> bool:
    d = entry.data
    api = HomewaveApi(async_get_clientsession(hass), d[CONF_HOST], d[CONF_PORT], entry.options.get(CONF_PIN, ""), d.get(CONF_PASSWORD, ""))
    coordinator = HomewaveCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def _reload(hass: HomeAssistant, entry: HomewaveConfigEntry) -> None:
    """The PIN or the password was changed."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: HomewaveConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
