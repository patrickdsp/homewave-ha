"""Polls Homewave's state, as the web player does."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import HomewaveApi, HomewaveError, HomewaveLocked, HomewaveRefused
from .const import DOMAIN, SCAN_SECONDS

_LOGGER = logging.getLogger(__name__)


class HomewaveCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: HomewaveApi) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=timedelta(seconds=SCAN_SECONDS))
        self.api = api

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.api.state()
        except HomewaveError as e:
            raise UpdateFailed(f"Homewave not reachable: {e}") from e

    async def run(self, action: str) -> str:
        """Run an action, then read the state again so the change shows at once."""
        try:
            msg = await self.api.act(action)
        except HomewaveLocked as e:
            raise HomeAssistantError(f"Homewave: {e}. Enter the PIN in the settings of the Homewave integration") from e
        except HomewaveRefused as e:
            raise HomeAssistantError(f"Homewave: {e}") from e
        finally:
            await self.async_request_refresh()
        return msg
