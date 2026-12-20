"""Homewave as a media player: what plays, the buttons, volume, stations as sources."""

from __future__ import annotations

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature as F,
    MediaPlayerState,
    MediaType,
    RepeatMode,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import HomewaveConfigEntry
from .api import HomewaveError, row, volume as speaker_volume
from .entity import HomewaveEntity


async def async_setup_entry(hass: HomeAssistant, entry: HomewaveConfigEntry, add: AddEntitiesCallback) -> None:
    add([HomewavePlayer(entry.runtime_data)])


class HomewavePlayer(HomewaveEntity, MediaPlayerEntity):
    _attr_name = None
    _attr_device_class = MediaPlayerDeviceClass.RECEIVER  # Apple Home (through HomeKit Bridge) shows a receiver with inputs

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "player")
        self._pos_at = dt_util.utcnow()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._pos_at = dt_util.utcnow()
        super()._handle_coordinator_update()

    @property
    def _d(self) -> dict:
        return self.coordinator.data or {}

    @property
    def supported_features(self) -> F:
        always = F.PLAY | F.PAUSE | F.VOLUME_SET | F.VOLUME_STEP | F.SELECT_SOURCE | F.TURN_ON | F.TURN_OFF
        if self._d.get("live"):  # internet radio: nothing to skip, seek or shuffle
            return always
        return always | F.NEXT_TRACK | F.PREVIOUS_TRACK | F.SHUFFLE_SET | F.REPEAT_SET | F.SEEK

    @property
    def media_content_type(self) -> MediaType:
        if self._d.get("live"):
            return MediaType.CHANNEL
        return MediaType.PODCAST if self._d.get("show") else MediaType.MUSIC

    @property
    def media_channel(self) -> str | None:
        return (self._d.get("live") or {}).get("name") or None

    @property
    def state(self) -> MediaPlayerState:
        d = self._d
        if not d.get("radio"):
            return MediaPlayerState.OFF
        if d.get("paused"):
            return MediaPlayerState.PAUSED
        return MediaPlayerState.PLAYING if d.get("title") or d.get("live") else MediaPlayerState.IDLE

    @property
    def media_title(self) -> str | None:
        return self._d.get("title") or self.media_channel

    @property
    def media_artist(self) -> str | None:
        return self._d.get("artist") or None

    @property
    def media_album_name(self) -> str | None:
        return row(self._d, "Album:") or None

    @property
    def media_album_artist(self) -> str | None:
        return self._d.get("aa") or None

    @property
    def media_image_url(self) -> str | None:
        return self.coordinator.api.art_url(self._d)

    @property
    def media_duration(self) -> int | None:
        v = self._d.get("dur")
        return int(v) if isinstance(v, (int, float)) else None

    @property
    def media_position(self) -> int | None:
        v = self._d.get("pos")
        return int(v) if isinstance(v, (int, float)) else None

    @property
    def media_position_updated_at(self):
        return self._pos_at

    @property
    def volume_level(self) -> float | None:
        v = speaker_volume(self._d)
        return None if v is None else v / 100

    @property
    def source(self) -> str | None:
        return next((s["name"] for s in self._d.get("stations") or [] if s.get("cur")), None)

    @property
    def source_list(self) -> list[str]:
        return [s["name"] for s in self._d.get("stations") or []]

    @property
    def shuffle(self) -> bool:
        return bool(self._d.get("shuf"))

    @property
    def repeat(self) -> RepeatMode:
        return RepeatMode.ONE if self._d.get("loop") else RepeatMode.OFF

    async def async_media_play(self) -> None:
        if not self._d.get("radio"):
            await self.coordinator.run("radio")
        elif self._d.get("paused"):
            await self.coordinator.run("pause")

    async def async_media_pause(self) -> None:
        if self._d.get("radio") and not self._d.get("paused"):
            await self.coordinator.run("pause")

    async def async_media_next_track(self) -> None:
        await self.coordinator.run("next")

    async def async_media_previous_track(self) -> None:
        await self.coordinator.run("prev")

    async def async_media_seek(self, position: float) -> None:
        await self.coordinator.run(f"seekto/{max(0.0, position):.1f}")

    async def async_turn_on(self) -> None:
        if not self._d.get("radio"):
            await self.coordinator.run("radio")

    async def async_turn_off(self) -> None:
        if self._d.get("radio"):
            await self.coordinator.run("radio")

    async def async_volume_up(self) -> None:
        await self.coordinator.run("volup")

    async def async_volume_down(self) -> None:
        await self.coordinator.run("voldown")

    async def async_set_volume_level(self, volume: float) -> None:
        want = round(volume * 100)
        try:
            await self.coordinator.run(f"volset/{want}")
        except HomewaveError:
            # Homewave before 1.3.13: only steps of 5
            cur = speaker_volume(self._d)
            if cur is None:
                return
            for _ in range(min(20, abs(want - cur) // 5)):
                await self.coordinator.api.act("volup" if want > cur else "voldown")
            await self.coordinator.async_request_refresh()

    async def async_select_source(self, source: str) -> None:
        sts = self._d.get("stations") or []
        # "s" is the name without its group: an automation from before two stations had the same name
        st = next((s for k in ("name", "s") for s in sts if s.get(k) == source), None)
        if st:
            await self.coordinator.run(f"station/{st['n']}")

    async def async_set_shuffle(self, shuffle: bool) -> None:
        if bool(self._d.get("shuf")) != shuffle:
            await self.coordinator.run("shuffle")

    async def async_set_repeat(self, repeat: RepeatMode) -> None:
        if bool(self._d.get("loop")) != (repeat != RepeatMode.OFF):
            await self.coordinator.run("repeat")
