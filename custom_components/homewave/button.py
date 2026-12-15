"""One-tap buttons from the player: favourite and the More like this radios."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HomewaveConfigEntry
from .entity import HomewaveEntity

BUTTONS = {"favourite": "fav", "similar_songs": "trackradio", "similar_albums": "albumradio", "same_genre": "randomalbums"}


async def async_setup_entry(hass: HomeAssistant, entry: HomewaveConfigEntry, add: AddEntitiesCallback) -> None:
    add([HomewaveButton(entry.runtime_data, key) for key in BUTTONS])


class HomewaveButton(HomewaveEntity, ButtonEntity):
    def __init__(self, coordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self._attr_translation_key = key
        self._action = BUTTONS[key]

    async def async_press(self) -> None:
        await self.coordinator.run(self._action)
