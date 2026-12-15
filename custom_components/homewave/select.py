"""The speaker (or AirPlay 2 group) Homewave plays on."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HomewaveConfigEntry
from .entity import HomewaveEntity


async def async_setup_entry(hass: HomeAssistant, entry: HomewaveConfigEntry, add: AddEntitiesCallback) -> None:
    add([HomewaveSpeaker(entry.runtime_data, "speaker")])


class HomewaveSpeaker(HomewaveEntity, SelectEntity):
    _attr_translation_key = "speaker"

    @property
    def options(self) -> list[str]:
        return list((self.coordinator.data or {}).get("spks") or [])

    @property
    def current_option(self) -> str | None:
        cur = (self.coordinator.data or {}).get("scur")
        return cur if cur in self.options else None

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.run(self.coordinator.api.speaker_action(option))
