"""Night mode."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HomewaveConfigEntry
from .entity import HomewaveEntity


async def async_setup_entry(hass: HomeAssistant, entry: HomewaveConfigEntry, add: AddEntitiesCallback) -> None:
    add([HomewaveNight(entry.runtime_data, "night")])


class HomewaveNight(HomewaveEntity, SwitchEntity):
    _attr_translation_key = "night"

    @property
    def is_on(self) -> bool:
        return bool((self.coordinator.data or {}).get("night"))

    async def async_turn_on(self, **kwargs) -> None:
        if not self.is_on:
            await self.coordinator.run("night")

    async def async_turn_off(self, **kwargs) -> None:
        if self.is_on:
            await self.coordinator.run("night")
