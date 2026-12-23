"""Polls Homewave's state, as the web player does, and passes on what has changed."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import HomewaveApi, HomewaveError, HomewaveLocked, HomewaveRefused, HomewaveSignin, shown
from .const import AGAIN, DOMAIN, SCAN_SECONDS

_LOGGER = logging.getLogger(__name__)


class HomewaveCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: HomewaveApi) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=SCAN_SECONDS),
            # one button right after another shows at once too: without this, not for 10 seconds
            request_refresh_debouncer=Debouncer(hass, _LOGGER, cooldown=0.2, immediate=True),
            always_update=False,
        )
        self.api = api
        self._again: asyncio.Task | None = None

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return self._steady(shown(await self.api.state()))
        except HomewaveSignin as e:  # Home Assistant asks for the password, and until then no more tries are made
            raise ConfigEntryAuthFailed(str(e)) from e
        except HomewaveError as e:
            raise UpdateFailed(f"Homewave not reachable: {e}") from e

    def _steady(self, new: dict[str, Any]) -> dict[str, Any]:
        """A song that plays on is no news: Home Assistant counts along from the position it has. It gets another one when the
        song is somewhere else than that, so nothing is stored or sent to its screens every few seconds."""
        old, now = self.data or {}, dt_util.utcnow()
        new["pos_at"] = None if new["pos"] is None else now
        if None not in (new["pos"], old.get("pos")) and all(new[k] == old[k] for k in ("title", "rk", "dur", "paused")):
            gone = 0 if new["paused"] else (now - old["pos_at"]).total_seconds()
            if abs(old["pos"] + gone - new["pos"]) < 1.5:
                new["pos"], new["pos_at"] = old["pos"], old["pos_at"]
        return new

    async def run(self, action: str) -> str:
        """Run an action, then read the state again so the change shows at once."""
        try:
            msg = await self.api.act(action)
        except HomewaveLocked as e:
            raise HomeAssistantError(f"Homewave: {e}. Enter the PIN in the settings of the Homewave integration") from e
        except (HomewaveRefused, HomewaveSignin) as e:
            raise HomeAssistantError(f"Homewave: {e}") from e
        finally:
            await self.async_request_refresh()
            if self._again:
                self._again.cancel()
            self._again = self.config_entry.async_create_background_task(self.hass, self._look_again(), "homewave look again")
        return msg

    async def _look_again(self) -> None:
        """Another station shows after a moment, and the radio on or off after a second."""
        for seconds in AGAIN:
            await asyncio.sleep(seconds)
            await self.async_request_refresh()
